"""What-if changes written in chat (FinSaathi Coach C7): "what if I cut dining out by 30%", "what if my rent goes up
by 5000 from April", "what if I get a 10% raise", in English, Hinglish, Hindi and Marathi.

Parsing only, no money maths (core/decision/scenarios.py does that): rupee amounts come from core/assistant/amounts.py,
percentages from `parse_pct` here, and the words for categories, rent, EMIs, income and up or down from
config/rules/plan.yaml (`assistant`). The result is one scenario in the shape POST /plan/simulate takes, with where
each value was written, or what is missing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final

from core.assistant.amounts import parse_amounts
from core.assistant.intents import is_devanagari, normalise
from core.rules import RuleFileError, load_rule_file

LATIN: Final = ("en", "hinglish")
_PCT: Final = re.compile(
    r"(?<![\d.])(\d{1,3}(?:\.\d{1,2})?)\s*(?:%|percent\b|per\s*cent\b|pratishat\b|प्रतिशत|टक्के)", re.IGNORECASE
)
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
_MONTH_WORD: Final = (
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_FROM_LATIN: Final = re.compile(
    rf"\b(?:from|starting|after)\s+{_MONTH_WORD}\b(?:\s+(20\d{{2}}))?|\b{_MONTH_WORD}(?:\s+(20\d{{2}}))?\s+se\b",
    re.IGNORECASE,
)
_DEV_NAMES: Final = "|".join(normalise(name) for names in _DEVANAGARI_MONTHS for name in names)
_FROM_DEVANAGARI: Final = re.compile(rf"({_DEV_NAMES})\s*(20\d{{2}})?\s*(?:से|पासून)")
_TO_BEFORE: Final = re.compile(r"\b(?:to|upto|up\s+to)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class PctMention:
    value: Decimal
    raw: str
    start: int
    end: int


def parse_pct(text: str) -> list[PctMention]:
    """Every percentage in `text` ("30%", "30 percent", "३० प्रतिशत", "10 टक्के"), in order."""
    return [PctMention(Decimal(m.group(1)), m.group(0), m.start(), m.end()) for m in _PCT.finditer(normalise(text))]


@dataclass(frozen=True)
class _Words:
    latin: tuple[re.Pattern[str], ...]
    devanagari: tuple[str, ...]

    def first(self, text: str) -> int | None:
        """Where the first word is found, or None."""
        found = [m.start() for p in self.latin if (m := p.search(text))]
        found += [i for term in self.devanagari if (i := text.find(term)) >= 0]
        return min(found) if found else None


def _words(where: str, lists: Any) -> _Words:
    if not isinstance(lists, dict) or not lists:
        raise RuleFileError(f"plan.yaml: assistant.{where} must map languages to word lists")
    latin, devanagari = [], []
    for language, words in lists.items():
        for raw in words or []:
            word = normalise(str(raw)).strip()
            if (language in LATIN) == is_devanagari(word):
                raise RuleFileError(f"plan.yaml: assistant.{where}/{language} {word!r} is in the wrong script")
            if language in LATIN:
                parts = [re.escape(part) for part in word.split()]
                latin.append(re.compile(r"(?<!\w)" + r"\s+".join(parts) + r"(?!\w)", re.IGNORECASE))
            else:
                devanagari.append(word)
    return _Words(tuple(latin), tuple(devanagari))


@dataclass(frozen=True)
class ScenarioWords:
    spending: dict[str, _Words]
    rent: _Words
    emi: _Words
    income: _Words
    up: _Words
    down: _Words


def parse_words(data: dict[str, Any]) -> ScenarioWords:
    try:
        words = data["assistant"]
        return ScenarioWords(
            spending={str(k): _words(f"spending_words.{k}", v) for k, v in words["spending_words"].items()},
            rent=_words("rent_words", words["rent_words"]),
            emi=_words("emi_words", words["emi_words"]),
            income=_words("income_words", words["income_words"]),
            up=_words("up_words", words["up_words"]),
            down=_words("down_words", words["down_words"]),
        )
    except KeyError as error:
        raise RuleFileError(f"plan.yaml: assistant needs {error}") from None


@lru_cache
def scenario_words() -> ScenarioWords:
    return parse_words(load_rule_file("plan"))


@dataclass(frozen=True)
class ScenarioDraft:
    """One scenario (POST /plan/simulate's shape) or what is missing, with where each value was written."""

    scenario: dict[str, Any] | None
    subject: str | None
    direction: str | None
    missing: tuple[str, ...] = ()
    mentions: list[dict[str, Any]] = field(default_factory=list)


def _from_month(normal: str, today: date) -> tuple[str, str] | None:
    """'from April', 'April se', 'अप्रैल से', 'एप्रिलपासून' as YYYY-MM: the year given, else the next such month."""
    month: int | None = None
    year: str | None = None
    raw = ""
    if found := _FROM_LATIN.search(normal):
        word, given = (found.group(1), found.group(2)) if found.group(1) else (found.group(3), found.group(4))
        month, year, raw = _MONTHS.index(word[:3].lower()) + 1, given, found.group(0)
    elif found := _FROM_DEVANAGARI.search(normal):
        name = found.group(1)
        month = next(i for i, names in enumerate(_DEVANAGARI_MONTHS, 1) if name in {normalise(n) for n in names})
        year, raw = found.group(2), found.group(0)
    if month is None:
        return None
    next_year = today.year if month >= today.month else today.year + 1
    chosen = int(year) if year is not None else next_year
    if (chosen, month) < (today.year, today.month):
        return None
    return f"{chosen:04d}-{month:02d}", raw.strip()


def _direction(normal: str, words: ScenarioWords) -> str | None:
    up, down = words.up.first(normal), words.down.first(normal)
    if up is None and down is None:
        return None
    if down is None:
        return "up"
    if up is None:
        return "down"
    return "up" if up < down else "down"


def _subject(normal: str, words: ScenarioWords) -> tuple[str, str | None] | None:
    """('rent' | 'emi' | 'category' | 'income', category)."""
    if words.rent.first(normal) is not None:
        return "rent", "rent"
    if words.emi.first(normal) is not None:
        return "emi", "emi"
    hits = [(at, name) for name, terms in words.spending.items() if (at := terms.first(normal)) is not None]
    if hits:
        return "category", min(hits)[1]
    if words.income.first(normal) is not None:
        return "income", None
    return None


def parse_scenario(text: str, today: date, words: ScenarioWords | None = None) -> ScenarioDraft:
    config = words or scenario_words()
    normal = normalise(text)
    subject = _subject(normal, config)
    direction = _direction(normal, config)
    pcts = parse_pct(text)
    amounts = parse_amounts(text)
    mentions: list[dict[str, Any]] = []
    if subject is None:
        return ScenarioDraft(None, None, direction, ("what",))
    kind, category = subject
    if direction is None:
        return ScenarioDraft(None, kind, None, ("direction",))
    sign = Decimal(1) if direction == "up" else Decimal(-1)
    scenario: dict[str, Any]
    if pcts:
        pct = pcts[0]
        mentions.append({"field": "pct", "value": str(pct.value), "raw": pct.raw, "start": pct.start, "end": pct.end})
        value = sign * pct.value
        if kind == "category":
            scenario = {"type": "category_change", "category": category, "pct": str(value)}
        elif kind == "income":
            scenario = {"type": "income_change", "pct": str(value)}
        else:
            scenario = {"type": "fixed_cost_change", "category": category, "pct": str(value)}
    elif amounts and kind != "category":
        amount = max(amounts, key=lambda a: a.value)
        mentions.append(
            {"field": "amount", "value": str(amount.value), "raw": amount.raw, "start": amount.start, "end": amount.end}
        )
        new = bool(_TO_BEFORE.search(normalise(text[: amount.start])))
        key, value = ("amount", amount.value) if new else ("delta", sign * amount.value)
        if kind == "income":
            scenario = {"type": "income_change", key: str(value)}
        else:
            scenario = {"type": "fixed_cost_change", "category": category, key: str(value)}
    else:
        return ScenarioDraft(None, kind, direction, ("pct",) if kind == "category" else ("amount",))
    found = _from_month(normal, today)
    if found is not None:
        scenario["from_month"] = found[0]
        mentions.append({"field": "from_month", "value": found[0], "raw": found[1], "start": None, "end": None})
    return ScenarioDraft(scenario, kind, direction, (), mentions)
