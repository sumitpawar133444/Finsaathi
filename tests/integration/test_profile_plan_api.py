"""C6 and C7 over HTTP on the seeded Rahul scenario: the living profile (GET/PATCH /profile, GET /profile/history),
the budget plan (GET/PUT /budget), the planner (POST /plan/simulate, saved scenarios, POST /plan/goals/{id}/on-track),
the assistant's scenario card, snapshots after uploads and the monthly job, consent revocation, export and deletion.

Rahul's figures at 2 Dec 2026 (window September to November 2026, data under his insights consent), hand-checked
from data/fixtures/rahul/scenario.json:
- income ₹92,000 (salary; the savings interest is not income);
- fixed costs ₹46,698: rent 21,000, home-loan EMI 14,200, money to Baba 8,000, electricity 1,850 + broadband 999,
  streaming 649 (the self-transfer and the SIP are not spending; the card bill is variable spending);
- variable spending ₹44,066: card bills (24,000 + 26,000 + 38,000) / 3 = 29,333, and the daily UPI spends by category;
- bank balances 11,000 + 60,000 = ₹71,000; essential spend (rent, EMI, family, utilities, groceries, transport,
  health) ₹55,332; 71,000 / 55,332 = 1.28 months.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from db.models import AuditLog, BudgetPlan, PlanScenario, ProfileOverride, ProfileSnapshot

SMS_FIXTURE = REPO_ROOT / "data" / "fixtures" / "sms" / "bank_sms.json"


def travel(when: str) -> None:
    get_clock().travel_to(parse_travel_target(when), freeze=True)


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    travel("2026-12-02T19:30")
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def ok(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()


def assert_facts(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    assert body["facts"]
    for fact in body["facts"]:
        assert fact["source"] and fact["source_ref"] and fact["observed_at"], fact
    return {f["key"]: f for f in body["facts"]}


def consent_id(client: TestClient, who: dict[str, str], template: str) -> str:
    return str(next(c["id"] for c in client.get("/aa/consents", headers=who).json() if c["template"] == template))


def snapshots(session: Session) -> list[ProfileSnapshot]:
    session.expire_all()
    return list(session.execute(select(ProfileSnapshot).order_by(ProfileSnapshot.taken_at)).scalars())


# --- the profile ----------------------------------------------------------------------------------------------


def test_rahuls_profile_is_hand_checked(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = ok(client.get("/profile", headers=people["rahul"]))
    assert body["window"] == {"from": "2026-09-01", "to": "2026-11-30", "months": 3}
    assert body["data_source"] == {
        "purpose": "spending_insights",
        "template": "insights",
        "aa_consents": 1,
        "statement_uploads": 0,
    }
    assert (body["income"]["monthly"], body["income"]["source"], body["income"]["average_credits"]) == (
        "92000.00",
        "computed",
        "92000.00",
    )
    assert [s["amount"] for s in body["income"]["salary_streams"]] == ["92000.00"]
    fixed = {c["category"]: c["amount"] for c in body["fixed_costs"]["by_category"]}
    assert fixed == {
        "rent": "21000.00",
        "emi": "14200.00",
        "family": "8000.00",
        "utilities": "2849.00",
        "subscription": "649.00",
    }
    assert body["fixed_costs"]["monthly_total"] == "46698.00"
    variable = {c["category"]: c["amount"] for c in body["variable_spending"]["by_category"]}
    assert variable == {
        "credit_card": "29333.00",
        "groceries": "5400.00",
        "food": "3883.00",
        "transport": "2533.00",
        "shopping": "1567.00",
        "health": "1350.00",
    }
    assert body["variable_spending"]["monthly_total"] == "44066.00"
    assert body["free_cash"] == "1236.00"
    assert body["emergency_fund"] == {
        "liquid": "71000.00",
        "essential_monthly": "55332.00",
        "months": "1.28",
        "target_months": "6",
        "target_source": "saathi_config",
        "target_amount": "331992.00",
        "gap": "260992.00",
    }
    assert body["debts"]["monthly_emis"] == "14200.00"
    assert [line["kind"] for line in body["debts"]["liabilities"]] == ["home_loan", "credit_card", "credit_card"]
    assert [(g["name"], g["target_date"]) for g in body["goals"]] == [
        ("Emergency fund", "2027-12-31"),
        ("Car", "2028-12-31"),
    ]
    assert body["goal_contributions"] == "23000.00"
    assert body["net_worth"]["net_worth"] is not None
    assert body["needs"] == []
    facts = assert_facts(body)
    assert facts["average_income"]["source"] == "aa:mock" and "3 months" in facts["average_income"]["source_ref"]
    assert facts["income"]["source"] == "saathi_calculation"
    assert facts["variable_credit_card"]["value"] == "29333.00"
    assert facts["emergency_months"]["value"] == "1.28"
    assert facts["emergency_fund_target_months"]["source"] == "saathi_config"


def test_without_consent_the_profile_says_what_it_needs(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = ok(client.get("/profile", headers=people["baba"]))
    assert body["income"]["monthly"] is None and body["window"] is None
    assert body["emergency_fund"]["months"] is None
    needs = {n["key"]: n for n in body["needs"]}
    assert set(needs) == {"account_data", "income", "net_worth", "liabilities", "goals"}
    assert needs["account_data"]["needs_consent"] == "insights"
    assert needs["net_worth"]["needs_consent"] == "net_worth"
    assert needs["liabilities"]["needs_consent"] == "credit_report"


def test_the_what_if_consent_is_used_when_insights_is_gone(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    rahul = people["rahul"]
    ok(client.post(f"/aa/consents/{consent_id(client, rahul, 'insights')}/revoke", headers=rahul))
    body = ok(client.get("/profile", headers=rahul))
    assert body["data_source"]["purpose"] == "cashflow_what_if"
    assert body["income"]["monthly"] == "92000.00"


def test_the_users_own_figures_win(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    rahul = people["rahul"]
    body = ok(
        client.patch(
            "/profile", headers=rahul, json={"income": 95000, "rent": 23400, "emergency_fund_target_months": 4}
        )
    )
    assert (body["income"]["monthly"], body["income"]["source"]) == ("95000.00", "user_input")
    rent = next(c for c in body["fixed_costs"]["by_category"] if c["category"] == "rent")
    assert (rent["amount"], rent["source"], rent["items"][0]["id"]) == ("23400.00", "user_input", "override:rent")
    assert body["fixed_costs"]["monthly_total"] == "49098.00"
    assert (body["emergency_fund"]["target_months"], body["emergency_fund"]["target_source"]) == ("4.00", "user_input")
    # 95,000 - 49,098 - 44,066
    assert body["free_cash"] == "1836.00"
    facts = assert_facts(body)
    assert (facts["override_income"]["source"], facts["override_rent"]["source"]) == ("user_input", "user_input")
    assert facts["income"]["source"] == "user_input"
    cleared = ok(client.patch("/profile", headers=rahul, json={"income": None}))
    assert (cleared["income"]["monthly"], cleared["income"]["source"]) == ("92000.00", "computed")
    assert ok(client.patch("/profile", headers=rahul, json={"emergency_fund_target_months": 0}), 422)
    assert ok(client.patch("/profile", headers=rahul, json={"emergency_fund_target_months": 30}), 422)
    assert ok(client.patch("/profile", headers=rahul, json={}), 422)
    session.expire_all()
    assert {o.key for o in session.execute(select(ProfileOverride)).scalars()} == {
        "rent",
        "emergency_fund_target_months",
    }
    assert session.execute(select(AuditLog).where(AuditLog.action == "profile.updated")).first() is not None
    assert [s.reason for s in snapshots(session)] == ["edit", "edit"]


def test_history_shows_the_changes_month_by_month(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    travel("2026-11-02T10:00")
    ok(client.post("/dev/signals/run"))
    ok(client.post("/dev/signals/run"))  # once a month
    travel("2026-12-02T19:30")
    ok(client.patch("/profile", headers=rahul, json={"rent": 23400}))
    body = ok(client.get("/profile/history", headers=rahul))
    assert body["months"] == ["2026-11", "2026-12"] and body["keep_months"] == 24
    assert [s["reason"] for s in body["snapshots"]] == ["monthly", "edit"]
    november = body["snapshots"][0]
    # November's window is August to October: card bills (24,000 + 24,000 + 26,000) / 3 = 24,667.
    assert november["figures"]["window"] == ["2026-08-01", "2026-10-31"]
    assert november["figures"]["variable_by_category"]["credit_card"] == "24667.00"
    lines = {c["figure"]: c for c in body["changes"]}
    assert lines["fixed_costs"]["text"] == "Fixed costs up ₹2,400 since November 2026 (rent)"
    assert lines["fixed_costs"]["texts"]["hi"] == "नवंबर 2026 से तय खर्च ₹2,400 बढ़ा (किराया)"
    assert (lines["variable_spending"]["direction"], lines["variable_spending"]["category"]) == ("up", "credit_card")
    assert body["since"] == body["changes"]
    assert_facts(body)


# --- the budget plan ------------------------------------------------------------------------------------------


def test_rahuls_seeded_budget_and_its_warning(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = ok(client.get("/budget", headers=people["rahul"]))
    assert body["source"] == "seed"
    plan = {c["category"]: (c["amount"], c["average"]) for c in body["categories"]}
    # Each 3-month average rounded by config/rules/budget.yaml (100 to 2,000; 500 to 20,000; then 1,000).
    assert plan == {
        "credit_card": ("29000.00", "29333.00"),
        "food": ("4000.00", "3883.00"),
        "groceries": ("5500.00", "5400.00"),
        "health": ("1400.00", "1350.00"),
        "shopping": ("1600.00", "1567.00"),
        "transport": ("2500.00", "2533.00"),
    }
    assert body["total"] == "44000.00"
    # 92,000 - 46,698 - 44,000 - 23,000 (goal contributions) = -21,698.
    assert body["check"] == {
        "income": "92000.00",
        "fixed": "46698.00",
        "plan": "44000.00",
        "goal_contributions": "23000.00",
        "left_over": "-21698.00",
        "fits": False,
    }
    facts = assert_facts(body)
    assert facts["budget_warning"]["value"] == "21698.00"
    assert facts["budget_credit_card"]["source"] == "user_input" and "seed" in facts["budget_credit_card"]["source_ref"]
    assert body["warnings"][0]["code"] == "plan_over_income"


def test_put_budget_replaces_the_plan(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    rahul = people["rahul"]
    body = ok(
        client.put(
            "/budget",
            headers=rahul,
            json={"categories": [{"category": "food", "amount": 3000}, {"category": "credit_card", "amount": 15000}]},
        )
    )
    assert (body["source"], body["total"]) == ("user", "18000.00")
    assert body["check"]["left_over"] == "4302.00" and body["check"]["fits"] is True and body["warnings"] == []
    assert {u["category"] for u in body["unplanned"]} == {"groceries", "transport", "shopping", "health"}
    assert assert_facts(body)["budget_food"]["source"] == "user_input"
    assert ok(
        client.put(
            "/budget",
            headers=rahul,
            json={"categories": [{"category": "food", "amount": 1}, {"category": "food", "amount": 2}]},
        ),
        422,
    )
    assert ok(client.put("/budget", headers=rahul, json={"categories": [{"category": "Food!", "amount": 1}]}), 422)
    assert ok(client.put("/budget", headers=rahul, json={"categories": [{"category": "food", "amount": -1}]}), 422)
    session.expire_all()
    assert {b.category for b in session.execute(select(BudgetPlan)).scalars() if b.source == "user"} == {
        "food",
        "credit_card",
    }
    baba = ok(client.get("/budget", headers=people["baba"]))
    assert (baba["categories"], baba["check"], baba["source"]) == ([], None, "default")
    assert {n["key"] for n in baba["needs"]} == {"account_data", "income"}


# --- the planner ----------------------------------------------------------------------------------------------


def test_simulate_rent_up_from_april(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    scenario = {"type": "fixed_cost_change", "category": "rent", "delta": 5000, "from_month": "2027-04"}
    body = ok(client.post("/plan/simulate", headers=rahul, json={"scenarios": [scenario]}))
    assert (body["label"], body["horizon_months"], body["as_of"]) == ("modelling", 24, "2026-12-02")
    assert set(body["disclosure"]) == {"en", "hi", "mr"}
    assert body["scenarios"] == [
        {"type": "fixed_cost_change", "category": "rent", "delta": "5000.00", "from_month": "2027-04"}
    ]
    # The plan: income 92,000 - fixed 46,698 - budget 44,000 = 1,302 a month.
    assert body["inputs"] == {
        "income": "92000.00",
        "fixed": "46698.00",
        "variable_plan": "44000.00",
        "liquid": "71000.00",
        "goal_contributions": "23000.00",
    }
    assert body["summary"]["free_cash_first_month"] == {"baseline": "1302.00", "scenario": "1302.00", "delta": "0.00"}
    assert body["summary"]["change_month"] == "2027-04"
    assert body["summary"]["free_cash_change_month"] == {
        "baseline": "1302.00",
        "scenario": "-3698.00",
        "delta": "-5000.00",
    }
    months = body["scenario"]["months"]
    # Month 1 is January 2027 (today is 2 December 2026).
    assert (months[2]["month"], months[2]["fixed"], months[3]["month"], months[3]["fixed"]) == (
        "2027-03",
        "46698.00",
        "2027-04",
        "51698.00",
    )
    goals = {g["name"]: g for g in body["goals"]}
    # The car (the last goal) loses 5,000 of its 15,000 from April: 6,80,000 left; 3 x 15,000 = 45,000 by March,
    # then 10,000 a month for 6,35,000 = 63.5 -> 64 months: 67 against ceil(6,80,000 / 15,000) = 46.
    car = goals["Car"]
    assert (car["baseline"]["months"], car["baseline"]["expected_completion"]) == (46, "2030-10-02")
    assert (car["scenario"]["months"], car["scenario"]["expected_completion"], car["delta_months"]) == (
        67,
        "2032-07-02",
        21,
    )
    assert goals["Emergency fund"]["delta_months"] == 0
    thirty = body["thirty_day"]
    assert thirty is not None and len(thirty["baseline"]["days"]) == 30
    what_if = ok(client.get("/cashflow/what-if", headers=rahul))
    assert thirty["baseline"]["shortfall"]["amount"] == what_if["shortfall"]["amount"]
    facts = assert_facts(body)
    assert facts["scenario_0_delta"]["source"] == "user_input"
    assert facts["scenario_0_delta"]["source_ref"] == "request#scenarios[0].delta"
    assert facts["thirty_day_opening_balance"]["source"] == "aa:mock"
    assert body["needs"] == []


def test_simulate_dining_cut_and_bad_scenarios(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    body = ok(
        client.post(
            "/plan/simulate",
            headers=rahul,
            json={"scenarios": [{"type": "category_change", "category": "food", "pct": -30}]},
        )
    )
    # Food 4,000 - 30% = 2,800: 1,200 more a month for the first goal (the emergency fund, high priority).
    assert body["summary"]["free_cash_first_month"] == {
        "baseline": "1302.00",
        "scenario": "2502.00",
        "delta": "1200.00",
    }
    goals = {g["name"]: g for g in body["goals"]}
    assert goals["Emergency fund"]["delta_months"] < 0
    assert body["thirty_day"]["scenario"]["days"][-1]["balance"] > body["thirty_day"]["baseline"]["days"][-1]["balance"]
    for bad, message in (
        ({"type": "category_change", "category": "dining", "pct": -30}, "No spending on dining"),
        ({"type": "category_change", "category": "food", "pct": -300}, "between"),
        ({"type": "income_change", "pct": 5, "delta": 100}, "exactly one"),
        ({"type": "one_off", "amount": 1000, "month": "2020-01"}, "past"),
        ({"type": "contribution_change", "goal_id": "00000000-0000-0000-0000-000000000000", "amount": 1}, "goal"),
    ):
        response = client.post("/plan/simulate", headers=rahul, json={"scenarios": [bad]})
        assert response.status_code == 422 and message in response.json()["detail"], response.text
    refused = client.post("/plan/simulate", headers=people["baba"], json={"scenarios": []})
    assert refused.status_code == 403 and refused.json()["needs_consent"] == "insights"
    assert client.post("/plan/simulate", json={"scenarios": []}).status_code == 401


def test_saved_scenarios(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    rahul = people["rahul"]
    combined = [
        {"type": "category_change", "category": "food", "pct": -30},
        {"type": "fixed_cost_change", "category": "rent", "delta": 5000, "from_month": "2027-04"},
    ]
    saved = ok(
        client.post("/plan/scenarios", headers=rahul, json={"name": "Dining down, rent up", "scenarios": combined}), 201
    )
    assert saved["name"] == "Dining down, rent up" and len(saved["scenarios"]) == 2
    listed = ok(client.get("/plan/scenarios", headers=rahul))["scenarios"]
    assert [s["id"] for s in listed] == [saved["id"]]
    # A saved scenario runs as it is.
    rerun = ok(client.post("/plan/simulate", headers=rahul, json={"scenarios": listed[0]["scenarios"]}))
    assert rerun["scenarios"] == saved["scenarios"]
    assert ok(client.get("/plan/scenarios", headers=people["baba"]))["scenarios"] == []
    bad = client.post(
        "/plan/scenarios",
        headers=rahul,
        json={"name": "x", "scenarios": [{"type": "category_change", "category": "gym", "pct": -5}]},
    )
    assert bad.status_code == 422
    assert client.delete(f"/plan/scenarios/{saved['id']}", headers=people["baba"]).status_code == 404
    assert client.delete(f"/plan/scenarios/{saved['id']}", headers=rahul).status_code == 204
    assert ok(client.get("/plan/scenarios", headers=rahul))["scenarios"] == []
    session.expire_all()
    assert session.execute(select(PlanScenario)).first() is None
    actions = set(session.execute(select(AuditLog.action).where(AuditLog.action.like("plan.%"))).scalars())
    assert actions == {"plan.scenario_saved", "plan.scenario_deleted"}


def test_on_track_planner(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    goals = {g["name"]: g for g in ok(client.get("/goals", headers=rahul))}
    emergency = ok(client.post(f"/plan/goals/{goals['Emergency fund']['id']}/on-track", headers=rahul, json={}))
    assert (emergency["already_on_track"], emergency["cuts"], emergency["required_monthly"]) == (True, [], "7500.00")
    car = ok(client.post(f"/plan/goals/{goals['Car']['id']}/on-track", headers=rahul, json={}))
    # The car needs 28,400 a month against 15,000: 13,400 more. At their caps: card bills 20% of 29,000 = 5,800,
    # food 50% of 4,000 = 2,000, shopping 50% of 1,600 = 800 (8,600): not enough, and said so.
    assert (car["needed_extra"], car["possible"], car["label"]) == ("13400.00", False, "modelling")
    assert [(c["category"], c["pct"], c["saving"]) for c in car["cuts"]] == [
        ("credit_card", "20", "5800.00"),
        ("food", "50", "2000.00"),
        ("shopping", "50", "800.00"),
    ]
    assert car["total_saving"] == "8600.00" and "health" not in car["candidates"]
    assert car["goal_result"]["delta_months"] < 0
    assert_facts(car)
    # A goal the cuts can fix: 1,00,000 by December 2027 at 5,000 a month needs 8,400 (3,400 more).
    created = ok(
        client.post(
            "/goals",
            headers=rahul,
            json={
                "name": "Bike",
                "type": "vehicle",
                "target_amount": 100000,
                "target_date": "2027-12-31",
                "monthly_contribution": 5000,
            },
        ),
        201,
    )
    bike = ok(client.post(f"/plan/goals/{created['id']}/on-track", headers=rahul, json={}))
    assert (bike["required_monthly"], bike["needed_extra"], bike["possible"]) == ("8400.00", "3400.00", True)
    assert Decimal(bike["total_saving"]) >= Decimal("3400.00")
    assert all(Decimal(c["pct"]) <= Decimal(c["cap_pct"]) for c in bike["cuts"])
    assert bike["goal_result"]["scenario"]["on_track"] is True
    rerun = ok(
        client.post(
            "/plan/simulate", headers=rahul, json={"scenarios": bike["scenarios"], "allocate_to": created["id"]}
        )
    )
    assert next(g for g in rerun["goals"] if g["goal_id"] == created["id"])["scenario"]["on_track"] is True
    limited = ok(client.post(f"/plan/goals/{created['id']}/on-track", headers=rahul, json={"categories": ["food"]}))
    assert limited["possible"] is False and [c["category"] for c in limited["cuts"]] == ["food"]
    missing = client.post("/plan/goals/00000000-0000-0000-0000-000000000000/on-track", headers=rahul, json={})
    assert missing.status_code == 404


# --- the assistant --------------------------------------------------------------------------------------------


def chat(client: TestClient, who: dict[str, str], text: str) -> dict[str, Any]:
    reply: dict[str, Any] = ok(client.post("/assistant/messages", headers=who, json={"text": text}), 201)["reply"]
    return reply


def test_the_assistant_models_a_rent_rise(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = chat(client, people["rahul"], "What if my rent goes up by 5000 from April?")
    assert reply["intent"] == "scenario" and reply["card"]["type"] == "scenario"
    data = reply["card"]["data"]
    assert data["label"] == "modelling" and data["scenarios"][0]["from_month"] == "2027-04"
    car = next(g for g in data["goals"] if g["name"] == "Car")
    assert (car["baseline_completion"], car["scenario_completion"], car["delta_months"]) == (
        "2030-10-02",
        "2032-07-02",
        21,
    )
    assert reply["text"].startswith("Modelled: Rent up by ₹5,000 from April 2027.")
    assert "Money left in April 2027 after spending goes from ₹1,302 to -₹3,698." in reply["text"]
    assert "Car would be reached 21 months later, around 2 Jul 2032." in reply["text"]
    assert "not advice" in reply["text"]
    [action] = reply["actions"]
    assert action["route"] == "plan" and action["params"]["scenarios"] == data["scenarios"]
    facts = {f["key"]: f for f in reply["facts"]}
    assert facts["said_amount"]["source"] == "user_message" and facts["said_amount"]["value"] == "5000.00"
    assert facts["goal_" + car["goal_id"] + "_delta_months"]["value"] == 21


@pytest.mark.parametrize(
    ("text", "language", "start"),
    [
        ("What if I cut dining out by 30%?", "en", "Modelled: Food and dining spending cut by 30%."),
        ("What if I get a 10% raise?", "en", "Modelled: income up by 10%."),
        ("अगर मुझे 10% इंक्रीमेंट मिले तो?", "hi", "अनुमान: आमदनी में 10% की बढ़ोतरी।"),
        ("जर मला १०% पगारवाढ मिळाली तर?", "mr", "अंदाज: उत्पन्नात 10% वाढ."),
    ],
)
def test_the_assistant_in_three_languages(
    client: TestClient, people: dict[str, dict[str, str]], text: str, language: str, start: str
) -> None:
    reply = chat(client, people["rahul"], text)
    assert reply["intent"] == "scenario" and reply["text"].startswith(start), reply["text"]
    assert reply["card"]["type"] == "scenario"


def test_the_salary_late_what_if_still_works(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = chat(client, people["rahul"], "What if my salary is late by 10 days?")
    assert (reply["intent"], reply["card"]["type"]) == ("what_if", "what_if")


def test_the_assistant_without_consent_or_a_known_category(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    refused = chat(client, people["baba"], "What if I cut dining out by 30%?")
    assert refused["intent"] == "scenario" and [a["route"] for a in refused["actions"]] == ["consents"]
    assert refused["card"] is None
    unknown = chat(client, people["rahul"], "What if I spend 20% less on entertainment?")
    assert unknown["text"].startswith("I couldn't model that") and unknown["actions"][0]["route"] == "plan"
    vague = chat(client, people["rahul"], "What if I cut dining out?")
    assert vague["text"].startswith("Tell me what changes")


# --- snapshots, consent, export and deletion ------------------------------------------------------------------


def test_the_monthly_job_snapshots_once_and_revoking_deletes_them(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    ok(client.post("/dev/signals/run"))
    ok(client.post("/dev/signals/run"))
    [snap] = snapshots(session)
    assert (snap.reason, snap.month.isoformat()) == ("monthly", "2026-12-01")
    assert any(ref.startswith("aa:") for ref in snap.consent_refs)
    insights = consent_id(client, rahul, "insights")
    assert f"aa:{insights}" in snap.consent_refs
    ok(client.post(f"/aa/consents/{insights}/revoke", headers=rahul))
    assert snapshots(session) == []
    ok(client.post("/dev/signals/run"))
    # December's snapshot again, now from the what-if consent's data.
    [again] = snapshots(session)
    assert f"aa:{consent_id(client, rahul, 'what_if')}" in again.consent_refs
    assert f"aa:{insights}" not in again.consent_refs


def test_an_upload_takes_a_snapshot_and_deleting_it_removes_it(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    travel("2026-12-26T10:00")
    baba = people["baba"]
    items = json.loads(SMS_FIXTURE.read_text(encoding="utf-8"))["messages"]
    batch = [{key: item[key] for key in ("sender", "body", "received_at")} for item in items]
    upload = ok(client.post("/imports/sms", headers=baba, json={"messages": batch, "agree": True}), 201)
    [snap] = snapshots(session)
    assert snap.reason == "import" and any(ref.startswith("user:") for ref in snap.consent_refs)
    profile = ok(client.get("/profile", headers=baba))
    assert profile["data_source"] == {
        "purpose": "spending_insights",
        "template": "insights",
        "aa_consents": 0,
        "statement_uploads": 1,
    }
    assert profile["income"]["monthly"] is not None
    ok(client.delete(f"/imports/{upload['id']}", headers=baba))
    assert snapshots(session) == []


def test_export_and_deletion_include_the_profile_and_plans(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    ok(client.patch("/profile", headers=rahul, json={"rent": 23400}))
    ok(client.put("/budget", headers=rahul, json={"categories": [{"category": "food", "amount": 3000}]}))
    ok(
        client.post(
            "/plan/scenarios",
            headers=rahul,
            json={"name": "Raise", "scenarios": [{"type": "income_change", "pct": 10}]},
        ),
        201,
    )
    exported = ok(client.get("/me/export", headers=rahul))
    assert exported["profile_overrides"] == [
        {"key": "rent", "value": "23400.00", "set_at": exported["profile_overrides"][0]["set_at"]}
    ]
    assert [s["reason"] for s in exported["profile_snapshots"]] == ["edit"]
    assert exported["budget_plan"][0]["category"] == "food"
    assert exported["plan_scenarios"][0]["name"] == "Raise"
    assert client.post("/me/delete/code", headers=rahul).status_code == 202
    deleted = ok(client.request("DELETE", "/me", headers=rahul, json={"code": "123456"}))
    assert (
        deleted["profile_overrides_deleted"],
        deleted["profile_snapshots_deleted"],
        deleted["budget_plans_deleted"],
        deleted["plan_scenarios_deleted"],
    ) == (1, 1, 1, 1)
    session.expire_all()
    for model in (ProfileOverride, ProfileSnapshot, BudgetPlan, PlanScenario):
        assert session.execute(select(model)).first() is None, model.__name__


def test_priyas_30_days_start_today_and_her_goal_rows_show_monthly_money(client: TestClient) -> None:
    """Priya on 5 Nov 2026: her HDFC balance is from 26 Oct, so the 30 days are carried forward to start today."""
    travel("2026-11-05T09:00")
    priya = {"X-Saathi-User": ok(client.post("/dev/seed/priya", params={"stage": "start"}))["user_id"]}
    cut = {"type": "category_change", "category": "shopping", "pct": -20}
    body = ok(client.post("/plan/simulate", headers=priya, json={"scenarios": [cut]}))
    thirty = body["thirty_day"]
    assert (body["as_of"], thirty["from"], thirty["to"], thirty["account"]["as_of"]) == (
        "2026-11-05",
        "2026-11-05",
        "2026-12-04",
        "2026-10-26",
    )
    days = thirty["baseline"]["days"]
    assert (days[0]["date"], days[-1]["date"], len(days)) == ("2026-11-05", "2026-12-04", 30)
    for side in ("baseline", "scenario"):
        shortfall = thirty[side]["shortfall"]
        assert (shortfall["short"], shortfall["amount"], shortfall["first_date"]) == (False, "0", None)
        assert shortfall["lowest_date"] >= "2026-11-05"
    # The trip is funded in March 2027, so its last month's money is 0; the row shows December's: 10,000 both ways.
    # The 1,000 freed goes to the home down payment (high priority, first): 20,000 -> 21,000.
    goals = {g["name"]: g for g in body["goals"]}
    trip, home = goals["Goa trip"], goals["Home down payment"]
    assert (trip["baseline"]["monthly_at_end"], trip["required_monthly"], trip["contribution"]) == (
        "0.00",
        "9800.00",
        "10000.00",
    )
    assert (trip["monthly_month"], trip["baseline"]["monthly"], trip["scenario"]["monthly"]) == (
        "2026-12",
        "10000.00",
        "10000.00",
    )
    assert (home["monthly_month"], home["baseline"]["monthly"], home["scenario"]["monthly"]) == (
        "2026-12",
        "20000.00",
        "21000.00",
    )
    facts = assert_facts(body)
    assert facts[f"goal_{trip['goal_id']}_baseline_monthly"]["value"] == "10000.00"
    assert facts[f"goal_{home['goal_id']}_scenario_monthly"]["value"] == "21000.00"
