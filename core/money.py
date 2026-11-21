"""Rupee and date formatting for user-facing text. Formatting only: never used to compute amounts."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal


def format_inr(amount: Decimal | int) -> str:
    """₹ with Indian digit grouping: ₹4,400, ₹1,10,000, ₹12,34,567.50 (paise only when present)."""
    value = Decimal(amount)
    sign = "-" if value < 0 else ""
    value = abs(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, paise = divmod(value, 1)
    digits = str(int(whole))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    cents = f".{int(paise * 100):02d}" if paise else ""
    return f"{sign}₹{digits}{cents}"


def format_short(amount: Decimal | int) -> str:
    """Compact spoken form: ₹30K, ₹1.3 lakh, ₹2 crore."""
    value = Decimal(amount)
    if value >= 10_000_000:
        return f"₹{_trim(value / 10_000_000)} crore"
    if value >= 100_000:
        return f"₹{_trim(value / 100_000)} lakh"
    if value >= 1_000:
        return f"₹{_trim(value / 1_000)}K"
    return format_inr(value)


def _trim(value: Decimal) -> str:
    text = f"{value.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP):f}"
    return text[:-2] if text.endswith(".0") else text


def ordinal(day: int) -> str:
    suffix = "th" if 11 <= day % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def format_day(value: date) -> str:
    """5 Dec 2026"""
    return f"{value.day} {value:%b %Y}"
