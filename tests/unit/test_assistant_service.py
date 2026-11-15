"""Saathi chat turns (core/assistant/service.py) on the seeded Rahul scenario: routing, slot filling, consent gating
for cash flow and EMIs, money owed, readiness, and the guard on LLM answers."""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.assistant import service
from core.assistant.guard import numbers_in
from core.assistant.replies import load_replies
from core.clock import get_clock, parse_travel_target, utcnow
from core.insights import net_worth as net_worth_views
from core.insights import views
from core.recover.money_owed import tat_deadline
from db.models import Conversation, ConversationMessage, MoneyOwed, User
from integrations.llm.provider import LLMError, MockLLMProvider
from integrations.llm.router import LLMRouter, TaskRoute
from saathi_api.seed.rahul import seed_rahul


class FakeLLM:
    """Answers general questions with a fixed text (or fails), and records what it was sent."""

    def __init__(self, answer: str | None) -> None:
        self.name = "fake"
        self.answer = answer
        self.seen: list[dict[str, Any]] = []

    def locate(self, task: str, text: str) -> dict[str, Any]:
        raise LLMError("not used")

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        self.seen.append({"task": task, **context})
        if self.answer is None:
            raise LLMError("fake is down")
        return self.answer


def router(fake: FakeLLM) -> LLMRouter:
    return LLMRouter({"assistant_general": TaskRoute(("fake",), False, 300)}, {"fake": fake})


@pytest.fixture
def people(session: Session) -> dict[str, User]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    summary = seed_rahul(session)
    session.commit()
    found = {key: session.get(User, user_id) for key, user_id in summary.users.items()}
    return {key: user for key, user in found.items() if user is not None}


def say(
    session: Session, user: User, text: str, conversation: Conversation | None = None, **kwargs: Any
) -> tuple[Conversation, ConversationMessage]:
    conv, _, reply = service.handle_message(session, user, text, conversation.id if conversation else None, **kwargs)
    return conv, reply


def facts_of(reply: ConversationMessage) -> dict[str, dict[str, Any]]:
    return {fact["key"]: fact for fact in reply.payload["facts"]}


def routes_of(reply: ConversationMessage) -> list[str | None]:
    return [action["route"] for action in reply.payload["actions"]]


def assert_every_number_is_a_fact(reply: ConversationMessage) -> None:
    facts = reply.payload["facts"]
    allowed = numbers_in(json.dumps([fact["value"] for fact in facts], default=str))
    assert numbers_in(reply.text) <= allowed, reply.text
    for fact in facts:
        assert fact["source"] and fact["source_ref"] and fact["observed_at"], fact


# --- routing ------------------------------------------------------------------------------------------------------


def test_a_hospital_worry_opens_money_sos_with_the_users_words(session: Session, people: dict[str, User]) -> None:
    text = "Papa ICU mein hai, 80000 deposit maang rahe hain"
    conv, reply = say(session, people["rahul"], text)
    assert (conv.intent, reply.intent, reply.role) == ("hospital", "hospital", "saathi")
    [action] = reply.payload["actions"]
    assert action == {
        "kind": "open",
        "label": "Start Money SOS",
        "route": "sos",
        "params": {"text": text},
        "reply": None,
    }
    assert conv.title == text[:60]


@pytest.mark.parametrize(
    ("text", "intent", "route"),
    [
        ("UPI fraud ho gaya", "scam", "scam_sos"),
        ("claim mein deduction", "appeal", "appeal_new"),
        ("Find a cashless hospital near me", "cashless", "hospitals"),
        ("Should I take term insurance?", "protection", "help"),
        ("How prepared am I for an emergency?", "readiness", "readiness"),
        ("2450 ka payment failed, paise kat gaye", "refund", "money_owed"),
    ],
)
def test_journeys_hand_over_to_their_screen(
    session: Session, people: dict[str, User], text: str, intent: str, route: str
) -> None:
    _, reply = say(session, people["rahul"], text)
    assert reply.intent == intent
    assert route in routes_of(reply)
    assert_every_number_is_a_fact(reply)


def test_titles_are_the_first_message_trimmed(session: Session, people: dict[str, User]) -> None:
    conv, _ = say(session, people["rahul"], "  hello   " + "x" * 100)
    assert conv.title == ("hello " + "x" * 100)[:60]
    say(session, people["rahul"], "talk to a human", conv)
    assert conv.title.startswith("hello"), "later messages keep the title"


