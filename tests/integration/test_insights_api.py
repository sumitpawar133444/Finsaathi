"""M12 over HTTP: GET /insights, GET /cashflow/what-if and GET /net-worth on the seeded Rahul scenario. Each reads
only data under its own consent template, through its own gateway tool (audited); without it, 403 and nothing read."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.decision.loans import best_eligible, compare
from db.models import AAConsent, AuditLog, Holding


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def consent_id(client: TestClient, who: dict[str, str], template: str) -> str:
    return str(next(c["id"] for c in client.get("/aa/consents", headers=who).json() if c["template"] == template))


def revoke(client: TestClient, who: dict[str, str], template: str) -> dict[str, Any]:
    response = client.post(f"/aa/consents/{consent_id(client, who, template)}/revoke", headers=who)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def tool_calls(session: Session, tool: str, action: str = "gateway.allow") -> list[AuditLog]:
    session.expire_all()
    return list(session.execute(select(AuditLog).where(AuditLog.tool == tool, AuditLog.action == action)).scalars())


def assert_facts_have_evidence(body: dict[str, Any]) -> None:
    assert body["facts"]
    for fact in body["facts"]:
        assert fact["source"] and fact["source_ref"] and fact["observed_at"], fact


# --- insights -------------------------------------------------------------------------------------------------


def test_insights_for_the_last_whole_month(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    response = client.get("/insights", headers=people["rahul"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["month"], body["month_label"], body["complete"]) == ("2026-11", "November 2026", True)
    assert (body["income"], body["spending"], body["savings"]) == ("92000.00", "99348.00", "-7348.00")
    assert body["invested"] == "5000.00"
    categories = {c["category"]: c for c in body["categories"]}
    # The Diwali card bill (1.58x the usual) is the month's biggest change.
    assert (categories["credit_card"]["amount"], categories["credit_card"]["change"]) == ("38000.00", "12000.00")
    assert "transfer" not in categories and "investment" not in categories
    assert body["month_over_month"]["change_pct"] == 14
    assert body["upcoming"]["items"][0] == {
        **body["upcoming"]["items"][0],
        "kind": "emi",
        "amount": "14200.00",
        "due_date": "2026-12-05",
    }
    assert body["debt"]["monthly_emis"] == "14200.00"
    health = body["health"]
    assert (health["score"], health["band"], health["max"]) == (38, "needs_attention", 100)
    assert {p["key"]: p["points"] for p in health["parts"]} == {
        "savings_rate": 0,
        "emi_burden": 15,
        "emergency_fund": 3,
        "cash_before_salary": 20,
    }
    assert "Not the crisis readiness score" in health["about"]
    assert {tip["kind"] for tip in body["tips"]} == {"spending_change", "emi_due", "shortfall", "emergency_fund"}
    emergency = next(tip for tip in body["tips"] if tip["kind"] == "emergency_fund")
    assert emergency["data"]["goal_target"] == "150000.00", "the user's own emergency-fund goal"
    assert_facts_have_evidence(body)
    facts = {f["key"]: f for f in body["facts"]}
    assert facts["income"]["source"] == "aa:mock"
    assert facts["health_weight_savings_rate"]["source"] == "saathi_config"
    assert facts["goal_target"]["source"] == "user_input"
    # Read through its own gateway tool, under the insights consent.
    [call] = tool_calls(session, "aa.fetch_insights_data")
    assert str(call.consent_id) == consent_id(client, people["rahul"], "insights")


def test_insights_for_a_chosen_month_and_bad_months(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    october = client.get("/insights", headers=rahul, params={"month": "2026-10"}).json()
    assert (october["month"], october["spending"]) == ("2026-10", "87348.00")
    december = client.get("/insights", headers=rahul, params={"month": "2026-12"}).json()
    assert december["complete"] is False
    for month, status in (("2027-01", 422), ("2025-12", 422), ("2026-13", 422), ("nov", 422)):
        assert client.get("/insights", headers=rahul, params={"month": month}).status_code == status, month


def test_insights_need_their_own_consent(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = client.get("/insights", headers=people["baba"])
    assert baba.status_code == 403
    assert baba.json() == {
        "detail": "This needs your consent first.",
        "needs_consent": "insights",
        "purpose": "spending_insights",
    }
    # Rahul's cash-flow alerts and affordability consents hold the same bank data, but never stretch to insights.
    revoke(client, people["rahul"], "insights")
    response = client.get("/insights", headers=people["rahul"])
    assert (response.status_code, response.json()["needs_consent"]) == (403, "insights")
    assert tool_calls(session, "aa.fetch_insights_data") == [], "nothing called without the consent"


# --- what-ifs -------------------------------------------------------------------------------------------------


def test_what_if_salary_late(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    rahul = people["rahul"]
    plain = client.get("/cashflow/what-if", headers=rahul).json()
    assert (plain["horizon_days"], len(plain["days"])) == (30, 30)
    assert plain["shortfall"] == {
        "amount": "4800.00",
        "first_date": "2026-12-05",
        "first_amount": "4400.00",
        "lowest_date": "2026-12-06",
        "lowest_balance": "-4800.00",
    }
    late = client.get("/cashflow/what-if", headers=rahul, params={"salary_delay_days": 10}).json()
    assert late["scenario"] == {"salary_delay_days": 10, "skip": []}
    assert (late["salary"]["usual_date"], late["salary"]["expected_date"]) == ("2026-12-07", "2026-12-17")
    assert late["shortfall"]["amount"] == "27649.00"
    assert late["without_what_if"]["amount"] == "4800.00"
    kinds = {fix["kind"] for fix in late["fixes"]}
    # The card bill (the 18th) still falls after a salary 10 days late (the 17th), so it isn't a fix yet.
    assert kinds == {"use_savings", "shift_emi", "defer_bill", "bridge_loan"}
    later = client.get("/cashflow/what-if", headers=rahul, params={"salary_delay_days": 15}).json()
    card = next(f for f in later["fixes"] if f["kind"] == "card_minimum")
    assert (card["data"]["bill"], card["data"]["minimum_due"], card["cost"]) == ("24000.00", "1200", "798")
    shift = next(f for f in late["fixes"] if f["kind"] == "shift_emi")
    assert (shift["cost"], shift["cost_known"]) == (None, False), "no published fee: ask the lender"
    # The bridge loan is the catalogue's cheapest eligible personal loan, priced at its highest published rate and fee.
    bridge = next(f for f in late["fixes"] if f["kind"] == "bridge_loan")
    best = best_eligible(compare("personal", Decimal("27649.00"), 6))
    assert best is not None and bridge["lender"]["lender_id"] == best.lender_id
    assert Decimal(bridge["cost"]) == best.total_cost_max
    assert late["cheapest_plan"]["fix_ids"] == ["use_savings"] and late["cheapest_plan"]["cost"] == "0"
    assert late["cheapest_plan_without_loan"]["uses_loan"] is False
    assert_facts_have_evidence(late)
    calls = tool_calls(session, "aa.fetch_what_if_data")
    assert len(calls) == 3 and {str(c.consent_id) for c in calls} == {consent_id(client, rahul, "what_if")}


def test_what_if_skipping_a_bill(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    plain = client.get("/cashflow/what-if", headers=rahul, params={"salary_delay_days": 5}).json()
    sip = next(r for r in plain["recurring"] if r["category"] == "investment")
    transfer = next(r for r in plain["recurring"] if r["category"] == "transfer")
    skipped = client.get(
        "/cashflow/what-if",
        headers=rahul,
        params={"salary_delay_days": 5, "skip": f"{sip['id']},{transfer['id']}"},
    ).json()
    assert skipped["scenario"]["skip"] == sorted([sip["id"], transfer["id"]])
    saved = Decimal(plain["shortfall"]["amount"]) - Decimal(skipped["shortfall"]["amount"])
    assert saved == Decimal("8000.00"), "the 5,000 SIP and the 3,000 transfer fall before the late salary"
    assert {r["id"] for r in skipped["recurring"] if r["skipped"]} == {sip["id"], transfer["id"]}


def test_what_if_refuses_bad_input_and_needs_its_own_consent(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    assert client.get("/cashflow/what-if", headers=rahul, params={"salary_delay_days": 21}).status_code == 422
    assert client.get("/cashflow/what-if", headers=rahul, params={"skip": "nope"}).status_code == 422
    baba = client.get("/cashflow/what-if", headers=people["baba"])
    assert (baba.status_code, baba.json()["needs_consent"]) == (403, "what_if")
    # The cash-flow alerts consent promises warnings, not what-ifs: without the what-if consent nothing is read.
    revoke(client, rahul, "what_if")
    assert client.get("/cashflow/what-if", headers=rahul).status_code == 403
    assert client.get("/cashflow", headers=rahul).json()["accounts"], "the EMI predictor's own view still works"


# --- net worth ------------------------------------------------------------------------------------------------


def test_net_worth(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    response = client.get("/net-worth", headers=people["rahul"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["total_assets"], body["total_liabilities"], body["net_worth"]) == (
        "502750.00",
        "428300.00",
        "74450.00",
    )
    assert body["liquid"] == "176400.00", "bank balances and the fixed deposit"
    assert [a["asset_class"] for a in body["allocation"]] == [
        "mutual_funds",
        "fixed_deposits",
        "savings",
        "gold",
        "stocks",
    ]
    assert sum(Decimal(a["share"]) for a in body["allocation"]) == Decimal("0.9999")  # each rounded to 4 places
    assert [line["kind"] for line in body["liabilities"]] == ["home_loan", "credit_card", "credit_card"]
    assert body["liabilities_source"] == "credit_report" and body["needs"] == []
    assert {item["asset_class"] for item in body["not_covered"]} == {"retirement", "property"}
    assert body["trend"] is None and body["trend_note"]
    assert_facts_have_evidence(body)
    facts = {f["key"]: f for f in body["facts"]}
    assert facts["liability_XXXXXX5521"]["source"] == "bureau:mock"
    [call] = tool_calls(session, "aa.fetch_holdings")
    assert str(call.consent_id) == consent_id(client, people["rahul"], "net_worth")
    reads = session.execute(select(AuditLog).where(AuditLog.action == "credit.report_read")).scalars().all()
    assert len(reads) == 1, "the credit report read for liabilities is audited"


def test_net_worth_without_the_credit_consent(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    assert client.delete("/credit/consent", headers=rahul).status_code == 200
    body = client.get("/net-worth", headers=rahul).json()
    assert (body["total_assets"], body["total_liabilities"], body["net_worth"]) == ("502750.00", None, None)
    assert body["needs"] == ["credit_report"]


def test_revoking_the_net_worth_consent_deletes_the_holdings(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    assert session.execute(select(func.count()).select_from(Holding)).scalar_one() == 5
    body = revoke(client, rahul, "net_worth")
    assert body["deleted"]["holdings"] == 5 and body["deleted"]["transactions"] == 0
    session.expire_all()
    assert session.execute(select(func.count()).select_from(Holding)).scalar_one() == 0
    response = client.get("/net-worth", headers=rahul)
    assert (response.status_code, response.json()["needs_consent"]) == (403, "net_worth")
    assert client.get("/net-worth", headers=people["baba"]).status_code == 403


def test_holdings_are_read_only_for_net_worth(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    # Re-label the net-worth consent as given for the readiness check: its holdings no longer count for net worth.
    net_worth = session.get(AAConsent, __import__("uuid").UUID(consent_id(client, people["rahul"], "net_worth")))
    assert net_worth is not None
    net_worth.template = "readiness_full"
    session.commit()
    response = client.get("/net-worth", headers=people["rahul"])
    assert (response.status_code, response.json()["needs_consent"]) == (403, "net_worth")
