"""What-if changes in chat (core/assistant/scenarios.py and the scenario intent, C7), in four languages."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D
from typing import Any

import pytest

from core.assistant.intents import Intent, classify
from core.assistant.scenarios import parse_pct, parse_scenario, parse_words
from core.rules import RuleFileError, load_rule_file

TODAY = date(2026, 12, 2)


@pytest.mark.parametrize(
    ("text", "values"),
    [
        ("cut dining by 30%", [D(30)]),
        ("a 12.5 percent raise", [D("12.5")]),
        ("10 per cent less", [D(10)]),
        ("३० प्रतिशत कम", [D(30)]),
        ("१०% पगारवाढ", [D(10)]),
        ("10 टक्के", [D(10)]),
        ("rent 5000 more", []),
    ],
)
def test_parse_pct(text: str, values: list[D]) -> None:
    assert [m.value for m in parse_pct(text)] == values


@pytest.mark.parametrize(
    ("text", "scenario"),
    [
        ("What if I cut dining out by 30%?", {"type": "category_change", "category": "food", "pct": "-30"}),
        ("What if my rent goes up by 5000?", {"type": "fixed_cost_change", "category": "rent", "delta": "5000.00"}),
        (
            "What if my rent goes up by ₹5,000 from April?",
            {"type": "fixed_cost_change", "category": "rent", "delta": "5000.00", "from_month": "2027-04"},
        ),
        ("What if I get a 10% raise?", {"type": "income_change", "pct": "10"}),
        ("What if my salary goes down by 15%?", {"type": "income_change", "pct": "-15"}),
        ("What if my rent goes up to 26000?", {"type": "fixed_cost_change", "category": "rent", "amount": "26000.00"}),
        # A bare 2000 reads as a year (core/assistant/amounts.py), so the EMI rise is written with the rupee sign.
        (
            "What if my EMI goes up by ₹2000 from March 2027",
            {"type": "fixed_cost_change", "category": "emi", "delta": "2000.00", "from_month": "2027-03"},
        ),
        ("What if I spend 20% less on shopping?", {"type": "category_change", "category": "shopping", "pct": "-20"}),
        # Hinglish
        ("agar dining out 30% kam karu to?", {"type": "category_change", "category": "food", "pct": "-30"}),
        ("agar mera kiraya 5000 badh jaye to?", {"type": "fixed_cost_change", "category": "rent", "delta": "5000.00"}),
        ("agar mujhe 10% hike mile to?", {"type": "income_change", "pct": "10"}),
        # Hindi
        ("अगर मैं बाहर खाने का खर्च 30% कम कर दूं तो?", {"type": "category_change", "category": "food", "pct": "-30"}),
        (
            "अगर मेरा किराया अप्रैल से 5000 बढ़ जाए तो?",
            {"type": "fixed_cost_change", "category": "rent", "delta": "5000.00", "from_month": "2027-04"},
        ),
        ("अगर मुझे 10% इंक्रीमेंट मिले तो?", {"type": "income_change", "pct": "10"}),
        # Marathi
        ("जर मी बाहेरच्या जेवणावर ३०% कमी खर्च केला तर?", {"type": "category_change", "category": "food", "pct": "-30"}),
        ("जर माझे घरभाडे ५००० ने वाढले तर?", {"type": "fixed_cost_change", "category": "rent", "delta": "5000.00"}),
        ("जर मला १०% पगारवाढ मिळाली तर?", {"type": "income_change", "pct": "10"}),
    ],
)
def test_parse_scenario(text: str, scenario: dict[str, Any]) -> None:
    draft = parse_scenario(text, TODAY)
    assert draft.scenario == scenario
    assert draft.mentions and all(m["raw"] for m in draft.mentions)


@pytest.mark.parametrize(
    ("text", "missing"),
    [
        ("What if things change?", ("what",)),
        ("What if I cut dining out?", ("pct",)),
        ("What if my rent goes up?", ("amount",)),
        ("What if my rent is 5000?", ("direction",)),
    ],
)
def test_what_is_missing_is_said(text: str, missing: tuple[str, ...]) -> None:
    draft = parse_scenario(text, TODAY)
    assert (draft.scenario, draft.missing) == (None, missing)


def test_a_month_already_gone_this_year_means_next_year() -> None:
    draft = parse_scenario("What if my rent goes up by 3000 from December", TODAY)
    assert draft.scenario is not None and draft.scenario["from_month"] == "2026-12"
    draft = parse_scenario("What if my rent goes up by 3000 from November", TODAY)
    assert draft.scenario is not None and draft.scenario["from_month"] == "2027-11"


@pytest.mark.parametrize(
    "text",
    [
        "What if I cut dining out by 30%?",
        "What if my rent goes up by 5000?",
        "What if I get a 10% raise?",
        "agar dining out 30% kam karu to?",
        "agar mera kiraya 5000 badh jaye to?",
        "agar mujhe 10% hike mile to?",
        "अगर मैं बाहर खाने का खर्च 30% कम कर दूं तो?",
        "अगर मेरा किराया 5000 बढ़ जाए तो?",
        "अगर मुझे 10% इंक्रीमेंट मिले तो?",
        "जर मी बाहेरच्या जेवणावर ३०% कमी खर्च केला तर?",
        "जर माझे घरभाडे ५००० ने वाढले तर?",
        "जर मला १०% पगारवाढ मिळाली तर?",
        "What if my salary goes up by 10%?",
    ],
)
def test_scenario_phrases_route_to_the_scenario_intent(text: str) -> None:
    assert classify(text) is Intent.SCENARIO


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("What if my salary is late by 5 days?", Intent.WHAT_IF),
        ("salary 6 din late ho gayi to?", Intent.WHAT_IF),
        ("अगर सैलरी 10 दिन देर से आई तो?", Intent.WHAT_IF),
        ("पगार उशिरा आला तर काय होईल?", Intent.WHAT_IF),
        ("What if I skip a bill?", Intent.WHAT_IF),
        ("Which mutual fund should I buy?", Intent.INVESTMENT_ADVICE),
        ("What if I invest more in stocks?", Intent.INVESTMENT_ADVICE),
        ("सबसे कम ब्याज दर कहाँ है?", Intent.LOAN),
        ("I want to save 10 lakh for a car by 2028", Intent.GOAL),
    ],
)
def test_other_intents_keep_their_phrases(text: str, intent: Intent) -> None:
    assert classify(text) is intent


def test_word_lists_are_checked() -> None:
    data = load_rule_file("plan")
    broken = {**data, "assistant": {**data["assistant"], "rent_words": {"hi": ["rent"]}}}
    with pytest.raises(RuleFileError, match="wrong script"):
        parse_words(broken)
    with pytest.raises(RuleFileError, match="needs"):
        parse_words({**data, "assistant": {}})