def test_greeting_offers_quick_replies(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "hello")
    replies = [action["reply"] for action in reply.payload["actions"]]
    assert replies == ["I want to buy a car", "My salary is late", "Hospital emergency", "I was scammed"]
    assert all(action["kind"] == "reply" for action in reply.payload["actions"])


def test_specialist_gives_the_helpline_only_when_configured(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "talk to a human", helpline="")
    assert "isn't set up" in reply.text and reply.payload["facts"] == []
    _, reply = say(session, people["rahul"], "talk to a human", helpline="1800-000-0000")
    assert "1800-000-0000" in reply.text
    assert facts_of(reply)["helpline"]["source_ref"] == "SAATHI_HELPLINE"
    assert routes_of(reply) == ["help"]


# --- language -----------------------------------------------------------------------------------------------------


def test_replies_follow_the_profile_or_the_script(session: Session, people: dict[str, User]) -> None:
    replies = load_replies()
    rahul, baba = people["rahul"], people["baba"]
    assert (rahul.language, baba.language) == ("hinglish", "mr")
    _, reply = say(session, rahul, "Papa hospital mein hai")
    assert reply.text == replies.templates["hospital"]["en"], "Hinglish profiles read English"
    _, reply = say(session, rahul, "पापा अस्पताल में भर्ती हैं")
    assert reply.text == replies.templates["hospital"]["hi"]
    assert reply.payload["actions"][0]["label"] == "Money SOS शुरू करें"
    _, reply = say(session, rahul, "बाबा रुग्णालयात दाखल आहेत")
    assert reply.text == replies.templates["hospital"]["mr"]
    _, reply = say(session, baba, "hospital emergency")
    assert reply.text == replies.templates["hospital"]["mr"], "Latin text: the profile language"


# --- afford and goal slot filling -----------------------------------------------------------------------------------


def test_afford_asks_for_the_price_then_gives_a_verdict(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "I want to buy a car")
    assert reply.intent == "afford"
    assert reply.text == "Sure. Roughly how much will the car cost? A rough figure is fine."
    assert reply.payload["actions"] == [] and conv.slots == {"item": "car"}

    conv, reply = say(session, rahul, "around 8 lakh", conv)
    assert reply.intent == "afford", "a bare amount continues the question"
    assert "₹8,00,000" in reply.text and "Can I afford it?" not in reply.text
    afford, compare = reply.payload["actions"]
    assert (afford["route"], afford["label"], afford["params"]) == (
        "afford",
        "See all options",
        {"item": "car", "price": "800000.00", "category": "car"},
    )
    assert (compare["route"], compare["params"]["category"]) == ("loans", "car")
    card = reply.payload["card"]
    assert card["type"] == "afford"
    assert card["data"]["verdict"] in ("yes", "yes_with_plan", "not_now")
    assert card["data"]["data_source"] == "accounts", "Rahul gave the affordability consent"
    assert len(card["data"]["quotes"]) == 3 and all(q["url"].startswith("https://") for q in card["data"]["quotes"])
    assert card["data"]["disclaimer"].startswith("Indicative rates published by each lender")
    facts = facts_of(reply)
    [user_message] = [m for m in service.messages_of(session, conv) if m.seq == 3]
    assert facts["price"]["value"] == "800000.00"
    assert facts["price"]["source"] == "user_message"
    assert facts["price"]["source_ref"] == f"conversation_messages/{user_message.id}#chars=7-13"
    assert facts["monthly_income"]["source"] == "aa:mock"
    assert_every_number_is_a_fact(reply)


def test_afford_in_one_message(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "Can I afford an iPhone for 1 lakh?")
    assert reply.payload["actions"][0]["params"] == {"item": "iPhone", "price": "100000.00", "category": "personal"}
    assert reply.payload["actions"][1]["params"] == {"category": "personal", "amount": "100000.00"}
    assert "₹1,00,000" in reply.text
    assert_every_number_is_a_fact(reply)


