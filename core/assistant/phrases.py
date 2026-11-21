"""Phrase checks inside an intent (config/rules/intents.yaml): whether a `cashflow` message asks about spending
(the `spending_summary` phrases, M12). Whole words in every script, no LLM."""

from __future__ import annotations

import re
from functools import lru_cache

from core.assistant.goal_types import _patterns
from core.assistant.intents import normalise
from core.rules import load_rule_file


@lru_cache
def _spending_patterns() -> tuple[re.Pattern[str], ...]:
    return _patterns("intents.yaml: spending_summary", load_rule_file("intents").get("spending_summary"))


def asks_about_spending(text: str) -> bool:
    """'how much did I spend', 'where does my money go': the monthly insights, not the balance projection."""
    normal = normalise(text)
    return any(pattern.search(normal) for pattern in _spending_patterns())
