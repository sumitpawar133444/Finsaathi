"""What an LLM's answer to a general question may contain (AGENTS rules 1 and 2).

An answer is rejected when it
- has any number (digits, in any script) or amount that is not in the user's own message or the case facts;
- writes a rupee sign or a percentage at all (the LLM gives no amounts or rates);
- links anywhere (no product pages);
- is empty or longer than a short chat reply.
A rejected answer is replaced by a safe template; the LLM never does money maths.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from typing import Any, Final

from core.assistant.amounts import ascii_digits, parse_amounts

MAX_ANSWER_CHARS: Final = 900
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