def test_afford_without_consent_asks_for_income_and_reads_nothing(
    session: Session, people: dict[str, User], monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.gateway import internal_tools

    def never(*_: Any, **__: Any) -> Any:
        raise AssertionError("read account data without a consent")

    monkeypatch.setattr(internal_tools, "load_finance", never)
    _, reply = say(session, people["baba"], "Can I afford a car for 8 lakh?")
    assert reply.text == load_replies().render("afford_needs_input", "mr", item="car", price="₹8,00,000")
    afford, consent = reply.payload["actions"]
    assert (afford["route"], afford["params"]) == ("afford", {"item": "car", "price": "800000.00", "category": "car"})
    assert (consent["route"], consent["params"]) == ("consents", {"template": "affordability"})
    assert reply.payload["card"] is None
    assert reply.payload["meta"]["needs"] == ["monthly_income", "monthly_expenses"]
    assert_every_number_is_a_fact(reply)


def test_the_cash_flow_consent_alone_does_not_answer_an_afford_question(
    session: Session, people: dict[str, User]
) -> None:
    from core.consent.service import purge_consent_data
    from db.models import AAConsent

    rahul = people["rahul"]
    affordability = session.execute(
        select(AAConsent).where(AAConsent.user_id == rahul.id, AAConsent.template == "affordability")
    ).scalar_one()
    affordability.status = "REVOKED"
    purge_consent_data(session, affordability)
    _, reply = say(session, rahul, "Can I afford a car for 8 lakh?")
    assert reply.payload["card"] is None
    assert reply.payload["meta"]["needs"] == ["monthly_income", "monthly_expenses"]
    assert [a["route"] for a in reply.payload["actions"]] == ["afford", "consents"]
    assert reply.payload["actions"][1]["params"] == {"template": "affordability"}
    assert "monthly_income" not in facts_of(reply), "cash-flow data is not used for affordability"


# --- loan: the honest comparison ----------------------------------------------------------------------------------


def test_a_car_loan_question_gets_the_comparison(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "I need a car loan of 6.4 lakh")
    assert reply.intent == "loan"
    assert reply.text.startswith("For a car loan of ₹6,40,000 over 60 months, State Bank of India costs the least")
    card = reply.payload["card"]
    assert card["type"] == "loan_compare"
    data = card["data"]
    assert (data["category"], data["amount"], data["tenure_months"]) == ("car", "640000.00", 60)
    assert [q["rank"] for q in data["quotes"]] == [1, 2, 3]
    assert all(q["url"].startswith("https://") and q["last_verified"] == "2026-11-15" for q in data["quotes"])
    assert data["ranking"] == "worst_case_total_cost" and "commission" in data["disclaimer"]
    [action] = reply.payload["actions"]
    assert (action["route"], action["label"], action["params"]) == (
        "loans",
        "Compare loans",
        {"category": "car", "tenure_months": 60, "amount": "640000.00"},
    )
    facts = facts_of(reply)
    assert facts["best_rate_max"]["source"].startswith("https://sbi.bank.in")
    assert facts["tenure_months"]["source"] == "config/rules/lenders.yaml"
    assert_every_number_is_a_fact(reply)


def test_a_loan_question_asks_for_the_amount_then_compares(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "home loan chahiye")
    assert reply.intent == "loan"
    assert reply.text.startswith("Sure. Roughly how much do you want to borrow for the home loan?")
    assert reply.payload["actions"][0]["params"] == {"category": "home", "tenure_months": 240}
    conv, reply = say(session, rahul, "40 lakh", conv)
    assert reply.intent == "loan", "a bare amount continues the question"
    assert reply.payload["card"]["data"]["category"] == "home"
    assert reply.payload["card"]["data"]["amount"] == "4000000.00"
    assert_every_number_is_a_fact(reply)


def test_a_loan_question_in_hindi(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "मुझे 3 लाख का पर्सनल लोन चाहिए")
    assert reply.intent == "loan"
    assert reply.payload["card"]["data"]["category"] == "personal"
    assert "पर्सनल लोन" in reply.text
    assert_every_number_is_a_fact(reply)


def test_afford_without_an_item_asks_for_both(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "Can I afford it?")
    assert reply.text == load_replies().templates["afford_ask_what"]["en"]


def test_goal_asks_for_the_date_and_accepts_a_bare_year(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "I want to save 10 lakh for a car")
    assert reply.intent == "goal"
    assert reply.text == "By when do you need ₹10,00,000 for the car? Tell me the month and year."
    conv, reply = say(session, rahul, "2029", conv)
    assert reply.intent == "goal"
    assert reply.text.startswith("Goal noted: ₹10,00,000 for the car by December 2029.")
    [action] = reply.payload["actions"]
    assert (action["route"], action["label"], action["params"]) == (
        "goals",
        "Create this goal",
        {"name": "Car", "type": "vehicle", "target_amount": "1000000.00", "target_date": "2029-12-31"},
    )
    assert facts_of(reply)["target_month"]["value"] == "2029-12"
    assert_every_number_is_a_fact(reply)


def test_goal_in_one_message_beats_afford(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "I want to save 10 lakh for a car by December 2028")
    assert reply.intent == "goal"
    assert reply.payload["actions"][0]["params"]["target_date"] == "2028-12-31"


def test_goal_in_marathi(session: Session, people: dict[str, User]) -> None:
    baba = people["baba"]
    conv, reply = say(session, baba, "मला 5 लाख बचत करायची आहे")
    assert reply.intent == "goal"
    assert reply.text == load_replies().render("goal_ask_date", "mr", amount="₹5,00,000", item="या ध्येया")
    conv, reply = say(session, baba, "डिसेंबर 2028 पर्यंत", conv)
    assert reply.text.startswith("ध्येय नोंदवले: डिसेंबर 2028 पर्यंत")


def test_a_stronger_intent_interrupts_slot_filling(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, _ = say(session, rahul, "I want to buy a car")
    conv, reply = say(session, rahul, "UPI fraud ho gaya", conv)
    assert reply.intent == "scam" and conv.slots == {}
    conv, reply = say(session, rahul, "8 lakh", conv)
    assert reply.intent == "general", "the afford question was left behind"


def test_switching_from_afford_to_goal_keeps_what_was_said(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, _ = say(session, rahul, "Can I afford a car for 8 lakh?")
    conv, reply = say(session, rahul, "Actually I want to save for it by 2028", conv)
    assert reply.intent == "goal"
    assert reply.payload["actions"][0]["params"] == {
        "name": "Car",
        "type": "vehicle",
        "target_amount": "800000.00",
        "target_date": "2028-12-31",
    }


def test_a_new_afford_question_starts_fresh(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, _ = say(session, rahul, "Can I afford a car for 8 lakh?")
    conv, reply = say(session, rahul, "Can I afford a laptop?", conv)
    assert reply.text == "Sure. Roughly how much will the laptop cost? A rough figure is fine."


# --- cash flow and EMI: only with consent (AGENTS rule 4) -----------------------------------------------------------


def test_without_consent_saathi_asks_for_it_and_reads_nothing(
    session: Session, people: dict[str, User], monkeypatch: pytest.MonkeyPatch
) -> None:
    def never(*_: Any, **__: Any) -> Any:
        raise AssertionError("read bank data without a consent")

    monkeypatch.setattr(service, "load_finance", never)
    monkeypatch.setattr(service, "project_balances", never)
    monkeypatch.setattr(service, "predict_emi_risks", never)
    monkeypatch.setattr(views, "load_finance", never)
    monkeypatch.setattr(net_worth_views, "load_finance", never)
    baba = people["baba"]
    asks = {
        "What is my balance?": ("consent_needed", {"purpose": "emi_bounce_predictor"}),
        "My salary is late": ("consent_needed", {"purpose": "emi_bounce_predictor"}),
        # M12: each new answer asks for its own consent, never the cash-flow one.
        "How much did I spend this month?": ("insights_consent", {"template": "insights"}),
        "What if my salary is late by 5 days?": ("what_if_consent", {"template": "what_if"}),
        "What is my net worth?": ("net_worth_consent", {"template": "net_worth"}),
    }
    for text, (template, params) in asks.items():
        _, reply = say(session, baba, text, language="en")
        assert reply.text == load_replies().templates[template]["en"], text
        assert reply.payload["card"] is None
        assert [f for f in reply.payload["facts"] if f["source"].startswith("aa:")] == []
        [action] = reply.payload["actions"]
        assert (action["route"], action["params"]) == ("consents", params)


def test_emi_with_consent_shows_the_shortfall_before_salary(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "Mera EMI Friday ko hai lekin salary Monday ko aayegi")
    assert reply.intent == "emi"
    assert reply.text == (
        "Heads up: your ₹14,200 EMI is due on 5 Dec 2026, but your balance is expected to be ₹9,800 that day, "
        "so you may be ₹4,400 short. Let's fix it before it bounces. "
        "Your salary usually comes on day 7 of the month, after this EMI is due."
    )
    facts = facts_of(reply)
    assert (facts["shortfall"]["value"], facts["projected_balance"]["value"]) == ("4400.00", "9800.00")
    assert facts["starting_balance"]["source"] == "aa:mock"
    assert reply.payload["card"]["type"] == "cashflow"
    assert reply.payload["card"]["data"]["shortfall"] == {"date": "2026-12-05", "amount": "4400.00"}
    assert routes_of(reply) == ["alerts"]
    assert_every_number_is_a_fact(reply)


def test_cashflow_with_consent_projects_the_balance(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "What is my balance at month end?")
    assert reply.intent == "cashflow"
    facts = facts_of(reply)
    assert facts["current_balance"]["value"] == "11000.00"
    assert facts["next_emi_amount"]["value"] == "14200.00"
    assert facts["next_emi_date"]["value"] == "2026-12-05"
    card = reply.payload["card"]
    assert card["type"] == "cashflow"
    assert card["data"]["lowest"]["balance"] == facts["lowest_balance"]["value"]
    assert card["data"]["next_emi"]["amount"] == "14200.00"
    assert len(card["data"]["days"]) == 14
    assert "₹11,000" in reply.text and "₹14,200" in reply.text and "5 Dec 2026" in reply.text
    assert_every_number_is_a_fact(reply)


# --- readiness and money owed ---------------------------------------------------------------------------------------


def test_readiness_card_has_the_score_and_top_fixes(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "How prepared am I?")
    card = reply.payload["card"]
    assert card["type"] == "readiness"
    assert facts_of(reply)["readiness_score"]["value"] == card["data"]["score"]
    assert f"is {card['data']['score']}." in reply.text
    assert 0 < len(card["data"]["fixes"]) <= 3
    assert_every_number_is_a_fact(reply)


def test_refund_lists_money_owed_with_its_evidence(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    _, reply = say(session, rahul, "refund nahi aaya")
    assert reply.text == load_replies().templates["refund_none"]["en"]
    txn_date = date(2026, 11, 28)
    session.add(
        MoneyOwed(
            id=uuid.uuid4(),
            user_id=rahul.id,
            kind="failed_upi_p2p",
            amount=Decimal("2450.00"),
            txn_ref="SYN-UPI-0001",
            txn_date=txn_date,
            tat_deadline=tat_deadline("failed_upi_p2p", txn_date),
            compensation_due=Decimal("300.00"),
            status="open",
            payee="Sharma Kirana",
            source="paytm:mock",
            source_ref="paytm.fetch_order_list#SYN-UPI-0001",
            observed_at=utcnow(),
        )
    )
    session.flush()
    _, reply = say(session, rahul, "2450 ka payment failed, paise kat gaye")
    assert reply.text == load_replies().templates["refund_found"]["en"]
    facts = facts_of(reply)
    assert facts["owed_SYN-UPI-0001"]["value"] == "2450.00"
    assert facts["owed_SYN-UPI-0001"]["source"] == "paytm:mock"
    assert facts["owed_SYN-UPI-0001_deadline"]["source"] == "config/rules/rbi_tat.yaml"
    assert facts["owed_SYN-UPI-0001_compensation"]["value"] == "300.00"


# --- general questions: the LLM never adds numbers (AGENTS rules 1-2) -----------------------------------------------


def test_with_only_the_mock_llm_general_questions_get_the_safe_template(
    session: Session, people: dict[str, User]
) -> None:
    mock_only = LLMRouter({"assistant_general": TaskRoute(("mock",), False, 300)}, {"mock": MockLLMProvider()})
    _, reply = say(session, people["rahul"], "What is a mutual fund?", llm=mock_only)
    assert reply.intent == "general"
    assert reply.text == load_replies().templates["general_fallback"]["en"]
    assert [a["kind"] for a in reply.payload["actions"]] == ["reply"] * 4
    assert reply.payload["meta"]["answered_by"] == "template"


def test_a_clean_llm_answer_is_used(session: Session, people: dict[str, User]) -> None:
    answer = "A mutual fund pools money from many people and invests it for them. Its value can go up or down."
    fake = FakeLLM(answer)
    _, reply = say(session, people["rahul"], "What is a mutual fund?", llm=router(fake))
    assert reply.text == answer
    assert reply.payload["meta"]["answered_by"] == "fake"
    assert reply.payload["actions"] == [] and reply.payload["facts"] == []
    assert fake.seen == [{"task": "assistant_general", "question": "What is a mutual fund?", "language": "English"}]


@pytest.mark.parametrize(
    "answer",
    [
        "Index funds have returned about 12 a year, so invest 5000 a month.",
        "Most funds charge about 1% a year.",
        "Start with ₹500.",
    ],
)
def test_llm_answers_with_numbers_are_rejected(session: Session, people: dict[str, User], answer: str) -> None:
    _, reply = say(session, people["rahul"], "What is a mutual fund?", llm=router(FakeLLM(answer)))
    assert reply.text == load_replies().templates["general_fallback"]["en"]
    assert reply.payload["meta"]["rejected"]
    stored = session.execute(select(ConversationMessage).where(ConversationMessage.id == reply.id)).scalar_one()
    assert "5000" not in stored.text and "12" not in stored.text


def test_an_llm_error_falls_back_to_the_template(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "What is a mutual fund?", llm=router(FakeLLM(None)))
    assert reply.text == load_replies().templates["general_fallback"]["en"]


def test_the_llm_never_sees_the_users_name_or_phone(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    fake = FakeLLM("A mutual fund pools money from many people.")
    say(session, rahul, f"I am {rahul.name}, call {rahul.phone}. What is a mutual fund?", llm=router(fake))
    sent = json.dumps(fake.seen, ensure_ascii=False)
    assert rahul.name not in sent and rahul.phone not in sent
    assert "mutual fund" in sent


# --- conversations --------------------------------------------------------------------------------------------------


def test_other_users_conversations_are_not_found(session: Session, people: dict[str, User]) -> None:
    conv, _ = say(session, people["rahul"], "hello")
    with pytest.raises(service.AssistantError) as raised:
        say(session, people["baba"], "hello", conv)
    assert raised.value.status == 404
    with pytest.raises(service.AssistantError):
        service.rename(session, people["baba"], conv.id, "mine now")


def test_messages_are_numbered_in_order(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, _ = say(session, rahul, "hello")
    say(session, rahul, "I want to buy a car", conv)
    messages = service.messages_of(session, conv)
    assert [(m.seq, m.role) for m in messages] == [(1, "user"), (2, "saathi"), (3, "user"), (4, "saathi")]
    assert conv.intent == "afford"


def test_blank_and_long_messages_are_refused(session: Session, people: dict[str, User]) -> None:
    for text in ("   ", "x" * 2001):
        with pytest.raises(service.AssistantError) as raised:
            service.handle_message(session, people["rahul"], text)
        assert raised.value.status == 422


# --- the money picture (M12) ----------------------------------------------------------------------------------------


def test_a_spending_question_gets_the_monthly_insights(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "Where does my money go?", language="en")
    assert (reply.intent, reply.payload["card"]["type"]) == ("cashflow", "insights")
    assert reply.text == (
        "In November 2026, you earned ₹92,000 but spent ₹99,348: ₹7,348 more than came in. "
        "Spending was 14% higher than the month before. "
        "Your financial health score is 38 out of 100 (Needs attention). I noticed 4 things worth a look."
    )
    facts = facts_of(reply)
    assert (facts["income"]["value"], facts["spending"]["value"], facts["savings"]["value"]) == (
        "92000.00",
        "99348.00",
        "-7348.00",
    )
    assert facts["income"]["source"] == "aa:mock"
    assert routes_of(reply) == ["insights"]
    assert_every_number_is_a_fact(reply)


@pytest.mark.parametrize(
    ("text", "language", "starts"),
    [
        ("मेरा खर्च कितना हुआ?", "hi", "नवंबर 2026 में आपकी आमदनी ₹92,000 रही"),
        ("माझा खर्च किती झाला?", "mr", "नोव्हेंबर 2026 मध्ये"),
    ],
)
def test_insights_in_hindi_and_marathi(
    session: Session, people: dict[str, User], text: str, language: str, starts: str
) -> None:
    _, reply = say(session, people["rahul"], text, language=language)
    assert reply.payload["card"]["type"] == "insights"
    assert reply.text.startswith(starts)
    assert_every_number_is_a_fact(reply)


def test_net_worth_from_holdings_and_the_credit_report(session: Session, people: dict[str, User]) -> None:
    for text in ("What is my net worth?", "meri savings kitni hai", "मेरी बचत कितनी है?"):
        _, reply = say(session, people["rahul"], text)
        assert reply.intent == "net_worth", text
        assert reply.payload["card"]["type"] == "net_worth"
        assert_every_number_is_a_fact(reply)
    _, reply = say(session, people["rahul"], "How much am I worth?", language="en")
    assert reply.text == (
        "You own ₹5,02,750 and owe ₹4,28,300, so your net worth is ₹74,450. "
        "Of what you own, ₹1,76,400 is in bank accounts and fixed deposits."
    )
    facts = facts_of(reply)
    assert facts["liability_XXXXXX5521"]["source"] == "bureau:mock"
    assert facts["asset_1"]["source"] == "aa:mock"


def test_net_worth_without_the_credit_consent_counts_assets_only(session: Session, people: dict[str, User]) -> None:
    from core.credit import service as credit

    rahul = people["rahul"]
    credit.revoke_consent(session, rahul, utcnow())
    _, reply = say(session, rahul, "What is my net worth?", language="en")
    assert reply.text.startswith("Your accounts and investments add up to ₹5,02,750")
    assert reply.payload["card"]["data"]["net_worth"] is None
    assert [(a["route"], a["params"]) for a in reply.payload["actions"]] == [
        ("net_worth", None),
        ("credit", {"needs_consent": "credit_report"}),
    ]
    assert_every_number_is_a_fact(reply)


def test_credit_score_is_labelled_an_estimate(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["rahul"], "What's my CIBIL score?", language="en")
    assert reply.intent == "credit"
    assert reply.text == (
        "Saathi's estimate of your credit score is 835 (Excellent) on the 300 to 900 scale. It isn't your bureau "
        "score: lenders use the bureau's own, which can differ. The area to work on first: new credit."
    )
    card = reply.payload["card"]
    assert (card["type"], card["data"]["label"]) == ("credit", "Saathi's estimate, not your bureau score")
    assert card["data"]["report"]["synthetic"] is True
    assert_every_number_is_a_fact(reply)
    _, hindi = say(session, people["rahul"], "मेरा सिबिल स्कोर क्या है?", language="hi")
    assert hindi.intent == "credit" and "835" in hindi.text
    assert_every_number_is_a_fact(hindi)


def test_credit_without_consent_points_to_the_credit_screen(session: Session, people: dict[str, User]) -> None:
    _, reply = say(session, people["baba"], "credit score", language="en")
    assert reply.text == load_replies().templates["credit_consent"]["en"]
    assert [(a["route"], a["params"]) for a in reply.payload["actions"]] == [
        ("credit", {"needs_consent": "credit_report"})
    ]


def test_what_if_asks_for_the_days_then_answers(session: Session, people: dict[str, User]) -> None:
    rahul = people["rahul"]
    conv, reply = say(session, rahul, "What if my salary comes late?", language="en")
    assert reply.intent == "what_if"
    assert reply.text == "Sure. By how many days do you expect your salary to be late? I can look at up to 20 days."
    assert reply.payload["meta"]["missing"] == ["delay_days"]
    assert_every_number_is_a_fact(reply)
    conv, reply = say(session, rahul, "25", conv, language="en")
    assert reply.text == "I can look at a salary up to 20 days late. Tell me a smaller number of days."
    conv, reply = say(session, rahul, "10", conv, language="en")
    assert reply.intent == "what_if"
    assert reply.text == (
        "If your salary comes 10 days late, on 17 Dec 2026, your balance may fall ₹27,649 short on 5 Dec 2026. "
        "You can cover it without paying anything extra, for example from savings above your emergency floor. "
        "Open the what-if to see each step."
    )
    card = reply.payload["card"]["data"]
    assert (card["salary_delay_days"], card["payday"], card["shortfall"]["amount"]) == (10, "2026-12-17", "27649.00")
    assert card["cheapest_plan"]["cost"] == "0" and not card["cheapest_plan"]["uses_loan"]
    facts = facts_of(reply)
    assert facts["delay_days_mentioned"]["source"] == "user_message"
    assert_every_number_is_a_fact(reply)


@pytest.mark.parametrize(
    ("text", "language"),
    [("salary 5 din late ho gayi to kya hoga?", "hinglish"), ("अगर सैलरी 5 दिन देर से आई तो?", "hi")],
)
def test_what_if_reads_the_days_in_hinglish_and_hindi(
    session: Session, people: dict[str, User], text: str, language: str
) -> None:
    _, reply = say(session, people["rahul"], text, language=language)
    assert reply.intent == "what_if"
    assert reply.payload["card"]["data"]["salary_delay_days"] == 5
    assert_every_number_is_a_fact(reply)
