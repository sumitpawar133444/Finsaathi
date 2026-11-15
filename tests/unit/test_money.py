from __future__ import annotations

from decimal import Decimal

import pytest

from core.money import format_inr, ordinal


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (Decimal("0"), "₹0"),
        (Decimal("999"), "₹999"),
        (Decimal("4400"), "₹4,400"),
        (Decimal("110000"), "₹1,10,000"),
        (Decimal("1234567.5"), "₹12,34,567.50"),
        (Decimal("-4400.00"), "-₹4,400"),
        (14200, "₹14,200"),
    ],
)
def test_indian_grouping(amount: Decimal | int, text: str) -> None:
    assert format_inr(amount) == text


@pytest.mark.parametrize(
    ("day", "text"),
    [
        (1, "1st"),
        (2, "2nd"),
        (3, "3rd"),
        (5, "5th"),
        (11, "11th"),
        (12, "12th"),
        (13, "13th"),
        (21, "21st"),
        (22, "22nd"),
        (31, "31st"),
    ],
)
def test_ordinals(day: int, text: str) -> None:
    assert ordinal(day) == text
