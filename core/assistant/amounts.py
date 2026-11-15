"""Rupee amounts written by the user, read deterministically (AGENTS rule 1): nothing is inferred or invented.

Reads plain numbers ("80000"), Indian or Western digit grouping ("1,20,000", "120,000"), currency markers before
or after ("₹", "Rs.", "INR", "rupees", "रुपये"), units ("60k", "5 thousand", "5 hazaar", "1.2 lakh", "15L",
"3 lac", "2 crore", "2.5cr", "लाख", "हज़ार", "करोड़") and Devanagari digits ("२५००").

A bare number is not an amount when it looks like something else: a year (2028), a day ("5th", "5 Dec"),
a duration ("12 months", "3 saal"), a time ("10:30"), a percentage, a phone number (10+ digits), or a small count
("2 kids") below ₹100. Spans index the text exactly as given.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Final

_DEVANAGARI_DIGITS: Final = str.maketrans("०१२३४५६७८९", "0123456789")

# Nukta letters may arrive precomposed (ज़ U+095B, ड़ U+095C) or as letter + nukta (U+093C).
_HAZAR = "हज(?:\u093c)?ार|ह\u095bार"
_CRORE_DEV = "करोड(?:\u093c)?|करो\u095c"

_UNITS: Final = (
    (re.compile(rf"^(?:crores?|cr|{_CRORE_DEV})$", re.IGNORECASE), Decimal(10_000_000)),
    (re.compile(r"^(?:lakhs?|lacs?|l|लाख)$", re.IGNORECASE), Decimal(100_000)),
    (re.compile(rf"^(?:k|thousand|hazaa?r|{_HAZAR})$", re.IGNORECASE), Decimal(1_000)),
)

_AMOUNT: Final = re.compile(
    r"(?P<currency>₹|\brs\.?(?![a-z])|\binr(?![a-z])|\brupees?(?![a-z]))?\s*"
    # Start at the beginning of a digit run, not inside an identifier (SYN-2026, 12/05) or a decimal.
    r"(?<![\d,])(?<!\d\.)(?<![A-QT-Za-qt-z_\-/])"
    r"(?P<number>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    rf"(?:\s*(?P<unit>crores?\b|cr\b|lakhs?\b|lacs?\b|l\b|k\b|thousand\b|hazaa?r\b|{_HAZAR}|लाख|{_CRORE_DEV}))?"
    r"(?:\s*(?P<suffix>rupees?\b|rs\b\.?|₹|रुपये|रुपए))?",
    re.IGNORECASE,
)

_MONTH: Final = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_MONTH_BEFORE: Final = re.compile(rf"\b{_MONTH}\.?,?\s*$", re.IGNORECASE)
_MONTH_AFTER: Final = re.compile(rf"^\s*{_MONTH}\b", re.IGNORECASE)
_PERCENT: Final = re.compile(r"^\s*(?:%|percent\b|per\s*cent\b|प्रतिशत|टक्के)", re.IGNORECASE)
_ORDINAL: Final = re.compile(r"^\s*(?:st|nd|rd|th)\b", re.IGNORECASE)
_DURATION: Final = re.compile(
    r"^\s*(?:days?|months?|years?|yrs?|weeks?|hours?|hrs?|mins?|minutes?|am|pm|times?|din|mahine|mahina|saal|"
    r"people|kids|children|members?)\b|^\s*:\d|^\s*(?:दिन|महीने|साल|वर्ष)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AmountMention:
    value: Decimal
    start: int
    end: int
    raw: str
    # Written with a currency sign or a unit ("₹500", "5k"), not just a bare number.
    explicit: bool


def ascii_digits(text: str) -> str:
    """Devanagari digits to ASCII, one character for one, so spans stay valid."""
    return text.translate(_DEVANAGARI_DIGITS)


def _multiplier(unit: str | None) -> Decimal:
    if not unit:
        return Decimal(1)
    for pattern, multiplier in _UNITS:
        if pattern.match(unit.strip()):
            return multiplier
    return Decimal(1)


def parse_amounts(text: str) -> list[AmountMention]:
    """Every rupee amount in `text`, in order of appearance."""
    normal = ascii_digits(text)
    found: list[AmountMention] = []
    for match in _AMOUNT.finditer(normal):
        number, unit = match.group("number"), match.group("unit")
        explicit = bool(match.group("currency") or unit or match.group("suffix"))
        after = normal[match.end("number") : match.end("number") + 16]
        if _PERCENT.match(after):
            continue
        if not unit and (_ORDINAL.match(after) or _DURATION.match(after)):
            continue
        digits = number.replace(",", "")
        if not explicit:
            whole = digits.split(".")[0]
            if len(whole) == 4 and 1900 <= int(whole) <= 2100:
                continue  # a year
            if len(whole) >= 10:
                continue  # a phone or account number
            before = normal[max(0, match.start("number") - 12) : match.start("number")]
            if _MONTH_BEFORE.search(before) or _MONTH_AFTER.match(after):
                continue  # a date: "Dec 5", "5 December"
        try:
            value = (Decimal(digits) * _multiplier(unit)).quantize(Decimal("0.01"))
        except InvalidOperation:
            continue
        if value <= 0 or (not explicit and value < 100):
            continue
        start = match.start("currency") if match.group("currency") else match.start("number")
        end = match.end()
        found.append(AmountMention(value=value, start=start, end=end, raw=text[start:end], explicit=explicit))
    return found
