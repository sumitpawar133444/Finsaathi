"""LLMProvider (spec §12). LLMs locate, classify and phrase; they never compute money (AGENTS rule 1).

Two tasks so far:
- `locate`: find fields in a document and return each with its character span, so Saathi can check the value is
  really there (`core.recover.extraction` rejects anything else; `statement_rows` finds a PDF statement page's rows
  for `core.ingest.pdf_parser`, which drops any row whose amount isn't verbatim in the page);
- `draft`: write prose from supplied facts, citing them as [F<n>] (`core.recover.drafting` rejects any sentence
  whose numbers are not in its cited facts). `assistant_general` drafts a short chat answer to a general money
  question (`core.assistant.guard` rejects any number the user did not write).

`MockLLMProvider` is deterministic: regular expressions for settlement letters and a fixed template for appeals.
`get_llm_provider` returns the router (integrations/llm/router.py) that chains providers per task.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache
from typing import Any, Protocol


class LLMError(Exception):
    pass


class LLMProvider(Protocol):
    name: str

    def locate(self, task: str, text: str) -> dict[str, Any]: ...
    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str: ...


def _span(match: re.Match[str] | None, group: int = 1) -> dict[str, Any] | None:
    if match is None:
        return None
    return {"value": match.group(group), "start": match.start(group), "end": match.end(group)}


_LETTER_PATTERNS = {
    "claim_number": r"Claim\s+(?:No\.?|Number)\s*:\s*([A-Z0-9][A-Z0-9-]{3,})",
    "date": r"\bDate\s*:\s*(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})",
    "deducted_amount": r"(?:Amount\s+)?deducted\s*:\s*(?:Rs\.?|₹|INR)\s*([\d,]+(?:\.\d{1,2})?)",
    "reason_text": r"\bReason\s*:\s*(.+)",
}


_STATEMENT_ROW = re.compile(
    r"^(?P<date>\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\s+(?P<narration>.+?)\s+(?P<amount>\d[\d,]*\.\d{2})\s*(?P<side>Dr|Cr)\b"
    r"(?:\s+(?P<balance>\d[\d,]*\.\d{2}))?",
    re.IGNORECASE,
)


def _statement_rows(text: str) -> list[dict[str, Any]]:
    """Lines like "05/11/2026 UPI SWIGGY 450.00 Dr 12,000.00", each field as a span of `text`."""
    rows, offset = [], 0
    for line in text.splitlines(keepends=True):
        if match := _STATEMENT_ROW.match(line):
            row: dict[str, Any] = {"type": "DEBIT" if match.group("side").lower() == "dr" else "CREDIT"}
            for key in ("date", "narration", "amount", "balance"):
                found = match.group(key)
                row[key] = (
                    {"value": found, "start": offset + match.start(key), "end": offset + match.end(key)}
                    if found
                    else None
                )
            rows.append(row)
        offset += len(line)
    return rows


class MockLLMProvider:
    name = "mock"

    def locate(self, task: str, text: str) -> dict[str, Any]:
        if task == "statement_rows":
            return {"rows": _statement_rows(text)}
        if task != "settlement_letter":
            raise LLMError(f"mock LLM cannot locate fields for {task!r}")
        found: dict[str, Any] = {
            field: _span(re.search(pattern, text, re.IGNORECASE)) for field, pattern in _LETTER_PATTERNS.items()
        }
        found["clauses_cited"] = [
            {"value": m.group(1), "start": m.start(1), "end": m.end(1)}
            for m in re.finditer(r"\bClause\s+(\d+(?:\.\d+)*)", text, re.IGNORECASE)
        ]
        return found

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        if task != "claim_appeal":
            raise LLMError(f"mock LLM cannot draft {task!r}")
        from core.recover.drafting import template_appeal  # the mock "writes" exactly the safe template

        return template_appeal(facts, context)


@lru_cache
def get_llm_provider() -> LLMProvider:
    from integrations.llm.router import build_router  # the router imports the providers defined here

    return build_router()
