"""Savings goals through the HTTP API (M10): CRUD, validation, privacy, evidence on every number, and the chat draft
that opens the create screen. The fixture clock is frozen at 2 Dec 2026, 19:30 IST (the Rahul anchor)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.decision.goals import GoalRules
from db.models import Goal

GOAL_KEYS = {
    "id",
    "name",
    "type",
    "target_amount",
    "target_date",
    "current_savings",
    "monthly_contribution",
    "priority",
    "status",
    "created_at",
    "updated_at",
    "remaining",
    "progress_pct",
    "months_left",
    "required_monthly",
    "expected_completion",
    "on_track",
    "facts",
}
FACT_KEYS = {"key", "label", "value", "source", "source_ref", "observed_at"}
NEW_GOAL: dict[str, Any] = {
    "name": "  Riya's college  ",
    "type": "education",
    "target_amount": 500000,
    "target_date": "2030-06-30",
    "current_savings": "50000",
    "monthly_contribution": 9000,
    "priority": "high",
}


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def facts_of(goal: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {fact["key"]: fact for fact in goal["facts"]}


def create(client: TestClient, who: dict[str, str], **changes: Any) -> dict[str, Any]:
    response = client.post("/goals", headers=who, json={**NEW_GOAL, **changes})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_the_seed_gives_rahul_two_goals_with_computed_numbers(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    goals = client.get("/goals", headers=people["rahul"]).json()
    assert [(g["name"], g["type"], g["status"]) for g in goals] == [
        ("Emergency fund", "emergency_fund", "active"),
        ("Car", "vehicle", "active"),
    ]
    emergency, car = goals
    assert set(emergency) == GOAL_KEYS
    assert {k: emergency[k] for k in ("target_amount", "current_savings", "monthly_contribution", "target_date")} == {
        "target_amount": "150000.00",
        "current_savings": "60000.00",
        "monthly_contribution": "8000.00",
        "target_date": "2027-12-31",
    }
    computed = ("remaining", "progress_pct", "months_left", "required_monthly", "expected_completion", "on_track")
    assert [emergency[k] for k in computed] == ["90000.00", 40, 12, "7500.00", "2027-12-02", True]
    assert [car[k] for k in computed] == ["680000.00", 15, 24, "28400.00", "2030-10-02", False]
    assert client.get("/goals", headers=people["baba"]).json() == []


def test_every_number_comes_with_a_fact(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    [emergency, _] = client.get("/goals", headers=people["rahul"]).json()
    facts = facts_of(emergency)
    assert all(set(fact) == FACT_KEYS for fact in emergency["facts"])
    for key in ("target_amount", "target_date", "current_savings", "monthly_contribution"):
        assert facts[key]["value"] == emergency[key]
        assert facts[key]["source"] == "user_input"
        assert facts[key]["source_ref"] == f"goals/{emergency['id']}#{key}"
    for key in ("remaining", "progress_pct", "months_left", "required_monthly", "expected_completion", "on_track"):
        assert facts[key]["value"] == emergency[key]
        assert facts[key]["source"] == "saathi_calculation"
        assert facts[key]["source_ref"] == f"core.decision.goals:{key}"
        assert facts[key]["observed_at"].startswith("2026-12-02T14:00")
    assert "₹100" in facts["required_monthly"]["label"]


def test_create_get_update_and_delete(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    goal = create(client, rahul)
    assert set(goal) == GOAL_KEYS
    assert (goal["name"], goal["status"], goal["target_amount"], goal["current_savings"]) == (
        "Riya's college",
        "active",
        "500000.00",
        "50000.00",
    )
    # 42 whole months to 30 Jun 2030: ₹4,50,000 / 42 = ₹10,714.29, rounded up to ₹10,800.
    assert (goal["months_left"], goal["required_monthly"], goal["on_track"]) == (42, "10800.00", False)
    assert client.get(f"/goals/{goal['id']}", headers=rahul).json() == goal

    paused = client.patch(f"/goals/{goal['id']}", headers=rahul, json={"status": "paused"}).json()
    assert (paused["status"], paused["expected_completion"]) == ("paused", None)
    assert [g["name"] for g in client.get("/goals", headers=rahul).json()][-1] == "Riya's college", "paused go last"

    edited = client.patch(
        f"/goals/{goal['id']}",
        headers=rahul,
        json={"status": "active", "target_date": None, "monthly_contribution": 15000, "current_savings": 80000},
    ).json()
    assert (edited["months_left"], edited["required_monthly"], edited["on_track"]) == (None, None, None)
    assert edited["expected_completion"] == "2029-04-02", "₹4,20,000 / ₹15,000 = 28 months"
    assert "required_monthly" not in facts_of(edited)

    renamed = client.patch(
        f"/goals/{goal['id']}", headers=rahul, json={"name": "College", "type": "custom", "priority": "low"}
    ).json()
    assert (renamed["name"], renamed["type"], renamed["priority"]) == ("College", "custom", "low")
    done = client.patch(f"/goals/{goal['id']}", headers=rahul, json={"status": "completed"}).json()
    assert done["status"] == "completed"

    deleted = client.delete(f"/goals/{goal['id']}", headers=rahul)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(f"/goals/{goal['id']}", headers=rahul).status_code == 404
    assert client.delete(f"/goals/{goal['id']}", headers=rahul).status_code == 404


def test_a_goal_saved_in_full_starts_completed(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    goal = create(client, people["rahul"], current_savings=500000, monthly_contribution=None, target_date=None)
    assert (goal["status"], goal["remaining"], goal["progress_pct"]) == ("completed", "0.00", 100)
    assert (goal["required_monthly"], goal["expected_completion"]) == ("0.00", "2026-12-02")


def test_defaults_for_optional_fields(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    response = client.post(
        "/goals", headers=people["rahul"], json={"name": "Laptop", "type": "custom", "target_amount": 80000}
    )
    assert response.status_code == 201, response.text
    goal = response.json()
    assert (goal["current_savings"], goal["monthly_contribution"], goal["target_date"], goal["priority"]) == (
        "0.00",
        None,
        None,
        "medium",
    )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"name": ""}, None),
        ({"name": "   "}, None),
        ({"name": "x" * 61}, None),
        ({"type": "yacht"}, None),
        ({"target_amount": 0}, None),
        ({"target_amount": -5}, None),
        ({"target_amount": 1_000_000_001}, "The target can be at most ₹1,00,00,00,000."),
        ({"current_savings": -1}, None),
        ({"monthly_contribution": -1}, None),
        ({"monthly_contribution": "12.345"}, None),
        ({"target_date": "2026-12-02"}, "Choose a target date after today."),
        ({"target_date": "2020-01-01"}, "Choose a target date after today."),
        ({"target_date": "December 2028"}, None),
        ({"priority": "urgent"}, None),
        ({"target_inr": 5}, None),
    ],
)
def test_create_validation(
    client: TestClient, people: dict[str, dict[str, str]], changes: dict[str, Any], message: str | None
) -> None:
    response = client.post("/goals", headers=people["rahul"], json={**NEW_GOAL, **changes})
    assert response.status_code == 422, response.text
    if message:
        assert response.json()["detail"] == message


def test_name_of_sixty_characters_and_a_target_at_the_cap_are_fine(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    goal = create(client, people["rahul"], name="x" * 60, target_amount=1_000_000_000)
    assert goal["target_amount"] == "1000000000.00"


def test_update_validation(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    goal_id = client.get("/goals", headers=rahul).json()[0]["id"]
    for body in (
        {"name": None},
        {"status": None},
        {"status": "deleted"},
        {"target_amount": 0},
        {"target_date": "2026-12-01"},
        {"current_savings": 1_000_000_001},
        {"user_id": str(uuid.uuid4())},
    ):
        response = client.patch(f"/goals/{goal_id}", headers=rahul, json=body)
        assert response.status_code == 422, (body, response.text)


def test_a_person_can_keep_only_so_many_goals(
    client: TestClient, people: dict[str, dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.goals import service

    monkeypatch.setattr(service, "goal_rules", lambda: GoalRules(Decimal(1_000_000_000), 3, Decimal(100)))
    create(client, people["rahul"])
    response = client.post("/goals", headers=people["rahul"], json=NEW_GOAL)
    assert response.status_code == 422
    assert response.json()["detail"] == "You can keep up to 3 goals. Delete one you no longer need first."


def test_another_persons_goal_is_not_found(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    goal_id = client.get("/goals", headers=people["rahul"]).json()[0]["id"]
    baba = people["baba"]
    assert client.get(f"/goals/{goal_id}", headers=baba).status_code == 404
    assert client.patch(f"/goals/{goal_id}", headers=baba, json={"status": "paused"}).status_code == 404
    assert client.delete(f"/goals/{goal_id}", headers=baba).status_code == 404
    assert client.get(f"/goals/{uuid.uuid4()}", headers=people["rahul"]).status_code == 404
    assert client.get(f"/goals/{goal_id}", headers=people["rahul"]).json()["status"] == "active"


def test_goals_need_sign_in(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    assert client.get("/goals").status_code == 401
    assert client.post("/goals", json=NEW_GOAL).status_code == 401


def test_today_follows_the_fixture_clock(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    get_clock().travel_to(parse_travel_target("2027-06-02T10:00"), freeze=True)
    emergency = client.get("/goals", headers=rahul).json()[0]
    # Six months on, with the same savings: 6 months left, ₹90,000 / 6 = ₹15,000 a month.
    assert (emergency["months_left"], emergency["required_monthly"], emergency["on_track"]) == (6, "15000.00", False)
    response = client.post("/goals", headers=rahul, json={**NEW_GOAL, "target_date": "2027-05-31"})
    assert response.status_code == 422, "past by the fixture clock, even though it is in the future in real time"


def test_export_and_account_deletion_include_goals(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    rahul_id = uuid.UUID(rahul["X-Saathi-User"])
    exported = client.get("/me/export", headers=rahul).json()
    assert [(g["name"], g["target_amount"], g["status"]) for g in exported["goals"]] == [
        ("Emergency fund", "150000.00", "active"),
        ("Car", "800000.00", "active"),
    ]
    assert client.get("/me/export", headers=people["baba"]).json()["goals"] == []

    assert client.post("/me/delete/code", headers=rahul).status_code == 202
    response = client.request("DELETE", "/me", headers=rahul, json={"code": "123456"})
    assert response.status_code == 200, response.text
    assert response.json()["goals_deleted"] == 2
    session.expire_all()
    assert session.execute(select(Goal).where(Goal.user_id == rahul_id)).first() is None


def test_chat_drafts_a_goal_that_the_api_creates(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    turn = client.post(
        "/assistant/messages", headers=rahul, json={"text": "I want to save 10 lakh for a car by December 2028"}
    )
    assert turn.status_code == 201, turn.text
    reply = turn.json()["reply"]
    assert reply["intent"] == "goal"
    assert reply["card"] == {
        "type": "goal_draft",
        "data": {
            "name": "Car",
            "type": "vehicle",
            "target_amount": "1000000.00",
            "target_date": "2028-12-31",
            "current_savings": "0.00",
            "required_monthly": "41700.00",
        },
    }
    [action] = reply["actions"]
    assert (action["kind"], action["route"], action["label"]) == ("open", "goals", "Create this goal")
    required = next(fact for fact in reply["facts"] if fact["key"] == "required_monthly")
    assert (required["source"], required["source_ref"]) == (
        "saathi_calculation",
        "core.decision.goals:required_monthly",
    )

    # The create screen posts the action's params; the API computes the same monthly amount.
    goal = create(client, rahul, **action["params"], current_savings=0, monthly_contribution=None)
    assert (goal["name"], goal["required_monthly"]) == ("Car", reply["card"]["data"]["required_monthly"])


def test_chat_summarises_saved_goals(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = client.post("/assistant/messages", headers=people["rahul"], json={"text": "show my goals"}).json()["reply"]
    assert reply["text"].startswith("Your goals at a glance: 2 active, ₹7,70,000 still to save")
    assert {fact["key"] for fact in reply["facts"]} == {"active_goals", "total_remaining", "total_monthly_need"}
    assert [(a["route"], a["label"]) for a in reply["actions"]] == [("goals", "See my goals")]
