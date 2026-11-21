"""What kind of goal a chat message is about (config/rules/goal_types.yaml), and whether it asks about saved goals
(the `goal_summary` phrases in config/rules/intents.yaml). Deterministic word matching, no LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Final

from core.assistant.intents import LANGUAGES, is_devanagari, normalise
from core.decision.goals import GOAL_TYPES
from core.rules import RuleFileError, load_rule_file

FALLBACK: Final = "custom"
_LATIN_EDGE: Final = r"\w"
_DEVANAGARI_EDGE: Final = r"[\u0900-\u097F]"


def _whole_word(term: str) -> re.Pattern[str]:
    edge = _DEVANAGARI_EDGE if is_devanagari(term) else _LATIN_EDGE
    words = [re.escape(word) for word in term.split()]
    return re.compile(rf"(?<!{edge})" + r"\s+".join(words) + rf"(?!{edge})", re.IGNORECASE)


def _patterns(where: str, lists: Any) -> tuple[re.Pattern[str], ...]:
    if not isinstance(lists, dict) or not lists:
        raise RuleFileError(f"{where} must map a language to a list of words")
    if unknown := set(lists) - set(LANGUAGES):
        raise RuleFileError(f"{where} has words for unknown languages {sorted(unknown)}")
    patterns = []
    for language, terms in lists.items():
        for raw in terms or []:
            term = normalise(str(raw)).strip()
            if not term:
                raise RuleFileError(f"{where}/{language} has an empty word")
            if (language in ("hi", "mr")) != is_devanagari(term):
                raise RuleFileError(f"{where}/{language} word {term!r} is in the wrong script")
            patterns.append(_whole_word(term))
    return tuple(patterns)


@dataclass(frozen=True)
class GoalTypeRule:
    type: str
    patterns: tuple[re.Pattern[str], ...]


def parse_goal_types(data: dict[str, Any]) -> tuple[GoalTypeRule, ...]:
    entries = data.get("types")
    if not isinstance(entries, list) or not entries:
        raise RuleFileError("goal_types.yaml needs a `types` list")
    rules = []
    for entry in entries:
        kind = str(entry.get("type"))
        if kind not in GOAL_TYPES or kind == FALLBACK:
            raise RuleFileError(f"goal_types.yaml: {kind!r} is not a goal type with words (custom is the fallback)")
        rules.append(GoalTypeRule(kind, _patterns(f"goal_types.yaml: {kind}", entry.get("words"))))
    if len({rule.type for rule in rules}) != len(rules):
        raise RuleFileError("goal_types.yaml lists a type twice")
    return tuple(rules)


@lru_cache
def goal_type_rules() -> tuple[GoalTypeRule, ...]:
    return parse_goal_types(load_rule_file("goal_types"))


@lru_cache
def _summary_patterns() -> tuple[re.Pattern[str], ...]:
    return _patterns("intents.yaml: goal_summary", load_rule_file("intents").get("goal_summary"))


def goal_type_of(text: str | None, rules: tuple[GoalTypeRule, ...] | None = None) -> str:
    """The first goal type whose words appear in `text`; `custom` when none do."""
    if not text:
        return FALLBACK
    normal = normalise(text)
    for rule in rules or goal_type_rules():
        if any(pattern.search(normal) for pattern in rule.patterns):
            return rule.type
    return FALLBACK


def asks_about_goals(text: str) -> bool:
    """'show my goals', 'how are my goals doing': a question about goals already saved, not a new one."""
    normal = normalise(text)
    return any(pattern.search(normal) for pattern in _summary_patterns())
