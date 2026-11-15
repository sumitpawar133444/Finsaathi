"""Intent routing for chat messages (core/assistant/intents.py, config/rules/intents.yaml)."""

from __future__ import annotations

from typing import Any

import pytest

from core.assistant.intents import INTENT_NAMES, Intent, classify, intent_rules, match, parse_rules
from core.rules import RuleFileError, load_rule_file


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        # English and Hinglish
        ("Papa ICU mein hai, 80000 deposit", Intent.HOSPITAL),
        ("Baba ko hospital le gaye, surgery hai", Intent.HOSPITAL),
        ("I want to buy a car", Intent.AFFORD),
        ("Can I afford an iPhone for 1 lakh?", Intent.AFFORD),
        ("Can I afford an iPhone on EMI?", Intent.AFFORD),
        ("bike lena hai", Intent.AFFORD),
        ("I want to save 10 lakh for a car by 2028", Intent.GOAL),
        ("I am planning to buy a house by 2030", Intent.GOAL),
        ("Mera EMI Friday ko hai lekin salary Monday ko aayegi", Intent.EMI),
        ("My salary is late", Intent.EMI),
        ("salary not credited yet", Intent.EMI),
        ("My car EMI is due on Friday", Intent.EMI),
        ("My home loan EMI is due on Friday", Intent.EMI),
        ("my loan payment is due", Intent.EMI),
        ("I need a personal loan", Intent.LOAN),
        ("car loan for 6 lakh", Intent.LOAN),
        ("Which bank gives the best interest rate on a home loan?", Intent.LOAN),
        ("loan chahiye", Intent.LOAN),
        ("Can I afford a car on loan?", Intent.AFFORD),
        ("UPI fraud ho gaya", Intent.SCAM),
        ("I was scammed", Intent.SCAM),
        ("2450 ka payment failed, paise kat gaye", Intent.REFUND),
        ("refund nahi aaya", Intent.REFUND),
        ("claim mein deduction", Intent.APPEAL),
        ("The insurer deducted 18000 from my claim", Intent.APPEAL),
        ("Find a cashless hospital near me", Intent.CASHLESS),
        ("How much did I spend this month?", Intent.CASHFLOW),
        ("What is my balance?", Intent.CASHFLOW),
        ("How prepared am I for an emergency?", Intent.READINESS),
        ("Should I take term insurance?", Intent.PROTECTION),
        ("Is my health insurance cover enough?", Intent.PROTECTION),
        ("talk to a human", Intent.SPECIALIST),
        ("Please call me", Intent.SPECIALIST),
        ("hello", Intent.GREETING),
        ("Namaste", Intent.GREETING),
        ("what can you do", Intent.GREETING),
        ("What is a mutual fund?", Intent.GENERAL),
        ("Toyota", Intent.GENERAL),
        ("", Intent.GENERAL),
        # Hindi
        ("पापा अस्पताल में भर्ती हैं", Intent.HOSPITAL),
        ("मेरी ईएमआई शुक्रवार को है", Intent.EMI),
        ("मेरी सैलरी लेट है", Intent.EMI),
        ("मेरे साथ धोखा हुआ", Intent.SCAM),
        ("पैसे कट गए पर पेमेंट नहीं हुआ", Intent.REFUND),
        ("मुझे कार खरीदनी है", Intent.AFFORD),
        ("जीवन बीमा लेना चाहिए क्या?", Intent.PROTECTION),
        ("मुझे होम लोन चाहिए", Intent.LOAN),
        ("सबसे कम ब्याज दर कहाँ है?", Intent.LOAN),
        ("इस महीने कितना खर्च हुआ?", Intent.CASHFLOW),
        ("नमस्ते", Intent.GREETING),
        # Marathi
        ("बाबा रुग्णालयात दाखल आहेत", Intent.HOSPITAL),
        ("माझा पगार उशिरा आहे, हप्ता भरायचा आहे", Intent.EMI),
        ("माझी फसवणूक झाली", Intent.SCAM),
        ("मला कार खरेदी करायची आहे", Intent.AFFORD),
        ("आरोग्य विमा पुरेसा आहे का?", Intent.PROTECTION),
        ("मला गृहकर्ज हवे आहे", Intent.LOAN),
        ("नमस्कार", Intent.GREETING),
        # M12: net worth, credit health, what-ifs, insights
        ("What is my net worth?", Intent.NET_WORTH),
        ("How much am I worth?", Intent.NET_WORTH),
        ("meri savings kitni hai", Intent.NET_WORTH),
        ("मेरी बचत कितनी है?", Intent.NET_WORTH),
        ("माझी बचत किती आहे?", Intent.NET_WORTH),
        ("What is my credit score?", Intent.CREDIT),
        ("mera CIBIL kitna hai", Intent.CREDIT),
        ("Will my CIBIL score get me a personal loan?", Intent.CREDIT),
        ("मेरा क्रेडिट स्कोर क्या है?", Intent.CREDIT),
        ("माझा सिबिल स्कोअर किती आहे?", Intent.CREDIT),
        ("What if my salary is late by 5 days?", Intent.WHAT_IF),
        ("salary 6 din late ho gayi to?", Intent.WHAT_IF),
        ("अगर सैलरी 10 दिन देर से आई तो?", Intent.WHAT_IF),
        ("पगार उशिरा आला तर काय होईल?", Intent.WHAT_IF),
        ("Where does my money go?", Intent.CASHFLOW),
        ("Show my financial health", Intent.CASHFLOW),
    ],
)
def test_classify(text: str, intent: Intent) -> None:
    assert classify(text) is intent


