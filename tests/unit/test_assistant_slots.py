"""What afford and goal questions collect (core/assistant/slots.py), the reply language, and the LLM answer guard."""

from __future__ import annotations

from datetime import date

import pytest

from core.assistant.guard import check_general_answer
from core.assistant.language import reply_language
from core.assistant.slots import parse_target_month, purchase_item

TODAY = date(2026, 11, 15)


@pytest.mark.parametrize(
    ("text", "item"),
    [
        ("I want to buy a car", "car"),
        ("Can I afford an iPhone 15 Pro for 1.2 lakh?", "iPhone 15 Pro"),
        ("new TV for the living room", "TV"),
        ("Saving for my daughter's wedding", "wedding"),
        ("मुझे कार खरीदनी है", "कार"),
        ("What is a mutual fund?", None),
        ("carpool", None),
    ],
)
def test_purchase_item(text: str, item: str | None) -> None:
    assert purchase_item(text) == item


@pytest.mark.parametrize(
    ("text", "iso", "explicit"),
    [
        ("save 10 lakh for a car by December 2028", "2028-12", True),
        ("by dec 2028", "2028-12", True),
        ("by March, 2027", "2027-03", True),
        ("by 2028", "2028-12", True),
        ("before 2030", "2030-12", True),
        ("in 3 years", "2029-11", False),
        ("within 18 months", "2028-05", False),
        ("दिसंबर 2028 तक", "2028-12", True),
        ("२०२८ तक", "2028-12", True),
        ("2029 पर्यंत", "2029-12", True),
        ("3 साल में", "2029-11", False),
    ],
)
def test_target_month(text: str, iso: str, explicit: bool) -> None:
    found = parse_target_month(text, TODAY)
    assert found is not None
    assert (found.iso, found.explicit) == (iso, explicit)


def test_target_month_needs_a_preposition_unless_saathi_asked_for_a_date() -> None:
    assert parse_target_month("2028", TODAY) is None
    found = parse_target_month("2028", TODAY, bare_year=True)
    assert found is not None and found.iso == "2028-12"


def test_past_targets_are_ignored() -> None:
    assert parse_target_month("by January 2020", TODAY) is None
    assert parse_target_month("by 2025", TODAY) is None
    found = parse_target_month("by November 2026", TODAY)
    assert found is not None and found.iso == "2026-11"


def test_no_target_month() -> None:
    assert parse_target_month("I want to buy a car", TODAY) is None
    assert parse_target_month("EMI of 14200 on the 5th", TODAY) is None


@pytest.mark.parametrize(
    ("text", "profile", "language"),
    [
        ("I want to buy a car", "en", "en"),
        ("Mera EMI Friday ko hai", "hinglish", "en"),
        ("I want to buy a car", "hi", "hi"),
        ("I want to buy a car", "mr", "mr"),
        ("मुझे कार खरीदनी है", "en", "hi"),
        ("मेरी सैलरी लेट है", "en", "hi"),
        ("डिसेंबर 2028 पर्यंत", "mr", "mr"),  # no marker words: a Marathi profile decides
        ("दिसंबर 2028 तक", "hinglish", "hi"),
        ("मला कार खरेदी करायची आहे", "en", "mr"),
        ("माझा पगार उशिरा आहे", "hi", "mr"),
        ("Please check my EMI (ईएमआई)", "en", "en"),  # mostly Latin
        ("Hello", None, "en"),
    ],
)
def test_reply_language(text: str, profile: str | None, language: str) -> None:
    assert reply_language(text, profile) == language


# --- the guard on LLM answers (AGENTS rule 2) --------------------------------------------------------------------


def test_a_plain_explanation_passes() -> None:
    answer = "A mutual fund pools money from many people and invests it for them. Its value can go up or down."
    assert check_general_answer(answer, user_text="What is a mutual fund?") == []


@pytest.mark.parametrize(
    "answer",
    [
        "Equity funds have returned about 12 a year.",  # a number the user never wrote
        "You could start with 5000.",
        "You could start with five hundred rupees, about ₹500.",
        "Expect around 12% a year.",
        "Most charge one percent.",
        "See https://example.com for the best fund.",
        "Start with 2 lakh.",
        "शुरुआत ५००० से करें।",  # Devanagari digits
        "",
    ],
)
def test_numbers_amounts_rates_and_links_are_rejected(answer: str) -> None:
    assert check_general_answer(answer, user_text="What is a mutual fund?")


def test_numbers_from_the_users_message_or_the_facts_are_allowed() -> None:
    assert check_general_answer("A tenure of 15 years is long.", user_text="Is a 15 year loan too long?") == []
    assert check_general_answer("That is 2 lakh.", user_text="I have 2 lakh, what is a fund?") == []
    facts = [{"key": "x", "value": "4400.00"}]
    assert check_general_answer("The gap is 4400.", user_text="what now?", facts=facts) == []


def test_long_answers_are_rejected() -> None:
    assert check_general_answer("word " * 300, user_text="What is a mutual fund?")
