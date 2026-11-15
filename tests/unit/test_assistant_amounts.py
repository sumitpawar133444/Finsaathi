"""Rupee amounts in chat messages (core/assistant/amounts.py): deterministic, Decimal, with exact spans."""

from __future__ import annotations

from decimal import Decimal

import pytest

from core.assistant.amounts import ascii_digits, parse_amounts


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("₹80,000", ["80000"]),
        ("₹ 80,000", ["80000"]),
        ("80000", ["80000"]),
        ("1,20,000", ["120000"]),
        ("120,000", ["120000"]),
        ("12,34,567", ["1234567"]),
        ("Rs. 5,000 only", ["5000"]),
        ("rs500", ["500"]),
        ("Rs 50", ["50"]),
        ("INR 2500", ["2500"]),
        ("2500 rupees", ["2500"]),
        ("50 rs", ["50"]),
        ("₹1,50,000.50", ["150000.50"]),
        ("60k", ["60000"]),
        ("60 K", ["60000"]),
        ("10 thousand", ["10000"]),
        ("5 hazaar", ["5000"]),
        ("5 hazar", ["5000"]),
        ("1.2 lakh", ["120000"]),
        ("1.5 lakh", ["150000"]),
        ("2 lakhs", ["200000"]),
        ("3 lac", ["300000"]),
        ("15L", ["1500000"]),
        ("15 l", ["1500000"]),
        ("5 crore", ["50000000"]),
        ("2.5cr", ["25000000"]),
        ("२५००", ["2500"]),
        ("२,५००", ["2500"]),
        ("२ लाख", ["200000"]),
        ("५ ह\u095bार", ["5000"]),  # precomposed ज़
        ("५ हज\u093cार", ["5000"]),  # ज + nukta as two code points
        ("१ करो\u095c", ["10000000"]),
        ("१ करोड\u093c", ["10000000"]),
        ("१ करोड", ["10000000"]),
        ("२५०० रुपये", ["2500"]),
        ("Papa ICU mein hai, 80000 deposit", ["80000"]),
        ("2450 ka payment failed, paise kat gaye", ["2450"]),
        ("I want to save 10 lakh for a car by 2028", ["1000000"]),
        ("Can I afford an iPhone for 1 lakh?", ["100000"]),
        ("bill is 5 lakh, insurance covers 3 lakh", ["500000", "300000"]),
        ("My EMI of 14200 is due", ["14200"]),
        ("14200 EMI due on Friday", ["14200"]),
    ],
)
def test_amounts(text: str, expected: list[str]) -> None:
    assert [mention.value for mention in parse_amounts(text)] == [Decimal(value) for value in expected]


@pytest.mark.parametrize(
    "text",
    [
        "by 2028",  # a year
        "in December 2028",
        "EMI on the 5th",  # a day
        "5 Dec",
        "Dec 5",
        "for 12 months",  # durations
        "in 3 years",
        "2 saal mein",
        "at 10:30",  # a time
        "rate is 20%",  # a percentage
        "rate is 12 percent",
        "call me on 9876543210",  # a phone number
        "2 kids and 1 car",  # small counts
        "claim SYN-CLM-2026-0001",  # an identifier
        "What is a mutual fund?",
        "",
    ],
)
def test_not_amounts(text: str) -> None:
    assert parse_amounts(text) == []


def test_spans_point_at_the_users_own_words() -> None:
    text = "Papa ICU mein hai, deposit ₹80,000 aur 1.2 lakh baad mein"
    first, second = parse_amounts(text)
    assert text[first.start : first.end] == first.raw == "₹80,000"
    assert text[second.start : second.end] == second.raw == "1.2 lakh"
    assert first.explicit and second.explicit


def test_spans_hold_for_devanagari_digits() -> None:
    text = "बिल २५०० रुपये है"
    [mention] = parse_amounts(text)
    assert text[mention.start : mention.end] == mention.raw == "२५०० रुपये"
    assert ascii_digits("०१२३४५६७८९") == "0123456789"


def test_amounts_are_exact_decimals() -> None:
    [mention] = parse_amounts("1.15 lakh")
    assert isinstance(mention.value, Decimal)
    assert mention.value == Decimal("115000.00")
    assert not parse_amounts("80000")[0].explicit
