from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from core.config import get_settings
from core.gateway.audit import verify_audit_chain
from core.security.lookups import phone_lookup
from db.models import (
    AAConsent,
    Account,
    AuditLog,
    CreditReport,
    FamilyMember,
    FamilyScope,
    FISnapshot,
    Goal,
    Holding,
    Policy,
    PolicyClause,
    Transaction,
    User,
)


def seed(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.post("/dev/seed/rahul", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "env": "test", "database": "sqlite"}


def test_seed_creates_the_rahul_scenario(client: TestClient, session: Session) -> None:
    body = seed(client)
    assert body["counts"] == {
        "users": 2,
        "family_members": 1,
        # Rahul's consents, each holding its own copy of what it fetched: cash-flow alerts (12 months), affordability,
        # insights and what-ifs (6 months each), and net worth (current values only: two balances and five
        # holdings, no transactions). Baba has none.
        "aa_consents": 5,
        "fi_snapshots": 15,
        "accounts": 2,
        "transactions": 500 + 3 * 251,
        "holdings": 5,
        "policies": 1,
        "vault_documents": 1,
        "goals": 2,
        "credit_consents": 1,
    }
    rahul = session.execute(select(User).where(User.phone_lookup == phone_lookup("+910000000101"))).scalar_one()
    goals = session.execute(select(Goal).order_by(Goal.created_at)).scalars().all()
    assert [(g.user_id, g.name, g.type, g.target_amount, g.current_savings) for g in goals] == [
        (rahul.id, "Emergency fund", "emergency_fund", Decimal("150000.00"), Decimal("60000.00")),
        (rahul.id, "Car", "vehicle", Decimal("800000.00"), Decimal("120000.00")),
    ]
    assert (rahul.name, rahul.language, rahul.city) == ("Rahul Deshmukh", "hinglish", "Pune (Hinjewadi)")

    balances = {
        number: balance for number, balance in session.execute(select(Account.masked_number, Account.current_balance))
    }
    assert balances == {"XXXXXXXX4521": Decimal("11000.00"), "XXXXXXXX7710": Decimal("60000.00")}

    policy = session.execute(select(Policy)).scalar_one()
    assert (policy.sum_insured, policy.room_rent_cap_type, policy.room_rent_cap_value) == (
        Decimal("300000.00"),
        "percent_of_sum_insured",
        Decimal("1.00"),
    )
    assert str(policy.user_id) == body["users"]["baba"]
    clauses = session.execute(select(PolicyClause.clause_ref).order_by(PolicyClause.clause_ref)).scalars().all()
    assert "4.2" in clauses

    member = session.execute(select(FamilyMember)).scalar_one()
    assert str(member.member_user_id) == body["users"]["rahul"]
    scopes = set(session.execute(select(FamilyScope.scope)).scalars())
    assert scopes == {"view_policy", "raise_claim", "track_case"}


def test_every_seeded_fact_has_evidence(client: TestClient, session: Session) -> None:
    seed(client)
    for model in (Account, Transaction, Policy):
        missing = session.execute(
            select(func.count())
            .select_from(model)
            .where((model.source == "") | (model.source_ref == "") | model.observed_at.is_(None))
        ).scalar_one()
        assert missing == 0, model.__name__
    ref = session.execute(select(Transaction.source_ref).limit(1)).scalar_one()
    assert ref.startswith("fi_snapshot:") and "#SYN-" in ref


def test_sensitive_values_are_ciphertext_in_the_database(client: TestClient, engine: Engine) -> None:
    seed(client)
    with engine.connect() as connection:
        raw_phone, raw_name = connection.execute(text("SELECT phone, name FROM users LIMIT 1")).one()
        raw_payload = connection.execute(text("SELECT payload_encrypted FROM fi_snapshots LIMIT 1")).scalar_one()
        raw_narration = connection.execute(text("SELECT narration FROM transactions LIMIT 1")).scalar_one()
    for blob in (raw_phone, raw_name, raw_payload, raw_narration):
        assert bytes(blob).startswith(b"SE1")
    assert b"+9100" not in bytes(raw_phone)
    assert b"Deshmukh" not in bytes(raw_name)
    assert b"11000" not in bytes(raw_payload)


def test_seed_is_idempotent(client: TestClient, session: Session) -> None:
    first = seed(client)
    second = seed(client)
    assert second["replaced_users"] == 2
    assert first["users"] != second["users"]
    assert session.execute(select(func.count()).select_from(User)).scalar_one() == 2
    assert session.execute(select(func.count()).select_from(Transaction)).scalar_one() == 1253
    assert session.execute(select(func.count()).select_from(CreditReport)).scalar_one() == 1
    # The audit log keeps both seeds and stays a valid chain.
    seeds = session.execute(select(func.count()).where(AuditLog.action == "dev.seed.rahul")).scalar_one()
    assert seeds == 2
    assert verify_audit_chain(session).ok


def test_seed_without_family_circle(client: TestClient, session: Session) -> None:
    body = seed(client, family_circle="false")
    assert body["family_circle_id"] is None
    assert session.execute(select(func.count()).select_from(FamilyMember)).scalar_one() == 0


@pytest.mark.parametrize(
    ("template", "other_template"),
    [
        ("cashflow_alerts", "affordability"),
        ("affordability", "cashflow_alerts"),
        ("insights", "what_if"),
        ("what_if", "insights"),
        ("net_worth", "cashflow_alerts"),
    ],
)
def test_deleting_a_consent_deletes_only_the_data_fetched_under_it(
    client: TestClient, session: Session, template: str, other_template: str
) -> None:
    seed(client)
    consent = session.execute(select(AAConsent).where(AAConsent.template == template)).scalar_one()
    other = session.execute(select(AAConsent).where(AAConsent.template == other_template)).scalar_one()

    def held(model: Any, consent_id: Any) -> int:
        statement = select(func.count()).select_from(model)
        if model is Transaction:
            statement = statement.join(Account)
        column = {Account: Account.consent_id, Transaction: Account.consent_id, Holding: Holding.consent_id}.get(
            model, FISnapshot.consent_id
        )
        return int(session.execute(statement.where(column == consent_id)).scalar_one())

    kept = {model: held(model, other.id) for model in (FISnapshot, Account, Transaction)}
    held_before = held(Holding, consent.id)
    assert (held_before > 0) == (template == "net_worth"), "only the net-worth consent fetched holdings"
    session.delete(consent)
    session.commit()
    for model in (FISnapshot, Account, Transaction, Holding):
        assert held(model, consent.id) == 0, model.__name__
    for model in (FISnapshot, Account, Transaction):
        assert held(model, other.id) == kept[model] > 0, f"{model.__name__} of the other consent stays"
    # The uploaded policy was not fetched under the consent, so it stays.
    assert session.execute(select(func.count()).select_from(Policy)).scalar_one() == 1


def test_snapshot_payload_round_trips_and_expires_with_data_life(client: TestClient, session: Session) -> None:
    seed(client)
    cashflow = session.execute(select(AAConsent).where(AAConsent.template == "cashflow_alerts")).scalar_one()
    snapshot = session.execute(
        select(FISnapshot).where(FISnapshot.fip_id == "MOCK-FIP-DEMOBANK", FISnapshot.consent_id == cashflow.id)
    ).scalar_one()
    assert snapshot.payload["synthetic"] is True
    account = snapshot.payload["account"]
    assert account["summary"]["currentBalance"] == "11000.00"
    assert (
        len(account["transactions"]["transaction"])
        == session.execute(
            select(func.count())
            .select_from(Transaction)
            .join(Account)
            .where(Account.masked_number == "XXXXXXXX4521", Account.consent_id == cashflow.id)
        ).scalar_one()
    )
    assert (snapshot.delete_after - snapshot.fetched_at).days == 90
    affordability = session.execute(select(AAConsent).where(AAConsent.template == "affordability")).scalar_one()
    afford = session.execute(
        select(FISnapshot).where(FISnapshot.fip_id == "MOCK-FIP-DEMOBANK", FISnapshot.consent_id == affordability.id)
    ).scalar_one()
    assert (afford.delete_after - afford.fetched_at).days == 30, "the affordability consent keeps data 30 days"


def test_time_travel_moves_the_clock_and_is_audited(client: TestClient, session: Session) -> None:
    body = client.post("/dev/time-travel", params={"date": "2026-12-02"}).json()
    assert body["mode"] == "offset"
    assert body["now_ist"].startswith("2026-12-02T09:00")

    frozen = client.post("/dev/time-travel", params={"date": "2026-12-09T02:10", "freeze": "true"}).json()
    assert (frozen["mode"], frozen["now_ist"]) == ("frozen", "2026-12-09T02:10:00+05:30")
    assert client.get("/dev/clock").json()["now_ist"] == "2026-12-09T02:10:00+05:30"

    entry = session.execute(select(AuditLog).order_by(AuditLog.seq.desc()).limit(1)).scalar_one()
    assert entry.action == "dev.time_travel"
    assert entry.created_at.isoformat() == "2026-12-08T20:40:00+00:00"

    assert client.delete("/dev/time-travel").json()["mode"] == "real"
    assert client.post("/dev/time-travel", params={"date": "soon"}).status_code == 422


def test_audit_verify_endpoint(client: TestClient) -> None:
    seed(client)
    body = client.get("/dev/audit/verify").json()
    assert body["ok"] is True
    assert body["checked"] >= 3


def test_dev_routes_are_absent_in_production(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    from saathi_api.main import create_app

    monkeypatch.setenv("SAATHI_ENV", "production")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as production:
            assert production.post("/dev/seed/rahul").status_code == 404
            assert production.post("/dev/time-travel", params={"date": "2026-12-02"}).status_code == 404
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
