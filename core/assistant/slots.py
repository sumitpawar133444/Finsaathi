"""Details an afford or goal question collects: what (item) and by when (target month). Amounts come from
core/assistant/amounts.py. Parsing only: no money maths here (affordability is M11, goals are M10)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Final

from core.assistant.intents import normalise

_MONTHS: Final = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_DEVANAGARI_MONTHS: Final = (
    ("जनवरी", "जानेवारी"),
    ("फ़रवरी", "फरवरी", "फेब्रुवारी"),
    ("मार्च",),
    ("अप्रैल", "एप्रिल"),
    ("मई", "मे"),
    ("जून",),
    ("जुलाई", "जुलै"),
    ("अगस्त", "ऑगस्ट"),
    ("सितंबर", "सितम्बर", "सप्टेंबर"),
    ("अक्टूबर", "ऑक्टोबर"),
    ("नवंबर", "नवम्बर", "नोव्हेंबर"),
    ("दिसंबर", "दिसम्बर", "डिसेंबर"),
)
_MONTH_YEAR: Final = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?,?\s+(20\d{2})\b",
    re.IGNORECASE,
)
_DEVANAGARI_MONTH_YEAR: Final = re.compile(
    "(" + "|".join(normalise(name) for names in _DEVANAGARI_MONTHS for name in names) + r")\s*,?\s*(20\d{2})"
)
_BY_YEAR: Final = re.compile(r"\b(?:by|in|till|until|before|tak)\s+(?:the\s+end\s+of\s+)?(20\d{2})\b", re.IGNORECASE)
_YEAR_BY: Final = re.compile(r"(20\d{2})\s*(?:तक|पर्यंत|पर्यन्त|में|मध्ये)")
_WITHIN: Final = re.compile(
    r"\b(?:in|within|over|next|agle)\s+(\d{1,2})\s+(years?|yrs?|months?|saal|mahine|mahino)\b", re.IGNORECASE
)
_DEVANAGARI_WITHIN: Final = re.compile(r"(\d{1,2})\s*(साल|वर्ष|वर्षां|महीने|महिन्यां|महिन्या)")
_BARE_YEAR: Final = re.compile(r"(?<!\d)(20\d{2})(?!\d)")

_ITEMS: Final = re.compile(
    r"\b(iphone(?:\s*\d+(?:\s*pro(?:\s*max)?)?)?|smartphone|phone|mobile|laptop|macbook|television|tv|fridge|"
    r"refrigerator|washing machine|air conditioner|ac|car|bike|scooter|scooty|motorcycle|house|home|flat|apartment|"
    r"watch|camera|sofa|furniture|gold|jewellery|jewelry|trip|vacation|holiday|wedding|course|tablet|ipad|"
    r"console|playstation|xbox)\b",
    re.IGNORECASE,
)
_DEVANAGARI_ITEMS: Final = re.compile(
    normalise(
        r"(?<![\u0900-\u097F])(कार|गाड़ी|गाडी|बाइक|स्कूटर|फोन|मोबाइल|मोबाईल|लैपटॉप|घर|फ्लैट|फ्रिज|टीवी|सोना|शादी|लग्न)"
        r"(?![\u0900-\u097F])"
    )
)


_DELAY_DAYS: Final = re.compile(r"(?<!\d)(\d{1,3})\s*-?\s*(?:days?\b|din\b|dino\b|dinon\b|दिन|दिवस)", re.IGNORECASE)
_BARE_COUNT: Final = re.compile(r"^\s*(\d{1,3})\s*[.!]?\s*$")


@dataclass(frozen=True)
class DelayDays:
    """How many days late the user said the salary is ("by 5 days", "6 din", "10 दिन"), with where it was."""

    days: int
    raw: str
    start: int
    end: int


def parse_delay_days(text: str, *, bare: bool = False) -> DelayDays | None:
    """A count of days in the message. With `bare` (Saathi has just asked "how many days?"), a number alone too."""
    normal = normalise(text)
    match = _DELAY_DAYS.search(normal) or (_BARE_COUNT.match(normal) if bare else None)
    if match is None:
        return None
    return DelayDays(int(match.group(1)), match.group(0).strip(), match.start(), match.end())


@dataclass(frozen=True)
class TargetMonth:
    year: int
    month: int
    raw: str
    # True when the user named the month or year; False when it was counted from today ("in 3 years").
    explicit: bool

    @property
    def iso(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"


def purchase_item(text: str) -> str | None:
    """The thing being bought or saved for, as the user wrote it ("car", "iPhone 15 Pro", "कार")."""
    normal = normalise(text)
    if found := _ITEMS.search(normal):
        word = " ".join(found.group(0).split())
        lowered = word.lower()
        if lowered.startswith("iphone"):
            return "iPhone" + word[len("iphone") :]
        if lowered in ("tv", "ac"):
            return word.upper()
        return lowered
    if found := _DEVANAGARI_ITEMS.search(normal):
        return found.group(1)
    return None


def _add_months(today: date, months: int) -> tuple[int, int]:
    index = today.year * 12 + today.month - 1 + months
    return index // 12, index % 12 + 1


def parse_target_month(text: str, today: date, *, bare_year: bool = False) -> TargetMonth | None:
    """'by December 2028' -> 2028-12; 'by 2028' -> 2028-12; 'in 3 years' -> today + 36 months. With `bare_year`
    (Saathi has just asked "by when?"), a year on its own counts too. Past months are ignored."""
    normal = normalise(text)
    found: TargetMonth | None = None
    if match := _MONTH_YEAR.search(normal):
        found = TargetMonth(int(match.group(2)), _MONTHS.index(match.group(1)[:3].lower()) + 1, match.group(0), True)
    elif match := _DEVANAGARI_MONTH_YEAR.search(normal):
        month = next(
            i for i, names in enumerate(_DEVANAGARI_MONTHS, 1) if match.group(1) in {normalise(n) for n in names}
        )
        found = TargetMonth(int(match.group(2)), month, match.group(0), True)
    elif match := _BY_YEAR.search(normal) or _YEAR_BY.search(normal):
        found = TargetMonth(int(match.group(1)), 12, match.group(0), True)
    elif match := _WITHIN.search(normal) or _DEVANAGARI_WITHIN.search(normal):
        count, unit = int(match.group(1)), match.group(2).lower()
        months = count * 12 if unit.startswith(("y", "saal", "साल", "वर्ष")) else count
        if months > 0:
            year, month = _add_months(today, months)
            found = TargetMonth(year, month, match.group(0), False)
    elif bare_year and (match := _BARE_YEAR.search(normal)):
        found = TargetMonth(int(match.group(1)), 12, match.group(0), True)
    if found is None or (found.year, found.month) < (today.year, today.month):
        return None
    return found
