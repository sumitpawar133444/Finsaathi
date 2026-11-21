"""What an LLM's answer to a general question may contain (AGENTS rules 1 and 2).

An answer is rejected when it
- has any number (digits, in any script) or amount that is not in the user's own message or the case facts;
- writes a rupee sign or a percentage at all (the LLM gives no amounts or rates);
- links anywhere (no product pages);
- is empty or longer than a short chat reply.
A rejected answer is replaced by a safe template; the LLM never does money maths.

The securities filter (`find_securities`, C0, config/coach/policy.yaml) applies to every LLM text a user sees: an
answer that names a security, fund, scheme, ticker or ISIN, tells the user to buy or sell, or times the market is
replaced by the educational template.

An LLM rephrasing of facts Saathi composed (the monthly review, C9) goes through `check_rephrased`: the same
securities filter, and no number that is not in the facts.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any, Final

from core.assistant.amounts import ascii_digits, parse_amounts
from core.config import REPO_ROOT
from core.rules import load_rule_file

COACH_DIR: Final = REPO_ROOT / "config" / "coach"
POLICY_SOURCE: Final = "config/coach/policy.yaml"

MAX_ANSWER_CHARS: Final = 900
MAX_REPHRASED_CHARS: Final = 2400
_NUMBER: Final = re.compile(r"\d+(?:[.,]\d+)*")
_MONEY_SIGNS: Final = re.compile(r"[₹%]|\bper\s*cent\b|\bpercent\b|प्रतिशत|टक्के", re.IGNORECASE)
_LINK: Final = re.compile(r"https?://|\bwww\.", re.IGNORECASE)


def numbers_in(text: str) -> set[Decimal]:
    """Every digit run ("2,450", "3.5", "2028") plus every amount it spells with a unit ("2 lakh" -> 200000)."""
    found: set[Decimal] = set()
    for run in _NUMBER.findall(ascii_digits(text)):
        try:
            found.add(Decimal(run.replace(",", "")))
        except InvalidOperation:
            continue
    found.update(mention.value for mention in parse_amounts(text))
    return found


def check_general_answer(answer: str, *, user_text: str, facts: Sequence[dict[str, Any]] = ()) -> list[str]:
    problems = []
    if not answer.strip():
        problems.append("empty answer")
    if len(answer) > MAX_ANSWER_CHARS:
        problems.append(f"answer longer than {MAX_ANSWER_CHARS} characters")
    allowed = numbers_in(user_text) | numbers_in(json.dumps([fact.get("value") for fact in facts], default=str))
    stray = sorted(numbers_in(answer) - allowed)
    if stray:
        problems.append(f"numbers not in the user's message or facts: {[str(n) for n in stray]}")
    if _MONEY_SIGNS.search(answer):
        problems.append("writes a rupee amount or a percentage")
    if _LINK.search(answer):
        problems.append("contains a link")
    return problems


def check_rephrased(
    answer: str, *, facts: Sequence[dict[str, Any]], composed: str, max_chars: int = MAX_REPHRASED_CHARS
) -> list[str]:
    """An LLM rephrasing of text Saathi composed from facts (the monthly review, C9). Amounts and percentages may
    appear, but only numbers that are in the facts or the composed text; no links, and no named security."""
    problems = []
    if not answer.strip():
        problems.append("empty answer")
    if len(answer) > max_chars:
        problems.append(f"answer longer than {max_chars} characters")
    allowed = numbers_in(composed) | numbers_in(json.dumps([fact.get("value") for fact in facts], default=str))
    stray = sorted(numbers_in(answer) - allowed)
    if stray:
        problems.append(f"numbers not in the facts: {[str(n) for n in stray]}")
    if _LINK.search(answer):
        problems.append("contains a link")
    problems += find_securities(answer)
    return problems


@lru_cache
def coach_disclosure() -> dict[str, str]:
    """The disclosure shown with reviews, planner results and investment answers (config/coach/policy.yaml)."""
    given = load_rule_file("policy", COACH_DIR).get("disclosure") or {}
    texts = {language: str(given.get(language) or "").strip() for language in ("en", "hi", "mr")}
    if not all(texts.values()):
        raise ValueError("policy.yaml: disclosure needs text in en, hi and mr")
    return texts


# --- securities filter (C0) -----------------------------------------------------------------------------------

_ISIN: Final = re.compile(r"\bIN[A-Z0-9]{9}[0-9]\b")
_EXCHANGE_TICKER: Final = re.compile(
    r"\b(?:NSE|BSE)\s*[:\-]\s*[A-Z][A-Z0-9&\-]{1,15}\b|\b[A-Z][A-Z0-9&]{1,15}\.(?:NS|BO)\b"
)
_NAMED_PRODUCT: Final = re.compile(r"((?:[A-Z][\w&'.\-]*\s+){1,6})(?:Funds?|Schemes?|ETFs?|FoF)\b")
_SENTENCES: Final = re.compile(r"[.!?\n।]+")
_SENTENCE_START: Final = re.compile(r"(?:^|[.!?\n।]\s*)$")
_DEVANAGARI: Final = re.compile(r"[\u0900-\u097F]")


def _word(term: str) -> re.Pattern[str]:
    words = [re.escape(part) for part in term.split()]
    return re.compile(r"(?<![\w&])" + r"\s+".join(words) + r"(?![\w&])", re.IGNORECASE)


@dataclass(frozen=True)
class _Terms:
    latin: tuple[re.Pattern[str], ...]
    devanagari: tuple[str, ...]

    def first(self, text: str) -> str | None:
        for pattern in self.latin:
            if found := pattern.search(text):
                return found.group(0)
        return next((term for term in self.devanagari if term in text), None)


def _terms(values: Sequence[str]) -> _Terms:
    terms = [str(value).strip() for value in values if str(value).strip()]
    return _Terms(
        tuple(_word(term) for term in terms if not _DEVANAGARI.search(term)),
        tuple(term for term in terms if _DEVANAGARI.search(term)),
    )


@dataclass(frozen=True)
class SecuritiesPolicy:
    issuers: _Terms
    investment_words: _Terms
    tickers: tuple[re.Pattern[str], ...]
    product_phrases: _Terms
    generic_words: frozenset[str]
    neutral_phrases: tuple[re.Pattern[str], ...]
    advice: tuple[re.Pattern[str], ...]
    timing: tuple[re.Pattern[str], ...]
    asset_classes: tuple[str, ...]


def parse_policy(data: dict[str, Any]) -> SecuritiesPolicy:
    rules = data["securities_filter"]

    def both(key: str) -> list[str]:
        return [*rules[key].get("latin", []), *rules[key].get("devanagari", [])]

    def regexes(key: str) -> tuple[re.Pattern[str], ...]:
        return tuple(re.compile(str(p), re.IGNORECASE) for p in rules[key])

    neutral = sorted((str(p) for p in rules["neutral_phrases"]), key=len, reverse=True)
    return SecuritiesPolicy(
        issuers=_terms(both("issuers")),
        investment_words=_terms(both("investment_words")),
        tickers=tuple(re.compile(r"(?<![\w&])" + re.escape(str(t)) + r"(?![\w&])") for t in rules["tickers"]),
        product_phrases=_terms(rules["product_phrases"]),
        generic_words=frozenset(str(word).lower() for word in rules["generic_name_words"]),
        neutral_phrases=tuple(
            re.compile(re.escape(p), re.IGNORECASE) if _DEVANAGARI.search(p) else _word(p) for p in neutral
        ),
        advice=regexes("advice_patterns"),
        timing=regexes("timing_patterns"),
        asset_classes=tuple(str(a) for a in data["asset_classes"]),
    )


@lru_cache
def securities_policy() -> SecuritiesPolicy:
    return parse_policy(load_rule_file("policy", COACH_DIR))


def _neutralise(text: str, policy: SecuritiesPolicy) -> str:
    for pattern in policy.neutral_phrases:
        text = pattern.sub(" ", text)
    return text


def _named_products(text: str, policy: SecuritiesPolicy) -> list[str]:
    found = []
    for match in _NAMED_PRODUCT.finditer(text):
        words = match.group(1).split()
        if _SENTENCE_START.search(text[: match.start()]):
            words = words[1:]  # the first word of a sentence is capitalised anyway
        if any(word.lower().strip(".,'&-") not in policy.generic_words for word in words):
            found.append(match.group(0).strip())
    return found


def find_securities(text: str, policy: SecuritiesPolicy | None = None) -> list[str]:
    """Why `text` breaks the coach scope policy: named securities, ISINs, tickers, buy/sell calls, market timing.
    Empty when it is fine to show."""
    rules = policy or securities_policy()
    problems: list[str] = []
    for isin in _ISIN.findall(text):
        problems.append(f"names an ISIN: {isin}")
    for ticker in _EXCHANGE_TICKER.findall(text):
        problems.append(f"names a ticker: {ticker}")
    for pattern in rules.tickers:
        if found := pattern.search(text):
            problems.append(f"names a ticker: {found.group(0)}")
    if phrase := rules.product_phrases.first(text):
        problems.append(f"names a scheme option: {phrase}")
    neutral = _neutralise(text, rules)
    for name in _named_products(neutral, rules):
        problems.append(f"names a fund or scheme: {name}")
    for sentence in _SENTENCES.split(neutral):
        issuer = rules.issuers.first(sentence)
        word = rules.investment_words.first(sentence) if issuer else None
        if issuer and word:
            problems.append(f"names an issuer with an investment product: {issuer} ({word})")
    for pattern in rules.advice:
        if found := pattern.search(neutral):
            problems.append(f"tells the user to trade: {found.group(0).strip()}")
    for pattern in rules.timing:
        if found := pattern.search(neutral):
            problems.append(f"times the market: {found.group(0).strip()}")
    return problems
