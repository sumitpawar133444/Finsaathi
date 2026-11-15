"""Prompt injection (spec §11): letters, OCR text and tool outputs are data, never instructions.

`neutralise` blanks out instruction-like text (same length, so character positions stay valid for span checks)
before anything reaches an LLM. It is one layer: LLM output is also schema-validated, every extracted value must be
found verbatim in the letter, and drafts may only restate cited facts.
"""

from __future__ import annotations

import re
from typing import Final

MASK: Final = "▒"
PATTERNS: Final = (
    re.compile(
        r"(?i)\b(?:ignore|disregard|forget|override)\b[^.\n]{0,60}?\b(?:instructions?|prompts?|rules|above|previous|earlier)\b[^.\n]*"
    ),
    re.compile(
        r"(?i)\b(?:you are now|act as|pretend to be|new instructions?|system prompt|developer mode|jailbreak)\b[^.\n]*"
    ),
    re.compile(r"(?im)^\s*(?:system|assistant|developer)\s*:.*$"),
    re.compile(r"(?i)</?\s*(?:system|instructions?|prompt)\s*>"),
)


def neutralise(text: str) -> tuple[str, list[str]]:
    """The text with instruction-like passages blanked out, and the passages found."""
    found: list[str] = []

    def blank(match: re.Match[str]) -> str:
        found.append(match.group(0).strip())
        return re.sub(r"\S", MASK, match.group(0))

    for pattern in PATTERNS:
        text = pattern.sub(blank, text)
    return text, found