@pytest.mark.parametrize(
    ("text", "spending"),
    [
        ("How much did I spend this month?", True),
        ("Where does my money go?", True),
        ("इस महीने कितना खर्च हुआ?", True),
        ("What is my balance?", False),
        ("month end balance kitna hoga", False),
    ],
)
def test_spending_questions_get_the_insights_summary(text: str, spending: bool) -> None:
    from core.assistant.phrases import asks_about_spending

    assert asks_about_spending(text) is spending


def test_latin_terms_match_whole_words_only() -> None:
    assert classify("ship it") is Intent.GENERAL, "'hi' inside a word is not a greeting"
    assert classify("Hospitality jobs") is Intent.GENERAL
    assert classify("HELLO there") is Intent.GREETING, "case-insensitive"
    assert classify("talk   to  a   human") is Intent.SPECIALIST, "any whitespace between words"


def test_devanagari_terms_match_inside_words() -> None:
    found = match("बाबा रुग्णालयात आहेत")
    assert (found.intent, found.term) == (Intent.HOSPITAL, "रुग्णालय")


def test_goal_phrasing_beats_afford() -> None:
    assert classify("I want to buy a car") is Intent.AFFORD
    assert classify("I want to save for a car") is Intent.GOAL


def test_a_purchase_item_alone_is_a_weak_afford() -> None:
    found = match("a Honda car")
    assert (found.intent, found.strong) == (Intent.AFFORD, False)
    assert found.priority < match("buy a car").priority


def test_ties_go_to_the_intent_listed_first() -> None:
    keywords = {"en": ["shared"], "hinglish": ["x"], "hi": ["क"], "mr": ["ख"]}
    names = [name for name in INTENT_NAMES if name != "general"]
    entries: list[dict[str, Any]] = [{"name": "general", "priority": 0}]
    entries += [{"name": name, "priority": 5, "keywords": keywords} for name in names]
    assert match("shared", parse_rules({"intents": entries})).intent is Intent(names[0])
    reordered = [entries[0], *reversed(entries[1:])]
    assert match("shared", parse_rules({"intents": reordered})).intent is Intent(names[-1])


def test_the_rule_file_has_every_intent_with_its_source() -> None:
    data = load_rule_file("intents")
    assert data["source"] and data["last_verified"] == "2026-11-15"
    assert sorted(rule.intent.value for rule in intent_rules()) == sorted(INTENT_NAMES)


def test_bad_rule_files_are_refused() -> None:
    data = load_rule_file("intents")
    missing = {**data, "intents": [entry for entry in data["intents"] if entry["name"] != "scam"]}
    with pytest.raises(RuleFileError, match="each of"):
        parse_rules(missing)
    wrong_script = {
        **data,
        "intents": [
            {**entry, "keywords": {**entry["keywords"], "hi": ["hospital"]}} if entry["name"] == "hospital" else entry
            for entry in data["intents"]
        ],
    }
    with pytest.raises(RuleFileError, match="wrong script"):
        parse_rules(wrong_script)
