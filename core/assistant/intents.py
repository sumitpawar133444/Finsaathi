"""Which journey a chat message is about: deterministic keyword routing from config/rules/intents.yaml.

Latin terms (English, Hinglish) match whole words, case-insensitive; Devanagari terms (Hindi, Marathi) match as
substrings. Weak terms (a purchase item on its own) count at the intent's lower `weak_priority`. The highest priority
wins, ties go to the intent listed first, and `general` is the fallback.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache
from typing import Any, Final

from core.assistant.amounts import ascii_digits
from core.rules import RuleFileError, load_rule_file


class Intent(StrEnum):
    HOSPITAL = "hospital"
    SCAM = "scam"
    REFUND = "refund"
    APPEAL = "appeal"
    CASHLESS = "cashless"
    EMI = "emi"
    CASHFLOW = "cashflow"
    READINESS = "readiness"
    AFFORD = "afford"
    LOAN = "loan"
    WHAT_IF = "what_if"
    NET_WORTH = "net_worth"
    CREDIT = "credit"
    INVESTMENT_ADVICE = "investment_advice"
    SUBSCRIPTIONS = "subscriptions"
    SCENARIO = "scenario"
    GOAL = "goal"
    PROTECTION = "protection"
    SPECIALIST = "specialist"
    GREETING = "greeting"
    GENERAL = "general"


INTENT_NAMES: Final = tuple(intent.value for intent in Intent)
# Intents that collect details over several messages (conversation.slots).
SLOT_INTENTS: Final = frozenset({Intent.AFFORD, Intent.LOAN, Intent.GOAL, Intent.WHAT_IF})
LANGUAGES: Final = ("en", "hinglish", "hi", "mr")
_LATIN_LANGUAGES: Final = frozenset({"en", "hinglish"})
_DEVANAGARI: Final = re.compile(r"[\u0900-\u097F]")


def normalise(text: str) -> str:
    """NFC (so nukta letters compare equal however they were typed), ASCII digits and straight apostrophes."""
    return ascii_digits(unicodedata.normalize("NFC", text)).replace("\u2019", "'").replace("`", "'")


def is_devanagari(text: str) -> bool:
    return bool(_DEVANAGARI.search(text))


@dataclass(frozen=True)
class _Terms:
    latin: tuple[re.Pattern[str], ...]
    devanagari: tuple[str, ...]

    def first_hit(self, text: str) -> str | None:
        for pattern in self.latin:
            if found := pattern.search(text):
                return found.group(0)
        return next((term for term in self.devanagari if term in text), None)


@dataclass(frozen=True)
class IntentRule:
    intent: Intent
    priority: int
    strong: _Terms
    weak: _Terms
    weak_priority: int


@dataclass(frozen=True)
class IntentMatch:
    intent: Intent
    priority: int
    # False when only a weak term matched ("car" without "buy").
    strong: bool
    term: str | None


GENERAL_MATCH: Final = IntentMatch(Intent.GENERAL, 0, False, None)


def _latin(term: str) -> re.Pattern[str]:
    words = [re.escape(word) for word in term.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)", re.IGNORECASE)


def _terms(name: str, lists: Any, *, require_all: bool) -> _Terms:
    if lists is None:
        return _Terms((), ())
    if not isinstance(lists, dict):
        raise RuleFileError(f"intents.yaml: {name} keywords must map a language to a list")
    unknown = set(lists) - set(LANGUAGES)
    if unknown:
        raise RuleFileError(f"intents.yaml: {name} has keywords for unknown languages {sorted(unknown)}")
    if require_all and (missing := [lang for lang in LANGUAGES if not lists.get(lang)]):
        raise RuleFileError(f"intents.yaml: {name} needs keywords in {missing}")
    latin: list[re.Pattern[str]] = []
    devanagari: list[str] = []
    for language, terms in lists.items():
        for raw in terms or []:
            term = normalise(str(raw)).strip()
            if not term:
                raise RuleFileError(f"intents.yaml: {name}/{language} has an empty keyword")
            if (language in _LATIN_LANGUAGES) == is_devanagari(term):
                raise RuleFileError(f"intents.yaml: {name}/{language} keyword {term!r} is in the wrong script")
            if language in _LATIN_LANGUAGES:
                latin.append(_latin(term))
            else:
                devanagari.append(term)
    return _Terms(tuple(latin), tuple(devanagari))


def parse_rules(data: dict[str, Any]) -> tuple[IntentRule, ...]:
    entries = data.get("intents")
    if not isinstance(entries, list):
        raise RuleFileError("intents.yaml needs an `intents` list")
    names = [str(entry.get("name")) for entry in entries]
    if sorted(names) != sorted(INTENT_NAMES):
        raise RuleFileError(f"intents.yaml must list each of {list(INTENT_NAMES)} once, got {names}")
    rules = []
    for entry in entries:
        intent = Intent(entry["name"])
        priority = int(entry["priority"])
        fallback = intent is Intent.GENERAL
        strong = _terms(intent, entry.get("keywords"), require_all=not fallback)
        patterns = []
        for pattern in entry.get("patterns") or []:
            try:
                patterns.append(re.compile(str(pattern), re.IGNORECASE))
            except re.error as error:
                raise RuleFileError(f"intents.yaml: {intent} pattern {pattern!r}: {error}") from None
        strong = _Terms((*strong.latin, *patterns), strong.devanagari)
        weak = _terms(intent, entry.get("weak"), require_all=False)
        weak_priority = int(entry.get("weak_priority", 0))
        if fallback and (strong.latin or strong.devanagari or weak.latin or weak.devanagari):
            raise RuleFileError("intents.yaml: general is the fallback and takes no keywords")
        if (weak.latin or weak.devanagari) and not 0 < weak_priority < priority:
            raise RuleFileError(f"intents.yaml: {intent} weak_priority must be between 0 and its priority")
        rules.append(IntentRule(intent, priority, strong, weak, weak_priority))
    return tuple(rules)


@lru_cache
def intent_rules() -> tuple[IntentRule, ...]:
    return parse_rules(load_rule_file("intents"))


def match(text: str, rules: tuple[IntentRule, ...] | None = None) -> IntentMatch:
    """The winning intent for `text`, with the priority it won at."""
    normal = normalise(text)
    best: IntentMatch | None = None
    for rule in rules or intent_rules():
        if term := rule.strong.first_hit(normal):
            found = IntentMatch(rule.intent, rule.priority, True, term)
        elif term := rule.weak.first_hit(normal):
            found = IntentMatch(rule.intent, rule.weak_priority, False, term)
        else:
            continue
        if best is None or found.priority > best.priority:
            best = found
    return best or GENERAL_MATCH


def classify(text: str) -> Intent:
    return match(text).intent
