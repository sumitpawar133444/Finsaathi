"""Saathi chat through the HTTP API (M9, docs/V1_TO_V2_PARITY.md §7)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.security.rate_limit import Limit
from db.models import Conversation, ConversationMessage
from integrations.llm.provider import LLMError, get_llm_provider
from integrations.llm.router import LLMRouter, TaskRoute

MESSAGE_KEYS = {"id", "role", "text", "intent", "created_at", "facts", "actions", "card"}
SUMMARY_KEYS = {"id", "title", "intent", "created_at", "updated_at", "last_message"}


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def send(client: TestClient, who: dict[str, str], text: str, conversation_id: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"text": text}
    if conversation_id:
        body["conversation_id"] = conversation_id
    response = client.post("/assistant/messages", headers=who, json=body)
    assert response.status_code == 201, response.text
    turn: dict[str, Any] = response.json()
    return turn


def test_a_message_starts_a_conversation(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    turn = send(client, people["rahul"], "I want to buy a car")
    assert set(turn) == {"conversation", "user", "reply"}
    assert set(turn["conversation"]) == SUMMARY_KEYS
    assert set(turn["user"]) == set(turn["reply"]) == MESSAGE_KEYS
    conversation, user, reply = turn["conversation"], turn["user"], turn["reply"]
    assert (conversation["title"], conversation["intent"]) == ("I want to buy a car", "afford")
    assert conversation["last_message"] == reply["text"]
    assert (user["role"], user["text"], user["intent"]) == ("user", "I want to buy a car", "afford")
    assert user["facts"] == [] and user["actions"] == [] and user["card"] is None
    assert (reply["role"], reply["intent"]) == ("saathi", "afford")
    assert reply["text"] == "Sure. Roughly how much will the car cost? A rough figure is fine."

    turn = send(client, people["rahul"], "8 lakh", conversation["id"])
    assert turn["conversation"]["id"] == conversation["id"]
    afford, compare = turn["reply"]["actions"]
    assert afford == {
        "kind": "open",
        "label": "See all options",
        "route": "afford",
        "params": {"item": "car", "price": "800000.00", "category": "car"},
        "reply": None,
    }
    assert (compare["route"], compare["label"]) == ("loans", "Compare loans")
    assert turn["reply"]["card"]["type"] == "afford"
    price = next(fact for fact in turn["reply"]["facts"] if fact["key"] == "price")
    assert (price["value"], price["source"]) == ("800000.00", "user_message")
    assert price["source_ref"].startswith(f"conversation_messages/{turn['user']['id']}")


def test_a_loan_question_gets_a_comparison_card(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = send(client, people["rahul"], "I need a car loan of 6.4 lakh")["reply"]
    assert reply["intent"] == "loan"
    assert reply["card"]["type"] == "loan_compare" and len(reply["card"]["data"]["quotes"]) == 3
    assert [a["route"] for a in reply["actions"]] == ["loans"]


def test_list_get_rename_and_delete(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    get_clock().reset()  # a running clock, so "newest first" is well defined
    rahul = people["rahul"]
    first = send(client, rahul, "hello")["conversation"]
    second = send(client, rahul, "talk to a human")["conversation"]
    send(client, rahul, "I want to buy a car", first["id"])

    listed = client.get("/assistant/conversations", headers=rahul).json()
    assert [c["id"] for c in listed] == [first["id"], second["id"]], "the one just used comes first"
    assert all(set(c) == SUMMARY_KEYS for c in listed)

    detail = client.get(f"/assistant/conversations/{first['id']}", headers=rahul).json()
    assert set(detail) == SUMMARY_KEYS | {"messages"}
    assert [(m["role"], m["intent"]) for m in detail["messages"]] == [
        ("user", "greeting"),
        ("saathi", "greeting"),
        ("user", "afford"),
        ("saathi", "afford"),
    ]
    assert detail["intent"] == "afford"
    assert [a["kind"] for a in detail["messages"][1]["actions"]] == ["reply"] * 4

    renamed = client.patch(f"/assistant/conversations/{first['id']}", headers=rahul, json={"title": "  Car plans "})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Car plans"
    assert set(renamed.json()) == SUMMARY_KEYS
    assert (
        client.patch(f"/assistant/conversations/{first['id']}", headers=rahul, json={"title": " "}).status_code == 422
    )

    deleted = client.delete(f"/assistant/conversations/{first['id']}", headers=rahul)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(f"/assistant/conversations/{first['id']}", headers=rahul).status_code == 404
    assert [c["id"] for c in client.get("/assistant/conversations", headers=rahul).json()] == [second["id"]]


def test_another_users_conversation_is_not_found(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    conversation_id = send(client, people["rahul"], "hello")["conversation"]["id"]
    baba = people["baba"]
    path = f"/assistant/conversations/{conversation_id}"
    assert client.get(path, headers=baba).status_code == 404
    assert client.patch(path, headers=baba, json={"title": "mine"}).status_code == 404
    assert client.delete(path, headers=baba).status_code == 404
    response = client.post(
        "/assistant/messages", headers=baba, json={"text": "hello", "conversation_id": conversation_id}
    )
    assert response.status_code == 404
    assert client.get("/assistant/conversations", headers=baba).json() == []
    assert client.get(f"/assistant/conversations/{uuid.uuid4()}", headers=people["rahul"]).status_code == 404


def test_message_limits_and_sign_in(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul = people["rahul"]
    assert client.post("/assistant/messages", headers=rahul, json={"text": "x" * 2001}).status_code == 422
    assert client.post("/assistant/messages", headers=rahul, json={"text": "   "}).status_code == 422
    assert client.post("/assistant/messages", headers=rahul, json={}).status_code == 422
    assert client.post("/assistant/messages", headers=rahul, json={"text": "x" * 2000}).status_code == 201
    assert client.post("/assistant/messages", json={"text": "hello"}).status_code == 401
    assert client.get("/assistant/conversations").status_code == 401


def test_chat_counts_against_the_per_user_limit(
    client: TestClient, people: dict[str, dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    from saathi_api import auth

    monkeypatch.setattr(auth, "limits", lambda: {"api_per_user": Limit(2, 60)})
    rahul = people["rahul"]
    assert [client.post("/assistant/messages", headers=rahul, json={"text": "hi"}).status_code for _ in range(3)] == [
        201,
        201,
        429,
    ]


def test_a_hospital_worry_routes_to_money_sos(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    text = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."
    reply = send(client, people["rahul"], text)["reply"]
    assert reply["intent"] == "hospital"
    [action] = reply["actions"]
    assert (action["kind"], action["route"], action["params"]) == ("open", "sos", {"text": text})
    # The non-hospital text that POST /cases refuses is still answered here.
    assert client.post("/cases", headers=people["rahul"], json={"text": "I want to buy a car"}).status_code == 422
    assert send(client, people["rahul"], "I want to buy a car")["reply"]["intent"] == "afford"


def test_cash_flow_needs_a_consent_for_the_emi_predictor(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    question = "What is my balance?"
    rahul = send(client, people["rahul"], question)["reply"]
    assert rahul["intent"] == "cashflow"
    assert rahul["card"]["type"] == "cashflow"
    facts = {fact["key"]: fact for fact in rahul["facts"]}
    assert facts["current_balance"]["value"] == "11000.00"
    assert facts["current_balance"]["source"] == "aa:mock"
    assert all(fact["source"] and fact["source_ref"] and fact["observed_at"] for fact in rahul["facts"])
    # Baba has given no consent: Saathi asks for one (in Marathi, his language) and shows no figures.
    baba = send(client, people["baba"], question)["reply"]
    assert baba["intent"] == "cashflow"
    assert (baba["facts"], baba["card"]) == ([], None)
    [action] = baba["actions"]
    assert (action["route"], action["label"]) == ("consents", "संमती द्या")


def test_a_spending_question_gets_the_insights_card(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    question = "How much did I spend this month?"
    rahul = send(client, people["rahul"], question)["reply"]
    assert rahul["intent"] == "cashflow"
    assert rahul["card"]["type"] == "insights"
    assert rahul["text"].startswith("In November 2026, you earned ₹92,000 but spent ₹99,348")
    data = rahul["card"]["data"]
    assert (data["month"], data["income"], data["health"]["score"]) == ("2026-11", "92000.00", 38)
    assert [(a["route"], a["params"]) for a in rahul["actions"]] == [("insights", {"month": "2026-11"})]
    assert all(fact["source"] and fact["source_ref"] and fact["observed_at"] for fact in rahul["facts"])
    # Baba gave no insights consent: Saathi offers that template and shows nothing.
    baba = send(client, people["baba"], question)["reply"]
    assert (baba["facts"], baba["card"]) == ([], None)
    [action] = baba["actions"]
    assert (action["route"], action["params"]) == ("consents", {"template": "insights"})


def test_net_worth_credit_and_what_if_cards(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    rahul, baba = people["rahul"], people["baba"]
    net = send(client, rahul, "How much am I worth?")["reply"]
    assert (net["intent"], net["card"]["type"], net["card"]["data"]["net_worth"]) == (
        "net_worth",
        "net_worth",
        "74450.00",
    )
    assert [a["route"] for a in net["actions"]] == ["net_worth"]
    score = send(client, rahul, "What is my CIBIL score?")["reply"]
    assert (score["intent"], score["card"]["type"], score["card"]["data"]["score"]) == ("credit", "credit", 835)
    assert "isn't your bureau score" in score["text"]
    late = send(client, rahul, "What if my salary is late by 10 days?")["reply"]
    assert (late["intent"], late["card"]["type"]) == ("what_if", "what_if")
    assert late["card"]["data"]["salary_delay_days"] == 10
    assert [(a["route"], a["params"]) for a in late["actions"]] == [("what_if", {"salary_delay_days": 10})]
    # Baba has none of these consents: each reply asks for its own one and reads nothing.
    expected = {
        "How much am I worth?": ("consents", {"template": "net_worth"}),
        "What is my CIBIL score?": ("credit", {"needs_consent": "credit_report"}),
        "What if my salary is late by 10 days?": ("consents", {"template": "what_if"}),
    }
    for text, (route, params) in expected.items():
        reply = send(client, baba, text)["reply"]
        assert reply["card"] is None
        assert [(a["route"], a["params"]) for a in reply["actions"]] == [(route, params)], text


def test_emi_question_shows_the_shortfall_with_consent(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = send(client, people["rahul"], "Mera EMI Friday ko hai lekin salary Monday ko aayegi")["reply"]
    assert reply["intent"] == "emi"
    assert "₹4,400 short" in reply["text"]
    facts = {fact["key"]: fact["value"] for fact in reply["facts"]}
    assert (facts["emi_amount"], facts["projected_balance"], facts["shortfall"]) == ("14200.00", "9800.00", "4400.00")
    assert reply["card"]["data"]["shortfall"]["amount"] == "4400.00"
    assert [action["route"] for action in reply["actions"]] == ["alerts"]


def test_readiness_comes_with_its_card(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = send(client, people["rahul"], "How prepared am I for an emergency?")["reply"]
    assert reply["card"]["type"] == "readiness"
    assert reply["card"]["data"]["score"] == client.get("/readiness", headers=people["rahul"]).json()["score"]


class _Fake:
    name = "fake"

    def __init__(self, answer: str) -> None:
        self.answer = answer

    def locate(self, task: str, text: str) -> dict[str, Any]:
        raise LLMError("not used")

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        return self.answer


def test_general_questions_without_a_real_llm_get_the_safe_template(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    reply = send(client, people["rahul"], "What is a mutual fund?")["reply"]
    assert reply["intent"] == "general"
    assert reply["text"].startswith("I can't answer that one well yet.")
    assert [action["reply"] for action in reply["actions"]] == [
        "I want to buy a car",
        "My salary is late",
        "Hospital emergency",
        "I was scammed",
    ]


def test_general_answers_with_invented_numbers_are_replaced(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    def llm(answer: str) -> LLMRouter:
        return LLMRouter({"assistant_general": TaskRoute(("fake",), False, 300)}, {"fake": _Fake(answer)})

    app: Any = client.app
    app.dependency_overrides[get_llm_provider] = lambda: llm("A fund pools money from many people.")
    try:
        assert send(client, people["rahul"], "What is a mutual fund?")["reply"]["text"] == (
            "A fund pools money from many people."
        )
        app.dependency_overrides[get_llm_provider] = lambda: llm("Funds return about 12 a year.")
        reply = send(client, people["rahul"], "What is a mutual fund?")["reply"]
        assert reply["text"].startswith("I can't answer that one well yet.")
    finally:
        app.dependency_overrides.clear()


def test_export_and_account_deletion_include_conversations(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    rahul = people["rahul"]
    rahul_id = uuid.UUID(rahul["X-Saathi-User"])
    conversation_id = send(client, rahul, "I want to buy a car")["conversation"]["id"]
    send(client, people["baba"], "hello")

    exported = client.get("/me/export", headers=rahul).json()
    [conversation] = exported["conversations"]
    assert conversation["id"] == conversation_id
    assert [(m["role"], m["text"]) for m in conversation["messages"]][:1] == [("user", "I want to buy a car")]

    assert client.post("/me/delete/code", headers=rahul).status_code == 202
    response = client.request("DELETE", "/me", headers=rahul, json={"code": "123456"})
    assert response.status_code == 200, response.text
    assert response.json()["conversations_deleted"] == 1
    session.expire_all()
    assert session.execute(select(Conversation).where(Conversation.user_id == rahul_id)).first() is None
    assert (
        session.execute(
            select(ConversationMessage).where(ConversationMessage.conversation_id == uuid.UUID(conversation_id))
        ).first()
        is None
    )
    assert len(client.get("/assistant/conversations", headers=people["baba"]).json()) == 1, "Baba's chat stays"
