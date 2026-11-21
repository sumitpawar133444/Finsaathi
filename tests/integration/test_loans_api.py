"""Loans and affordability through the HTTP API (M11): the lender catalogue, the comparison and POST /afford, with
consent gating, evidence on every number and input validation. The clock is frozen at the Rahul anchor."""

from __future__ import annotations

import json
import uuid
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.assistant.guard import numbers_in
from core.clock import get_clock, parse_travel_target
from core.gateway import internal_tools
from core.gateway.gateway import CallContext, GatewayDenied
from core.gateway.internal_tools import AFFORD_TOOL
from core.gateway.registry import default_gateway
from db.models import AAConsent, AuditLog, User

FACT_KEYS = {"key", "label", "value", "source", "source_ref", "observed_at"}
DISCLAIMER_START = "Indicative rates published by each lender"


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def facts_of(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {fact["key"]: fact for fact in body["facts"]}


def test_lenders_lists_the_catalogue_with_pages_and_dates(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    assert client.get("/lenders").status_code == 401
    body = client.get("/lenders", headers=people["rahul"]).json()
    assert body["disclaimer"].startswith(DISCLAIMER_START) and body["ranking"] == "worst_case_total_cost"
    assert len(body["lenders"]) >= 10
    for lender in body["lenders"]:
        for product in lender["products"]:
            assert product["url"].startswith("https://") and product["last_verified"] == "2026-11-15"
            assert not {"commission", "commission_pct", "payout", "margin"} & set(product)


def test_compare_ranks_car_loans_and_shows_each_source(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    params = {"category": "car", "amount": 640000, "tenure_months": 60}
    response = client.get("/loans/compare", headers=people["rahul"], params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["category"], body["amount"], body["tenure_months"]) == ("car", "640000", 60)
    assert body["disclaimer"].startswith(DISCLAIMER_START)
    quotes = body["quotes"]
    assert [q["rank"] for q in quotes] == list(range(1, len(quotes) + 1))
    known = [Decimal(q["total_cost_max"]) for q in quotes if q["eligible"] and q["total_cost_max"] is not None]
    assert known == sorted(known)
    assert quotes[0]["lender_name"] == "State Bank of India"
    assert all(q["url"].startswith("https://") and q["last_verified"] for q in quotes)
    default = client.get("/loans/compare", headers=people["rahul"], params={"category": "home", "amount": 3000000})
    assert default.json()["tenure_months"] == 240


@pytest.mark.parametrize(
    "params",
    [
        {"category": "car", "amount": 0},
        {"category": "car", "amount": -5},
        {"category": "car", "amount": "lots"},
        {"category": "gold", "amount": 100000},
        {"category": "car", "amount": 100000, "tenure_months": 2},
        {"category": "car", "amount": 100000, "tenure_months": 361},
        {"amount": 100000},
    ],
)
def test_compare_refuses_bad_input(
    client: TestClient, people: dict[str, dict[str, str]], params: dict[str, Any]
) -> None:
    assert client.get("/loans/compare", headers=people["rahul"], params=params).status_code == 422


def afford_reads(session: Session) -> list[AuditLog]:
    """Gateway entries (allowed or denied) for the affordability read."""
    return list(session.execute(select(AuditLog).where(AuditLog.tool == AFFORD_TOOL)).scalars())


def test_afford_uses_rahuls_consented_accounts(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    response = client.post("/afford", headers=people["rahul"], json={"item": "car", "price": 800000})
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["category"], body["data_source"], body["needs"]) == ("car", "accounts", [])
    # Read through the gateway, under Rahul's affordability consent, and audited.
    [entry] = afford_reads(session)
    affordability = session.execute(select(AAConsent).where(AAConsent.template == "affordability")).scalar_one()
    assert (entry.action, entry.consent_id) == ("gateway.allow", affordability.id)
    assert body["verdict"] in ("yes", "yes_with_plan", "not_now")
    assert body["disclaimer"].startswith(DISCLAIMER_START)
    facts = facts_of(body)
    for key in ("monthly_income", "monthly_expenses", "existing_emis", "savings"):
        assert facts[key]["source"] == "aa:mock", key
    assert facts["monthly_income"]["value"] == "92000"
    assert facts["existing_emis"]["value"] == "14200.00"
    assert facts["price"]["source"] == "user_input"
    ids = [s["id"] for s in body["scenarios"]]
    assert ids[0] == "cash" and {"loan_20_down", "loan_10_down", "loan_0_down"} <= set(ids)
    assert body["quotes"] and all(q["category"] == "car" and q["url"] for q in body["quotes"])
    for fact in body["facts"]:
        assert set(fact) == FACT_KEYS and fact["source"] and fact["source_ref"] and fact["observed_at"]
    loan_facts = [f for f in body["facts"] if f["key"].endswith("_rate_max")]
    assert loan_facts and all(f["source"].startswith("https://") for f in loan_facts)


def test_every_scenario_number_has_a_fact(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = client.post("/afford", headers=people["rahul"], json={"item": "car", "price": 800000}).json()
    allowed = numbers_in(json.dumps([fact["value"] for fact in body["facts"]]))
    for scenario in body["scenarios"]:
        for key in ("upfront", "down_payment", "emi_min", "emi_max", "total_cost_max", "wait_months"):
            if scenario[key] is not None:
                assert Decimal(str(scenario[key])) in allowed, (scenario["id"], key)


def test_a_wait_beyond_the_limit_shows_the_limit_not_the_months(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    body = client.post("/afford", headers=people["rahul"], json={"item": "car", "price": 800000}).json()
    [wait] = [s for s in body["scenarios"] if s["kind"] == "wait"]
    assert (wait["status"], wait["reason"], wait["wait_months"]) == ("not_possible", "wait_too_long", None)
    assert body["recommended"] is None and body["goal_impact"] is None
    facts = facts_of(body)
    assert "wait_wait_months" not in facts
    limit = facts["wait_long_months"]
    assert (limit["value"], limit["source"]) == (36, "saathi_config")
    assert limit["source_ref"] == "config/rules/affordability.yaml:wait_long_months"
    assert limit["observed_at"] == "2026-11-15"


def never(*_: Any, **__: Any) -> Any:
    raise AssertionError("read account data without a consent for affordability checks")


def test_without_consent_or_numbers_afford_asks_and_reads_nothing(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(internal_tools, "load_finance", never)
    body = client.post("/afford", headers=people["baba"], json={"item": "car", "price": 800000}).json()
    assert (body["verdict"], body["data_source"], body["scenarios"]) == (None, None, [])
    assert body["needs"] == ["monthly_income", "monthly_expenses"]
    assert len(body["quotes"]) == 3 and body["disclaimer"].startswith(DISCLAIMER_START)
    assert [f["key"] for f in body["facts"]] == ["price"]
    assert afford_reads(session) == []


def test_the_cash_flow_consent_alone_is_never_used_for_affordability(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    rahul = people["rahul"]
    consents = client.get("/aa/consents", headers=rahul).json()
    affordability = next(c for c in consents if c["template"] == "affordability")
    client.post(f"/aa/consents/{affordability['id']}/revoke", headers=rahul)
    active = [c for c in client.get("/aa/consents", headers=rahul).json() if c["status"] == "ACTIVE"]
    # Neither cash-flow alerts nor the M12 insights, what-if and net-worth consents cover affordability.
    assert {c["template"] for c in active} == {"cashflow_alerts", "insights", "what_if", "net_worth"}
    cashflow = next(c for c in active if c["template"] == "cashflow_alerts")
    assert cashflow["data_held"]["transactions"] == 500

    monkeypatch.setattr(internal_tools, "load_finance", never)
    body = client.post("/afford", headers=rahul, json={"item": "car", "price": 800000}).json()
    assert (body["verdict"], body["data_source"]) == (None, None)
    assert body["needs"] == ["monthly_income", "monthly_expenses"]
    assert [f["key"] for f in body["facts"]] == ["price"]
    assert afford_reads(session) == [], "no gateway call, so nothing fetched and nothing to deny"


def test_the_gateway_reads_only_data_fetched_for_the_calls_purpose(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = session.get(User, uuid.UUID(people["rahul"]["X-Saathi-User"]))
    assert rahul is not None
    gateway = default_gateway()
    tools = frozenset({"aa.fetch_fi_data", AFFORD_TOOL})
    for purpose in ("money_sos", "affordability_check"):
        ctx = CallContext(session, rahul, None, tools, purposes=frozenset({purpose}))
        cash = gateway.invoke("aa.fetch_fi_data", {"window_days": 7}, ctx).data
        assert cash["liquid_balance"] == "71000.00", f"one copy of each account for {purpose}"
    # The affordability read serves only its own purpose: a Money SOS context cannot use it to read cash-flow data.
    for purposes in (frozenset(), frozenset({"money_sos", "emi_bounce_predictor"})):
        with pytest.raises(GatewayDenied, match="consent"):
            gateway.invoke(AFFORD_TOOL, {}, CallContext(session, rahul, None, tools, purposes=purposes))
    allowed = CallContext(session, rahul, None, tools, purposes=frozenset({"money_sos", "affordability_check"}))
    assert gateway.invoke(AFFORD_TOOL, {}, allowed).data["figures"]["savings"]["value"] == "71000.00"


def test_typed_numbers_give_a_verdict_without_accounts(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    typed = {"monthly_income": 150000, "monthly_expenses": 50000, "existing_emis": 0, "savings": 300000}
    body = client.post("/afford", headers=people["baba"], json={"item": "car", "price": 800000, **typed}).json()
    assert (body["data_source"], body["verdict"]) == ("you_entered", "yes_with_plan")
    recommended = next(s for s in body["scenarios"] if s["id"] == body["recommended"])
    assert recommended["kind"] == "loan" and recommended["lender"]["url"].startswith("https://")
    assert facts_of(body)["monthly_income"]["source_ref"] == "POST /afford#monthly_income"
    partial = client.post(
        "/afford", headers=people["baba"], json={"item": "phone", "price": 50000, "monthly_income": 90000}
    ).json()
    assert (partial["verdict"], partial["needs"]) == (None, ["monthly_expenses"])
    defaults = client.post(
        "/afford",
        headers=people["baba"],
        json={"item": "phone", "price": 50000, "monthly_income": 90000, "monthly_expenses": 40000},
    ).json()
    assert defaults["verdict"] is not None
    assert facts_of(defaults)["savings"]["source"] == "saathi_default"


def test_typed_numbers_win_over_account_data(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = client.post(
        "/afford", headers=people["rahul"], json={"item": "phone", "price": 30000, "monthly_income": 120000}
    ).json()
    facts = facts_of(body)
    assert body["data_source"] == "mixed"
    assert (facts["monthly_income"]["source"], facts["monthly_income"]["value"]) == ("user_input", "120000")
    assert facts["savings"]["source"] == "aa:mock"


def test_the_goal_impact_names_rahuls_car_goal(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    typed = {"monthly_income": 150000, "monthly_expenses": 60000, "existing_emis": 14200, "savings": 250000}
    body = client.post("/afford", headers=people["rahul"], json={"item": "bike", "price": 150000, **typed}).json()
    impact = body["goal_impact"]
    assert impact is not None and impact["goal_name"] == "Car", "the emergency fund is skipped"
    assert impact["contribution"] == "15000.00"
    if impact["affected"]:
        assert impact["delay_months"] > 0 and facts_of(body)["goal_delay_months"]["value"] == impact["delay_months"]


@pytest.mark.parametrize(
    "body",
    [
        {"item": "car", "price": 0},
        {"item": "car", "price": -1},
        {"item": "", "price": 1000},
        {"item": "car", "price": 1000, "down_payment": 2000},
        {"item": "car", "price": 1000, "category": "gold"},
        {"item": "car", "price": 1000, "commission": 5},
        {"item": "car", "price": 1000, "savings": -1},
    ],
)
def test_afford_refuses_bad_input(client: TestClient, people: dict[str, dict[str, str]], body: dict[str, Any]) -> None:
    assert client.post("/afford", headers=people["rahul"], json=body).status_code == 422
    assert client.post("/afford", json={"item": "car", "price": 1000}).status_code == 401
