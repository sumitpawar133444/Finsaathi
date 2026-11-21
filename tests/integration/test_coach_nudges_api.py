"""C8 over HTTP with the time-travel clock: Priya's off-plan nudges land on the expected days, carry a fact for every
number, and the policy (one per category a week, quiet hours) holds even after an alert goes."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.assistant.guard import find_securities, numbers_in
from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from db.models import Goal, NudgeLog

PRIYA = REPO_ROOT / "data" / "fixtures" / "priya"
NUDGES = ("budget_drift", "goal_slip")


def travel(when: str) -> None:
    get_clock().travel_to(parse_travel_target(when), freeze=True)


def run(client: TestClient) -> dict[str, Any]:
    response = client.post("/dev/signals/run")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def nudges(client: TestClient, who: dict[str, str], status: str | None = None) -> list[dict[str, Any]]:
    params = {"status": status} if status else None
    found: list[dict[str, Any]] = client.get("/alerts", headers=who, params=params).json()
    return [a for a in found if a["type"] in NUDGES]


def seed(client: TestClient, stage: str) -> dict[str, str]:
    travel("2026-11-05T09:00")
    response = client.post("/dev/seed/priya", params={"stage": stage})
    assert response.status_code == 200, response.text
    return {"X-Saathi-User": response.json()["user_id"]}


def sms(client: TestClient, who: dict[str, str], messages: list[dict[str, Any]]) -> None:
    response = client.post("/imports/sms", headers=who, json={"messages": messages, "agree": True})
    assert response.status_code == 201, response.text


def log(session: Session) -> list[tuple[str, str]]:
    """The nudges sent, oldest first; a goal_slip key names its goal."""
    session.expire_all()
    names = {str(goal.id): goal.name for goal in session.execute(select(Goal)).scalars()}
    rows = session.execute(select(NudgeLog).order_by(NudgeLog.sent_on, NudgeLog.key)).scalars()
    out = []
    for row in rows:
        kind, _, what = row.key.partition(":")
        out.append((row.sent_on.isoformat(), f"{kind}:{names.get(what, what)}"))
    return out


def test_nudges_land_on_the_expected_days_with_one_per_category_a_week(client: TestClient, session: Session) -> None:
    """With the SMS to 15 Nov held, the job runs every morning from 5 to 24 Nov."""
    priya = seed(client, "mid_month")
    for day in range(5, 25):
        travel(f"2026-11-{day:02d}T09:00")
        run(client)
    sent = log(session)
    assert sent == [
        # 8 Nov: Myntra 2,185 is 164% of the shopping pace; three cab rides are 137% of transport's.
        ("2026-11-08", "budget_drift:shopping"),
        ("2026-11-08", "budget_drift:transport"),
        # 11 Nov: no category is off plan alone (shopping 119%, ₹959 over), but together they are ₹1,241 over:
        # the Goa trip would slip a month.
        ("2026-11-11", "goal_slip:Goa trip"),
        # 13 Nov: the second BigBasket order puts groceries at 133% of pace.
        ("2026-11-13", "budget_drift:groceries"),
        # 15 Nov: shopping still off plan a week after its first nudge (149% of pace): nudged again.
        ("2026-11-15", "budget_drift:shopping"),
    ], sent
    # By 24 Nov no category is off plan any more (no data after 15 Nov): every unread nudge has gone.
    assert nudges(client, priya) == []


def test_the_mid_month_nudge(client: TestClient, session: Session) -> None:
    priya = seed(client, "start")
    travel("2026-11-16T09:00")
    batch = json.loads((PRIYA / "sms_mid_november.json").read_text(encoding="utf-8"))["messages"]
    sms(client, priya, [{key: m[key] for key in ("sender", "body", "received_at")} for m in batch])
    run(client)
    [nudge] = nudges(client, priya)
    assert (nudge["type"], nudge["severity"]) == ("budget_drift", "medium")
    assert nudge["title"] == "Shopping is at 140% of its pace"
    data = nudge["data"]
    assert (data["spent"], data["plan"], data["pace"], data["pace_pct"], data["projected"], data["projected_over"]) == (
        "3734.00",
        "5000.00",
        "2667.00",
        140,
        "7001.00",
        "2001.00",
    )
    assert data["reasons"] == ["pace", "projected", "goal_slip"]
    assert (data["goal_effect"]["name"], data["goal_effect"]["delta_months"]) == ("Goa trip", 1)
    assert (data["goal_effect"]["baseline_completion"], data["goal_effect"]["scenario_completion"]) == (
        "2027-03-16",
        "2027-04-16",
    )
    option = data["option"]
    assert (option["route"], option["pct"], option["saving"], option["goal_delta_months"]) == (
        "plan",
        "-20",
        "1000.00",
        0,
    )
    assert option["params"]["scenarios"] == [
        {
            "type": "one_off",
            "amount": "2001.00",
            "month": "2026-12",
            "label": "This month's overspend",
            "direction": "expense",
        },
        {"type": "category_change", "category": "shopping", "pct": "-20"},
    ]
    assert option["params"]["allocate_to"] == data["goal_effect"]["goal_id"]
    assert data["suggestions"][0]["route"] == "plan"
    assert nudge["body"].endswith(
        "your Goa trip goal slips 1 month. "
        "Try 'Shopping \u221220%' in What if: it brings your Goa trip goal back on plan."
    )
    # What if shows what the nudge says: the overspend alone moves the trip a month; with the cut, it is back.
    goal_id = data["goal_effect"]["goal_id"]

    def simulated(params: dict[str, Any]) -> dict[str, Any]:
        response = client.post("/plan/simulate", headers=priya, json=params)
        assert response.status_code == 200, response.text
        return next(g for g in response.json()["goals"] if g["goal_id"] == goal_id)

    alone = simulated({"scenarios": option["params"]["scenarios"][:1]})
    assert (
        alone["delta_months"],
        alone["baseline"]["expected_completion"],
        alone["scenario"]["expected_completion"],
    ) == (
        data["goal_effect"]["delta_months"],
        data["goal_effect"]["baseline_completion"],
        data["goal_effect"]["scenario_completion"],
    )
    both = simulated(option["params"])
    assert both["delta_months"] == option["goal_delta_months"] == 0
    assert (both["monthly_month"], both["baseline"]["monthly"], both["scenario"]["monthly"]) == (
        "2026-12",
        "10000.00",
        "8999.00",
    )
    fact = next(f for f in data["facts"] if f["key"] == "option_goal_delta_months")
    assert fact["value"] == both["delta_months"]
    # Text in three languages, and every number in it has a fact with its source.
    assert set(data["text"]) == {"en", "hi", "mr"}
    facts = data["facts"]
    assert all(f["source"] and f["source_ref"] and f["observed_at"] for f in facts)
    allowed = numbers_in(json.dumps([f["value"] for f in facts]))
    for language in ("en", "hi", "mr"):
        for part in ("title", "body"):
            text = data["text"][language][part]
            assert numbers_in(text) <= allowed, (language, part, numbers_in(text) - allowed)
            assert find_securities(text) == []
    spent = next(f for f in facts if f["key"] == "spent")
    assert spent["source"] == "sms" and "2 debits in shopping" in spent["source_ref"]
    plan = next(f for f in facts if f["key"] == "plan")
    assert (plan["source"], plan["source_ref"]) == ("user_input", "budget_plans/shopping")
    # The next mornings: refreshed, not raised again.
    for day in (17, 18):
        travel(f"2026-11-{day}T09:00")
        assert run(client)["alerts_created"] == 0
    assert len(nudges(client, priya)) == 1
    assert log(session) == [("2026-11-16", "budget_drift:shopping")]


def test_no_new_nudge_in_quiet_hours(client: TestClient, session: Session) -> None:
    priya = seed(client, "mid_month")
    travel("2026-11-16T02:10")
    run(client)
    assert nudges(client, priya) == [] and log(session) == []
    travel("2026-11-16T09:00")  # the same day: the scheduler would run once, a manual run is allowed
    run(client)
    assert [n["title"] for n in nudges(client, priya)] == ["Shopping is at 140% of its pace"]


def test_the_weekly_limit_holds_after_the_alert_has_gone(client: TestClient, session: Session) -> None:
    priya = seed(client, "mid_month")
    travel("2026-11-16T09:00")
    run(client)
    [first] = nudges(client, priya)
    assert first["data"]["category"] == "shopping"
    travel("2026-11-19T09:00")  # back under the thresholds: the unread nudge goes
    run(client)
    assert nudges(client, priya) == []
    # Another big purchase: off plan again, but within a week of the last nudge.
    sms(
        client,
        priya,
        [
            {
                "sender": "VM-HDFCBK",
                "body": "Sent Rs.2,500.00\nFrom HDFC Bank A/C *4417\nTo AMAZON PAY\nOn 19/11/26\nRef 632300001901\n"
                "Not You?\nCall 18002586161/SMS BLOCK UPI to 7308080808",
                "received_at": "2026-11-19T12:00:00+05:30",
            }
        ],
    )
    travel("2026-11-20T09:00")
    run(client)
    assert nudges(client, priya) == []
    assert log(session) == [("2026-11-16", "budget_drift:shopping")]
    travel("2026-11-23T09:00")  # a week on: allowed again
    run(client)
    [again] = nudges(client, priya)
    assert again["title"] == "Shopping is at 163% of its pace"
    assert log(session) == [("2026-11-16", "budget_drift:shopping"), ("2026-11-23", "budget_drift:shopping")]


def test_a_dismissed_nudge_stays_dismissed(client: TestClient) -> None:
    priya = seed(client, "mid_month")
    travel("2026-11-16T09:00")
    run(client)
    [nudge] = nudges(client, priya)
    assert client.post(f"/alerts/{nudge['id']}/dismiss", headers=priya).status_code == 200
    travel("2026-11-17T09:00")
    run(client)
    assert nudges(client, priya) == []
    assert len(nudges(client, priya, "dismissed")) == 1


def test_no_nudges_without_a_plan_or_data(client: TestClient) -> None:
    priya = seed(client, "none")
    travel("2026-11-16T09:00")
    run(client)
    assert nudges(client, priya) == []


def test_export_and_deletion_include_the_nudge_log(client: TestClient, session: Session) -> None:
    priya = seed(client, "mid_month")
    travel("2026-11-16T09:00")
    run(client)
    exported = client.get("/me/export", headers=priya).json()
    assert exported["nudges"] == [{"kind": "budget_drift", "key": "budget_drift:shopping", "sent_on": "2026-11-16"}]
    assert client.post("/me/delete/code", headers=priya).status_code == 202
    response = client.request("DELETE", "/me", headers=priya, json={"code": "123456"})
    assert response.status_code == 200, response.text
    assert response.json()["nudges_deleted"] == 1
    assert log(session) == []


@pytest.mark.parametrize("stage", ["start", "mid_month", "month_end"])
def test_the_seed_is_idempotent(client: TestClient, stage: str) -> None:
    travel("2026-11-05T09:00")
    first = client.post("/dev/seed/priya", params={"stage": stage}).json()
    second = client.post("/dev/seed/priya", params={"stage": stage}).json()
    assert (first["replaced_users"], second["replaced_users"]) == (0, 1)
    assert first["counts"] == second["counts"]
    assert first["phone"] == "+910000000301"
    assert set(first["goals"]) == {"goa", "home"}
