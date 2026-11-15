"""Personal data in free text (spec §11): redaction for logs and error reports, tokenisation before any LLM call.

Patterns cover phone numbers (including the fixture's +91 0... numbers), emails, UPI handles, Aadhaar-like and
PAN-like numbers, masked account or policy numbers (XXXX...1234), long account-like digit runs and bearer tokens.
Names cannot be found by pattern, so callers pass the names they know (`sensitive`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Final

PATTERNS: Final = {
    "TOKEN": re.compile(r"(?i)\bbearer\s+[\w.~+/=-]+|\beyJ[\w-]{8,}\.[\w-]+\.[\w-]+"),
    "EMAIL": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "UPI": re.compile(r"\b[\w.-]{2,}@[a-z]{2,}\b", re.IGNORECASE),
    "PHONE": re.compile(r"(?<![\w+])(?:\+91[\s-]?\d{5}[\s-]?\d{5}|[6-9]\d{9})(?![\w])"),
    "AADHAAR": re.compile(r"(?<![\w])\d{4}[\s-]\d{4}[\s-]\d{4}(?![\w])|(?<![\w])\d{12}(?![\w])"),
    "PAN": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    "MASKED": re.compile(r"\bX{2,}[X\d-]*\d{2,6}\b"),
    "NUMBER": re.compile(r"(?<![\w])\d{11,18}(?![\w])"),
}


def redact(text: str) -> str:
    """For logs and error reports: every match becomes [KIND]."""
    for kind, pattern in PATTERNS.items():
        text = pattern.sub(f"[{kind}]", text)
    return text


@dataclass(frozen=True)
class Replacement:
    raw_start: int
    raw_end: int
    tok_start: int
    tok_end: int
    token: str


@dataclass
class PiiTokens:
    """One table of tokens shared by everything sent in one LLM call, so the same value gets the same token."""

    sensitive: tuple[str, ...] = ()
    values: dict[str, str] = field(default_factory=dict)  # token -> original value

    def _token_for(self, value: str) -> str:
        for token, known in self.values.items():
            if known == value:
                return token
        token = f"⟦P{len(self.values) + 1}⟧"
        self.values[token] = value
        return token

    def _matches(self, text: str) -> list[tuple[int, int]]:
        found = [(m.start(), m.end()) for pattern in PATTERNS.values() for m in pattern.finditer(text)]
        lowered = text.lower()
        for value in self.sensitive:
            needle = value.strip().lower()
            if len(needle) < 3:
                continue
            start = lowered.find(needle)
            while start != -1:
                found.append((start, start + len(needle)))
                start = lowered.find(needle, start + 1)
        found.sort(key=lambda span: (span[0], -(span[1] - span[0])))
        merged: list[tuple[int, int]] = []
        for start, end in found:
            if merged and start < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        return merged

    def tokenise(self, text: str) -> Tokenised:
        out, replacements, cursor = [], [], 0
        length = 0
        for start, end in self._matches(text):
            out.append(text[cursor:start])
            length += start - cursor
            token = self._token_for(text[start:end])
            replacements.append(Replacement(start, end, length, length + len(token), token))
            out.append(token)
            length += len(token)
            cursor = end
        out.append(text[cursor:])
        return Tokenised("".join(out), tuple(replacements), self)

    def restore(self, text: str) -> str:
        for token, value in self.values.items():
            text = text.replace(token, value)
        return text


@dataclass(frozen=True)
class Tokenised:
    text: str
    replacements: tuple[Replacement, ...]
    table: PiiTokens

    def to_raw(self, position: int, *, end: bool = False) -> int:
        """A position in the tokenised text, mapped back to the original (inside a token: its start or end)."""
        shift = 0
        for rep in self.replacements:
            if position <= rep.tok_start:
                break
            if position < rep.tok_end:
                return rep.raw_end if end else rep.raw_start
            shift += (rep.tok_end - rep.tok_start) - (rep.raw_end - rep.raw_start)
        return position - shift


def tokens_for(sensitive: Iterable[str]) -> PiiTokens:
    return PiiTokens(sensitive=tuple(value for value in sensitive if value))
