"""Spec §11 at the API: DPDP export and erasure, purpose limitation, every route behind sign-in, security headers,
request ids and rate limits."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.gateway.audit import verify_audit_chain
from db.models import AAConsent, Account, AuditLog, Case, CreditReport, Holding, User, UserConsent, VaultDocument

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


# --- DPDP -----------------------------------------------------------------------------------------------------


def test_export_holds_everything_about_the_person(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    response = client.get("/me/export", headers=people["rahul"])
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    data = response.json()
    assert (data["profile"]["name"], data["profile"]["phone"]) == ("Rahul Deshmukh", "+910000000101")
    # Two bank accounts, each held once per consent that fetched it.
    templates = {"cashflow_alerts", "affordability", "insights", "what_if", "net_worth"}
    assert len(data["accounts"]) == 2 * len(templates) and len(data["accounts"][0]["transactions"]) > 100
    assert {consent["template"] for consent in data["consents"]} == templates
    # M12: the holdings fetched for net worth, and the credit-report consent with its report.
    assert {h["asset_class"] for h in data["holdings"]} == {"fixed_deposit", "mutual_fund", "gold", "equity"}
    [credit] = data["other_consents"]
    assert (credit["purpose"], credit["revoked_at"]) == ("credit_report", None)
    assert credit["used_by"] == ["credit_health", "net_worth_liabilities"]
    assert credit["credit_reports"][0]["report"]["synthetic"] is True
    assert data["cases"][0]["playbook"] == "family_hospital_sos"
    assert data["family"]["member_of"][0]["relation"] == "son"
    assert data["audit_entries_about_you"] > 0


def test_deleting_an_account_needs_a_fresh_code_and_leaves_nothing_behind(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    rahul_id = uuid.UUID(rahul["X-Saathi-User"])
    baba_id = uuid.UUID(people["baba"]["X-Saathi-User"])
    client.post("/cases", headers=rahul, json={"text": SOS_TEXT, "acting_for_user_id": str(baba_id)})

    assert client.request("DELETE", "/me", headers=rahul, json={"code": "123456"}).status_code == 400
    assert client.post("/me/delete/code", headers=rahul).status_code == 202
    response = client.request("DELETE", "/me", headers=rahul, json={"code": "123456"})
    assert response.status_code == 200, response.text
    assert response.json()["consents_revoked"] == 5
    assert response.json()["credit_reports_deleted"] == 1
    assert response.json()["cases_deleted"] == 1

    session.expire_all()
    assert session.get(User, rahul_id) is None
    for model in (AAConsent, Account, Holding, UserConsent, CreditReport):
        assert session.execute(select(model).where(model.user_id == rahul_id)).first() is None, model.__name__
    withdrawn = session.execute(select(AuditLog).where(AuditLog.action == "credit.consent_revoked")).scalar_one()
    assert withdrawn.actor_user_id == rahul_id
    assert session.execute(select(Case).where(Case.user_id == rahul_id)).first() is None
    # Baba's policy schedule, which Rahul uploaded, stays Baba's.
    [policy] = session.execute(select(VaultDocument).where(VaultDocument.owner_user_id == baba_id)).scalars().all()
    assert policy.user_id == baba_id
    assert client.get("/vault/documents", headers=people["baba"]).json()[0]["title"].startswith("Policy schedule")
    # The audit log keeps only a pseudonymous record of the deletion, and still verifies.
    deleted = session.execute(select(AuditLog).where(AuditLog.action == "privacy.account_deleted")).scalar_one()
    assert deleted.actor_user_id == rahul_id
    assert verify_audit_chain(session).ok
    assert client.get("/me", headers=rahul).status_code == 401


# --- purpose limitation ---------------------------------------------------------------------------------------


def test_data_is_used_only_for_the_purposes_consented_to(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    # Re-label Rahul's consent as one given only for the readiness check.
    session.execute(update(AAConsent).values(template="readiness_full"))
    session.commit()
    opened = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    # Money SOS still plans, but without his bank data: the gateway refused it for this purpose.
    assert opened.status_code == 201, opened.text
    assert opened.json()["plan"]["pay_now"] == "0.00"
    assert "liquid_balance" not in {fact["key"] for fact in opened.json()["facts"]}
    denials = session.execute(select(AuditLog).where(AuditLog.action == "gateway.deny")).scalars().all()
    assert [entry.tool for entry in denials] == ["aa.fetch_fi_data"]

    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    client.post("/dev/signals/run")
    alerts = client.get("/alerts", headers=people["rahul"]).json()
    assert not [a for a in alerts if a["type"] in ("emi_bounce", "bill_shock")], "not consented for alerts"
    assert client.get("/readiness", headers=people["rahul"]).json()["components"]["emergency_fund"]["points"] != "0.00"


# --- every route behind sign-in -------------------------------------------------------------------------------

# Public by design: health, sign-in, the AA's webhook and NHCX's callbacks (each authenticates itself), the consent
# template catalogue (no personal data), and dev-only routes that do not exist in production.
PUBLIC = (
    "/health",
    "/auth/",
    "/aa/webhooks",
    "/nhcx/v1/",
    "/aa/templates",
    "/dev/",
    "/demo/start",
    "/demo/available",
    "/mock-aa/",
    "/docs",
    "/openapi.json",
)


def _concrete(path: str) -> str:
    return "/".join(str(uuid.uuid4()) if part.startswith("{") else part for part in path.split("/"))


def test_every_user_route_needs_sign_in(client: TestClient) -> None:
    checked = 0
    for path, operations in client.app.openapi()["paths"].items():  # type: ignore[attr-defined]
        if path.startswith(PUBLIC):
            continue
        for method in operations:
            response = client.request(method.upper(), _concrete(path), json={})
            assert response.status_code == 401, f"{method.upper()} {path} answered {response.status_code}"
            checked += 1
    assert checked > 40


# --- headers, request ids, limits -----------------------------------------------------------------------------


def test_security_headers_and_request_ids(client: TestClient) -> None:
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert len(response.headers["x-request-id"]) == 32
    echoed = client.get("/health", headers={"X-Request-ID": "demo-req-0001"})
    assert echoed.headers["x-request-id"] == "demo-req-0001"
    junk = client.get("/health", headers={"X-Request-ID": "bad id <script>"})
    assert junk.headers["x-request-id"] != "bad id <script>"


def test_sign_in_codes_are_rate_limited_per_phone(client: TestClient) -> None:
    def ask(phone: str) -> Any:
        return client.post("/auth/otp/request", json={"phone": phone})

    assert [ask("+910000000555").status_code for _ in range(3)] == [202, 202, 202]
    limited = ask("+910000000555")
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0
    assert ask("+910000000556").status_code == 202, "another number is not affected"
