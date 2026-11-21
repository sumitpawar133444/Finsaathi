"""C5: subscription questions route to the `subscriptions` intent in English, Hinglish, Hindi and Marathi, without
taking over the journeys that were there before."""

from __future__ import annotations

import pytest

from core.assistant.intents import Intent, classify


@pytest.mark.parametrize(
    "text",
    [
        "my subscriptions",
        "What am I paying for every month?",
        "what do I pay every month",
        "show my recurring payments",
        "Am I still using all my subscriptions?",
        "mere subscriptions dikhao",
        "har mahine kya katta hai",
        "मेरे सब्सक्रिप्शन दिखाओ",
        "हर महीने क्या कटता है",
        "माझी सबस्क्रिप्शन दाखवा",
        "दर महिन्याला काय कापले जाते",
    ],
)
def test_subscription_questions(text: str) -> None:
    assert classify(text) is Intent.SUBSCRIPTIONS


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("How much did I spend last month?", Intent.CASHFLOW),
        ("I want to buy a car", Intent.AFFORD),
        ("Mera EMI Friday ko hai lekin salary Monday ko aayegi", Intent.EMI),
        ("Which mutual fund should I buy?", Intent.INVESTMENT_ADVICE),
        ("I was scammed", Intent.SCAM),
    ],
)
def test_other_journeys_keep_their_intent(text: str, intent: Intent) -> None:
    assert classify(text) is intent
