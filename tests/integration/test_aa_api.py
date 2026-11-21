"""End to end through the API with the mock AA: consent -> screen -> webhooks -> fetch -> normalise -> revoke."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target, utcnow
from core.consent.service import expire_and_purge
from core.gateway.audit import verify_audit_chain
from db.models import AAConsent, Account, AuditLog, FISnapshot, Holding, Policy, Transaction
from integrations.aa.mock import MockAAProvider
from integrations.aa.provider import AAError
from tests.helpers import deliver_webhooks


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def create(client: TestClient, who: dict[str, str], template: str = "emergency_once") -> dict[str, Any]:
    response = client.post("/aa/consents", json={"template": template}, headers=who)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    body["uuid"] = uuid.UUID(body["consent"]["id"])
    return body


def count(session: Session, model: Any, **filters: Any) -> int:
    statement = select(func.count()).select_from(model)
    for name, value in filters.items():
        statement = statement.where(getattr(model, name) == value)
    return int(session.execute(statement).scalar_one())


def held_under(session: Session, consent_id: Any) -> dict[str, int]:
    """Rows fetched under one consent: its snapshots, accounts and their transactions."""
    return {
        "snapshots": count(session, FISnapshot, consent_id=consent_id),
        "accounts": count(session, Account, consent_id=consent_id),
        "transactions": int(
            session.execute(
                select(func.count()).select_from(Transaction).join(Account).where(Account.consent_id == consent_id)
            ).scalar_one()
        ),
    }


def seeded(client: TestClient, who: dict[str, str], template: str) -> dict[str, Any]:
    found: dict[str, Any] = next(c for c in client.get("/aa/consents", headers=who).json() if c["template"] == template)
    return found


def test_templates_endpoint(client: TestClient) -> None:
    names = {template["name"] for template in client.get("/aa/templates").json()}
    assert names == {
        "cashflow_alerts",
        "emergency_once",
        "family_policy",
        "readiness_full",
        "affordability",
        "insights",
        "what_if",
        "net_worth",
    }


def test_full_consent_flow(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["rahul"])
    consent = created["consent"]
    assert (consent["status"], consent["fi_types"], consent["data_held"]["accounts"]) == (
        "PENDING",
        ["DEPOSIT", "INSURANCE_POLICIES"],
        0,
    )
    assert (consent["data_range_from"], consent["data_range_to"]) == ("2026-06-09", "2026-12-09")
    assert consent["used_by"] == ["money_sos"]

    # The app opens the AA's screen; nothing is fetched until the user approves there.
    screen = client.get(created["redirect_url"].replace("http://testserver", ""))
    assert screen.status_code == 200 and "Read your balance and policies once" in screen.text
    assert deliver_webhooks(client, mock_aa) == []

    assert client.post(f"/mock-aa/consents/{created['redirect_url'].rsplit('/', 1)[1]}/approve").status_code == 200
    outcomes = deliver_webhooks(client, mock_aa)
    assert [outcome["action"] for outcome in outcomes] == ["data_requested", "data_fetched"]
    assert outcomes[1]["detail"]["accounts"] == 2 and outcomes[1]["detail"]["recurring_groups"] > 0

    listed = {item["id"]: item for item in client.get("/aa/consents", headers=people["rahul"]).json()}
    held = listed[consent["id"]]
    assert held["status"] == "ACTIVE"
    assert held["data_held"]["snapshots"] == 2  # Rahul has two bank accounts and no policy of his own
    assert held["data_held"]["transactions"] > 0
    # Six months of data, not twelve: the template's range is respected.
    txn_dates = session.execute(
        select(func.min(Transaction.txn_date)).join(Account).where(Account.consent_id == created["uuid"])
    ).scalar_one()
    assert txn_dates.isoformat() >= "2026-06-09"
    # The seeded consents (cash-flow alerts, affordability and the M12 ones) are listed alongside it.
    assert {item["template"] for item in listed.values()} == {
        "emergency_once",
        "cashflow_alerts",
        "affordability",
        "insights",
        "what_if",
        "net_worth",
    }

    actions = set(session.execute(select(AuditLog.action).where(AuditLog.consent_id == created["uuid"])).scalars())
    assert {"aa.consent_requested", "aa.consent_status", "aa.data_requested", "aa.data_fetched"} <= actions
    assert verify_audit_chain(session).ok


def test_revoke_deletes_everything_fetched_under_the_consent(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    cashflow = seeded(client, people["rahul"], "cashflow_alerts")
    held = {"snapshots": 2, "accounts": 2, "transactions": 500, "policies": 0, "holdings": 0}
    assert cashflow["data_held"] == held
    affordability = seeded(client, people["rahul"], "affordability")
    kept = held_under(session, uuid.UUID(affordability["id"]))

    response = client.post(f"/aa/consents/{cashflow['id']}/revoke", headers=people["rahul"])
    body = response.json()
    assert (body["consent"]["status"], body["provider_notified"]) == ("REVOKED", True)
    assert body["deleted"] == held
    assert body["consent"]["data_held"] == dict.fromkeys(held, 0)
    assert held_under(session, uuid.UUID(cashflow["id"])) == {"snapshots": 0, "accounts": 0, "transactions": 0}
    assert held_under(session, uuid.UUID(affordability["id"])) == kept, "the other consent's copy stays"
    # Baba's policy came from the vault, not this consent, so it stays.
    assert count(session, Policy) == 1
    assert mock_aa.get_consent_status("MOCK-CH-RAHUL-0001").status == "REVOKED"
    entry = session.execute(select(AuditLog).where(AuditLog.action == "aa.consent_revoked")).scalar_one()
    assert str(entry.consent_id) == cashflow["id"]

    # The AA's own REVOKED notification arrives afterwards and changes nothing.
    assert [outcome["action"] for outcome in deliver_webhooks(client, mock_aa)] == ["consent_revoked"]


def test_revoking_the_affordability_consent_deletes_its_data(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    affordability = seeded(client, people["rahul"], "affordability")
    cashflow = seeded(client, people["rahul"], "cashflow_alerts")
    assert affordability["used_by"] == ["affordability_check"]
    assert affordability["data_held"]["accounts"] == 2 and affordability["data_held"]["transactions"] > 0
    kept = held_under(session, uuid.UUID(cashflow["id"]))

    body = client.post(f"/aa/consents/{affordability['id']}/revoke", headers=people["rahul"]).json()
    assert (body["consent"]["status"], body["provider_notified"]) == ("REVOKED", True)
    assert body["deleted"] == {**affordability["data_held"]}
    assert held_under(session, uuid.UUID(affordability["id"])) == {"snapshots": 0, "accounts": 0, "transactions": 0}
    assert held_under(session, uuid.UUID(cashflow["id"])) == kept
    assert mock_aa.get_consent_status("MOCK-CH-RAHUL-0002").status == "REVOKED"
    entry = session.execute(select(AuditLog).where(AuditLog.action == "aa.consent_revoked")).scalar_one()
    assert str(entry.consent_id) == affordability["id"]


def test_a_new_affordability_consent_fetches_six_months(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["baba"], "affordability")
    consent = created["consent"]
    assert (consent["fi_types"], consent["used_by"]) == (["DEPOSIT"], ["affordability_check"])
    assert (consent["data_range_from"], consent["data_range_to"]) == ("2026-06-09", "2026-12-09")
    mock_aa.approve(created["redirect_url"].rsplit("/", 1)[1])
    deliver_webhooks(client, mock_aa)
    assert count(session, Account, consent_id=created["uuid"]) == 0, "Baba has no bank account in the fixture"
    assert session.get(AAConsent, created["uuid"]).status == "ACTIVE"  # type: ignore[union-attr]


def test_revoke_still_deletes_when_the_provider_fails(
    client: TestClient,
    mock_aa: MockAAProvider,
    people: dict[str, dict[str, str]],
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def down(consent_id: str) -> None:
        raise AAError("upstream down", code="UpstreamServerDown", retryable=True)

    monkeypatch.setattr(mock_aa, "revoke_consent", down)
    cashflow = seeded(client, people["rahul"], "cashflow_alerts")
    body = client.post(f"/aa/consents/{cashflow['id']}/revoke", headers=people["rahul"]).json()
    assert (body["consent"]["status"], body["provider_notified"]) == ("REVOKED", False)
    assert "UpstreamServerDown" in body["provider_error"]
    assert held_under(session, uuid.UUID(cashflow["id"]))["transactions"] == 0


def test_revoke_all(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    create(client, people["rahul"])  # still pending
    revoked = client.post("/aa/consents/revoke-all", headers=people["rahul"]).json()
    # The pending one, plus Rahul's five seeded consents (cash flow, affordability, insights, what-if, net worth).
    assert [item["consent"]["status"] for item in revoked] == ["REVOKED"] * 6
    assert count(session, Holding) == 0
    pending = next(item for item in revoked if item["consent"]["template"] == "emergency_once")
    assert pending["provider_notified"] is None  # nothing to tell the AA about an unapproved request
    assert count(session, Account) == 0


def test_rejection_stores_nothing(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["rahul"])
    client.post(f"/mock-aa/consents/{created['redirect_url'].rsplit('/', 1)[1]}/reject")
    assert [outcome["action"] for outcome in deliver_webhooks(client, mock_aa)] == ["consent_rejected"]
    consent = session.get(AAConsent, created["uuid"])
    assert consent is not None and consent.status == "REJECTED"
    assert count(session, Account, consent_id=consent.id) == 0


def test_family_policy_consent_brings_babas_policy(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["baba"], "family_policy")
    mock_aa.approve(created["redirect_url"].rsplit("/", 1)[1])
    deliver_webhooks(client, mock_aa)
    policy = session.execute(select(Policy).where(Policy.consent_id == created["uuid"])).scalar_one()
    assert (policy.sum_insured, policy.room_rent_cap_value, policy.source) == (
        Decimal("300000.00"),
        Decimal("1.00"),
        "aa:mock",
    )
    assert policy.source_ref.startswith("fi_snapshot:")


def test_webhooks_must_be_signed(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]]
) -> None:
    created = create(client, people["rahul"])
    mock_aa.approve(created["redirect_url"].rsplit("/", 1)[1])
    [webhook] = mock_aa.drain_webhooks()
    assert client.post("/aa/webhooks", content=webhook.body).status_code == 401
    forged = webhook.body.replace(b"ACTIVE", b"PAUSED")
    assert client.post("/aa/webhooks", content=forged, headers=webhook.headers).status_code == 401


def test_a_signed_but_stale_notification_cannot_activate_a_consent(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["rahul"])
    handle = created["redirect_url"].rsplit("/", 1)[1]
    # A correctly signed notification claiming ACTIVE while the AA itself still says PENDING (a replay, or an
    # out-of-order delivery): Saathi asks the AA and believes the AA.
    body = json.dumps(
        {
            "type": "CONSENT_STATUS_UPDATE",
            "consentId": handle,
            "consentHandle": handle,
            "success": True,
            "data": {"status": "ACTIVE"},
        }
    ).encode()
    response = client.post("/aa/webhooks", content=body, headers=mock_aa.sign(body))
    assert response.json()["action"] == "status_updated"
    consent = session.get(AAConsent, created["uuid"])
    assert consent is not None and consent.status == "PENDING"
    assert mock_aa.drain_webhooks() == []  # no data was requested


def test_session_update_for_an_inactive_consent_is_refused(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["rahul"])
    mock_aa.approve(created["redirect_url"].rsplit("/", 1)[1])
    [consent_update] = mock_aa.drain_webhooks()
    client.post("/aa/webhooks", content=consent_update.body, headers=consent_update.headers)
    [session_ready] = mock_aa.drain_webhooks()
    client.post(f"/aa/consents/{created['consent']['id']}/revoke", headers=people["rahul"])
    mock_aa.drain_webhooks()
    outcome = client.post("/aa/webhooks", content=session_ready.body, headers=session_ready.headers).json()
    assert outcome["action"] == "consent_not_active"
    assert count(session, Account, consent_id=created["uuid"]) == 0


def test_unknown_consents_are_ignored(client: TestClient, mock_aa: MockAAProvider) -> None:
    body = json.dumps(
        {"type": "CONSENT_STATUS_UPDATE", "consentId": "MOCK-CH-NOBODY", "data": {"status": "ACTIVE"}}
    ).encode()
    assert client.post("/aa/webhooks", content=body, headers=mock_aa.sign(body)).json()["action"] == "unknown_consent"


def test_consent_routes_need_a_user_and_hide_other_peoples_consents(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    assert client.get("/aa/consents").status_code == 401
    assert client.get("/aa/consents", headers={"X-Saathi-User": "not-a-uuid"}).status_code == 401
    rahuls = client.get("/aa/consents", headers=people["rahul"]).json()[0]["id"]
    assert client.post(f"/aa/consents/{rahuls}/revoke", headers=people["baba"]).status_code == 404
    assert client.post("/aa/consents", json={"template": "nope"}, headers=people["rahul"]).status_code == 422


def test_expiry_and_data_life_delete_data(
    client: TestClient, mock_aa: MockAAProvider, people: dict[str, dict[str, str]], session: Session
) -> None:
    created = create(client, people["rahul"])
    mock_aa.approve(created["redirect_url"].rsplit("/", 1)[1])
    deliver_webhooks(client, mock_aa)
    assert count(session, Account, consent_id=created["uuid"]) == 2

    # 72 hours later the one-time consent has expired and its data is gone; the 90-day consent is untouched.
    touched = expire_and_purge(session, utcnow() + timedelta(hours=73))
    session.commit()
    consent = session.get(AAConsent, created["uuid"])
    assert consent is not None and consent.status == "EXPIRED"
    assert str(consent.id) in {str(item) for item in touched}
    assert count(session, Account, consent_id=consent.id) == 0
    cashflow = seeded(client, people["rahul"], "cashflow_alerts")
    assert held_under(session, uuid.UUID(cashflow["id"]))["transactions"] == 500
    assert verify_audit_chain(session).ok


def test_seeded_transactions_are_normalised(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    cashflow = uuid.UUID(seeded(client, people["rahul"], "cashflow_alerts")["id"])
    rows = session.execute(
        select(
            Transaction.category,
            Transaction.category_source,
            Transaction.is_recurring,
            Transaction.mode,
            Transaction.amount,
            Transaction.type,
        )
        .join(Account)
        .where(Account.consent_id == cashflow)
    ).all()
    assert {source for _, source, *_ in rows} == {"rules"}
    recurring = [row for row in rows if row.is_recurring]
    assert len(recurring) == 12 * 11 - 1  # 11 monthly streams; the November card bill is an outlier
    emis = [row for row in recurring if row.category == "emi"]
    assert {(row.mode, row.amount) for row in emis} == {("NACH", Decimal("14200.00"))}
    salary = [row for row in recurring if row.category == "salary"]
    assert {(row.type, row.amount) for row in salary} == {("CREDIT", Decimal("92000.00"))}
