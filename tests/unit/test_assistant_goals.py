"""Goals in Saathi chat (M10): a goal draft card with the monthly amount from core/decision/goals.py, and a summary of
the saved goals. Runs on the seeded Rahul scenario at 2 Dec 2026, 19:30 IST."""

from __future__ import annotations

import json
from typing import Any

import pytest
from sqlalchemy.orm import Session

from core.assistant import service
from core.assistant.guard import numbers_in
from core.assistant.replies import load_replies
from core.clock import get_clock, parse_travel_target
from db.models import Conversation, ConversationMessage, User
from saathi_api.seed.rahul import seed_rahul


@pytest.fixture
def people(session: Session) -> dict[str, User]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    summary = seed_rahul(session)
    session.commit()
    found = {key: session.get(User, user_id) for key, user_id in summary.users.items()}
    return {key: user for key, user in found.items() if user is not None}


def say(
    session: Session, user: User, text: str, conversation: Conversation | None = None
) -> tuple[Conversation, ConversationMessage]:
    conv, _, reply = service.handle_message(session, user, text, conversation.id if conversation else None)
    return conv, reply


def facts_of(reply: ConversationMessage) -> dict[str, dict[str, Any]]:
    return {fact["key"]: fact for fact in reply.payload["facts"]}


def assert_every_number_is_a_fact(reply: ConversationMessage) -> None:
    facts = reply.payload["facts"]
    allowed = numbers_in(json.dumps([fact["value"] for fact in facts], default=str))
    assert numbers_in(reply.text) <= allowed, reply.text
    for fact in facts:
        assert fact["source"] and fact["source_ref"] and fact["observed_at"], fact


def test_a_complete_goal_gets_a_draft_with_the_monthly_amount(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "I want to save 10 lakh for a car by December 2028")
    assert reply.intent == "goal"
    # 24 whole months from 2 Dec 2026 to 31 Dec 2028; ₹10,00,000 / 24 = ₹41,666.67, rounded up to the next ₹100.
    assert reply.text == (
        "Goal noted: ₹10,00,000 for the car by December 2028. To get there, set aside about ₹41,700 a month until "
        "December 2028. Tap Create this goal to save it and track your progress."
    )
    assert reply.payload["card"] == {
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
    [action] = reply.payload["actions"]
    assert action == {
        "kind": "open",
        "label": "Create this goal",
        "route": "goals",
        "params": {"name": "Car", "type": "vehicle", "target_amount": "1000000.00", "target_date": "2028-12-31"},
        "reply": None,
    }
    facts = facts_of(reply)
    assert facts["goal_amount"]["source"] == "user_message"
    assert (facts["months_left"]["value"], facts["months_left"]["source_ref"]) == (
        24,
        "core.decision.goals:months_left",
    )
    assert facts["required_monthly"]["value"] == "41700.00"
    assert facts["required_monthly"]["source"] == "saathi_calculation"
    assert facts["required_monthly"]["source_ref"] == "core.decision.goals:required_monthly"
    assert facts["target_date"]["value"] == "2028-12-31"
    assert facts["current_savings"]["value"] == "0.00"
    assert_every_number_is_a_fact(reply)


def test_the_type_comes_from_the_words_when_no_item_is_named(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "I want to save for an emergency fund")
    assert reply.text == "Nice goal. How much do you want to save for the emergency fund?"
    conv, reply = say(session, rahul, "1.5 lakh", conv)
    conv, reply = say(session, rahul, "December 2027", conv)
    data = reply.payload["card"]["data"]
    assert (data["name"], data["type"], data["required_monthly"]) == ("Emergency fund", "emergency_fund", "12500.00")
    assert_every_number_is_a_fact(reply)


def test_a_draft_in_hindi_names_the_goal_in_hindi(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "मुझे शादी के लिए दिसंबर 2027 तक 5 लाख की बचत करनी है")
    assert reply.intent == "goal"
    data = reply.payload["card"]["data"]
    assert (data["name"], data["type"], data["target_date"]) == ("शादी", "wedding", "2027-12-31")
    assert data["required_monthly"] == "41700.00", "₹5,00,000 over 12 months, rounded up to the next ₹100"
    assert reply.payload["actions"][0]["label"] == "यह लक्ष्य बनाएँ"
    assert reply.text.startswith("लक्ष्य नोट कर लिया: दिसंबर 2027 तक शादी के लिए ₹5,00,000।")
    assert_every_number_is_a_fact(reply)


def test_under_a_month_away_needs_the_whole_amount_now(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "I want to save 20000 for a trip by December 2026")
    assert reply.payload["card"]["data"]["required_monthly"] == "20000.00"
    assert facts_of(reply)["months_left"]["value"] == 0
    assert "you'd need the whole ₹20,000 now" in reply.text
    assert_every_number_is_a_fact(reply)


def test_a_goal_above_the_cap_asks_for_a_smaller_amount(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "I want to save 2000 crore for a house by 2030")
    assert reply.text == "A goal can be up to ₹1,00,00,00,000. Tell me a smaller amount for the house."
    assert reply.payload["card"] is None and reply.payload["actions"] == []
    assert facts_of(reply)["goal_cap"]["source"] == "config/rules/goals.yaml"
    assert "amount" not in conv.slots
    conv, reply = say(session, rahul, "50 lakh", conv)
    assert reply.payload["card"]["data"]["name"] == "Home"
    assert reply.payload["card"]["data"]["target_amount"] == "5000000.00"


def test_show_my_goals_summarises_the_active_ones(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "How are my goals doing?")
    assert reply.intent == "goal"
    # Emergency fund: ₹90,000 left, ₹7,500 a month; car: ₹6,80,000 left, ₹28,400 a month.
    assert reply.text == (
        "Your goals at a glance: 2 active, ₹7,70,000 still to save, and about ₹35,900 a month needed to reach the "
        "ones with a date on time."
    )
    facts = facts_of(reply)
    assert (facts["active_goals"]["value"], facts["total_remaining"]["value"]) == (2, "770000.00")
    assert facts["total_monthly_need"]["value"] == "35900.00"
    assert all(fact["source"] == "saathi_calculation" for fact in reply.payload["facts"])
    [action] = reply.payload["actions"]
    assert (action["route"], action["label"], action["params"]) == ("goals", "See my goals", None)
    assert reply.payload["card"] is None
    assert_every_number_is_a_fact(reply)

    _, reply = say(session, rahul, "What is a mutual fund?", conv)
    assert reply.intent == "general", "a summary leaves nothing pending"


def test_after_a_summary_a_new_goal_can_follow(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, _ = say(session, rahul, "show my goals")
    conv, reply = say(session, rahul, "Also save 2 lakh for a bike by 2028", conv)
    assert reply.payload["card"]["data"]["name"] == "Bike"
    assert reply.payload["card"]["data"]["target_amount"] == "200000.00"


def test_no_active_goals_gets_an_invitation_in_the_users_language(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["baba"], "माझी ध्येये दाखवा")
    assert reply.text == load_replies().templates["goals_none"]["mr"]
    assert reply.payload["facts"] == []
    assert reply.payload["actions"][0]["label"] == "माझी ध्येये पहा"
