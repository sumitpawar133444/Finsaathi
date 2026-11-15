"""Credit health over HTTP (M12): the credit_report consent (Saathi's own record, audited), the mock bureau, Saathi's
estimate (not a bureau score), simulations, and withdrawal deleting the report."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import get_settings
from db.models import AuditLog, CreditReport, UserConsent
from integrations.bureau import factory


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


@pytest.fixture(autouse=True)
def _fresh_bureau() -> Iterator[None]:
    factory.set_bureau_provider(None)
    yield
    factory.set_bureau_provider(None)


def actions(session: Session, prefix: str = "credit.") -> list[str]:
    session.expire_all()
    rows = session.execute(select(AuditLog.action).where(AuditLog.action.like(f"{prefix}%")).order_by(AuditLog.seq))
    return list(rows.scalars())


def test_credit_estimate_from_the_seeded_report(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    response = client.get("/credit", headers=people["rahul"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["status"], body["score"], body["band"], body["band_label"]) == ("ok", 835, "excellent", "Excellent")
    assert (body["model"], body["scale"]) == ("saathi-credit-v1", {"min": 300, "max": 900})
    assert body["label"] == "Saathi's estimate, not your bureau score"
    assert "not a score from CIBIL" in body["disclaimer"]
    assert [f["id"] for f in body["factors"]] == [
        "payment_history",
        "utilisation",
        "credit_age",
        "credit_mix",
        "new_credit",
    ]
    report = body["report"]
    assert (report["synthetic"], report["provider"], report["as_of"]) == (True, "mock", "2026-12-01")
    assert report["accounts"][0]["account_id"] == "XXXXXX5521"
    assert [s["scenario"] for s in body["simulations"]] == [
        "pay_card_to_10",
        "take_small_loan",
        "miss_one_emi",
        "close_oldest_card",
    ]
    assert body["consent"]["used_by"] == ["credit_health", "net_worth_liabilities"]
    for fact in body["facts"]:
        assert fact["source"] and fact["source_ref"] and fact["observed_at"], fact
    facts = {f["key"]: f for f in body["facts"]}
    assert facts["score"]["source"] == "saathi_calculation"
    assert facts["account_XXXXXX0418_limit"]["source"] == "bureau:mock"
    assert facts["weight_payment_history"]["source"] == "saathi_config"


def test_simulations(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    paid = client.post("/credit/simulate", headers=rahul, json={"scenario": "pay_card_to_10"}).json()
    assert (paid["before"]["score"], paid["after"]["score"], paid["change"]) == (835, 855, 20)
    assert [f["id"] for f in paid["changed_factors"]] == ["utilisation"]
    missed = client.post("/credit/simulate", headers=rahul, json={"scenario": "miss_one_emi"}).json()
    assert missed["change"] == -60
    assert client.post("/credit/simulate", headers=rahul, json={"scenario": "buy_a_yacht"}).status_code == 422
    # The stored report is never changed by a simulation.
    assert client.get("/credit", headers=rahul).json()["score"] == 835


def test_consent_is_explicit_and_audited(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    refused = client.get("/credit", headers=baba)
    assert refused.status_code == 403
    assert refused.json()["needs_consent"] == "credit_report"
    assert "fetch your credit report" in refused.json()["consent"]["text"]
    assert client.post("/credit/simulate", headers=baba, json={"scenario": "miss_one_emi"}).status_code == 403
    assert client.post("/credit/consent", headers=baba, json={"agree": False}).status_code == 422
    assert client.post("/credit/consent", headers=baba, json={}).status_code == 422
    before = actions(session)
    given = client.post("/credit/consent", headers=baba, json={"agree": True})
    assert given.status_code == 201
    # The mock bureau has no history for Baba: the consent is kept and that is said plainly.
    assert (given.json()["status"], given.json()["score"]) == ("no_record", None)
    assert actions(session)[len(before) :] == ["credit.consent_granted", "credit.no_record"]
    assert client.post("/credit/simulate", headers=baba, json={"scenario": "miss_one_emi"}).status_code == 404


def test_withdrawing_deletes_the_report(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    response = client.delete("/credit/consent", headers=rahul)
    assert response.status_code == 200
    assert (response.json()["revoked"], response.json()["deleted"]) == (True, {"reports": 1})
    assert response.json()["consent"]["revoked_at"] is not None
    session.expire_all()
    assert session.execute(select(func.count()).select_from(CreditReport)).scalar_one() == 0
    assert session.execute(select(func.count()).select_from(UserConsent)).scalar_one() == 1, "the record stays"
    assert client.get("/credit", headers=rahul).status_code == 403
    assert client.delete("/credit/consent", headers=rahul).status_code == 404
    # Consenting again fetches a fresh report.
    again = client.post("/credit/consent", headers=rahul, json={"agree": True})
    assert (again.status_code, again.json()["score"]) == (201, 835)
    assert actions(session)[-3:] == ["credit.consent_revoked", "credit.consent_granted", "credit.report_fetched"]


def test_a_stale_report_is_fetched_again(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    get_clock().travel_to(parse_travel_target("2027-01-15T10:00"), freeze=True)
    assert client.get("/credit", headers=people["rahul"]).json()["score"] == 835
    assert actions(session).count("credit.report_fetched") == 2  # the seed's, then this one
    assert session.execute(select(func.count()).select_from(CreditReport)).scalar_one() == 1


def test_production_has_no_bureau_yet(
    client: TestClient, people: dict[str, dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    production = get_settings().model_copy(update={"env": "production"})
    monkeypatch.setattr(factory, "get_settings", lambda: production)
    response = client.get("/credit", headers=people["rahul"])
    assert response.status_code == 503
    assert "No credit bureau is connected" in response.json()["detail"]
