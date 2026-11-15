"""Reading a claim settlement letter (spec §6.13 step 1).

The LLM only *locates* each field and returns its character span. Saathi then checks the span really holds that
value in the letter, and parses amounts and dates itself. A located value that is not in the letter, or an
unparseable amount, is rejected; after one retry the letter goes to a human (spec §12).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from integrations.llm.provider import LLMError, LLMProvider


class ExtractionError(Exception):
    pass


class Span(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    value: str = Field(min_length=1, max_length=1000)
    start: int = Field(ge=0)
    end: int = Field(ge=1)


class LetterFields(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_number: Span
    date: Span
    deducted_amount: Span
    reason_text: Span
    clauses_cited: list[Span] = Field(default_factory=list, max_length=20)


@dataclass(frozen=True)
class ExtractedLetter:
    claim_number: str
    letter_date: date
    deducted_amount: Decimal
    reason_text: str
    clause_refs: tuple[str, ...]
    spans: dict[str, tuple[int, int]]


def _squash(text: str) -> str:
    return " ".join(text.split())


def parse_amount(text: str) -> Decimal:
    cleaned = re.sub(r"(?i)^(rs\.?|inr|₹)\s*", "", text.strip()).replace(",", "")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as error:
        raise ExtractionError(f"{text!r} is not an amount") from error
    if amount <= 0:
        raise ExtractionError(f"{text!r} is not a positive amount")
    return amount


def parse_date(text: str) -> date:
    for pattern in ("%d %b %Y", "%d %B %Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(_squash(text), pattern).date()
        except ValueError:
            continue
    raise ExtractionError(f"{text!r} is not a date")


def check_fields(letter: str, raw: dict[str, Any]) -> ExtractedLetter:
    try:
        fields = LetterFields.model_validate(raw)
    except ValidationError as error:
        missing = ", ".join(str(item["loc"][0]) for item in error.errors())
        raise ExtractionError(f"the letter reader could not find: {missing}") from None
    spans: dict[str, tuple[int, int]] = {}
    named = [
        ("claim_number", fields.claim_number),
        ("date", fields.date),
        ("deducted_amount", fields.deducted_amount),
        ("reason_text", fields.reason_text),
    ]
    named += [(f"clause_{i}", span) for i, span in enumerate(fields.clauses_cited)]
    for name, span in named:
        if span.end > len(letter) or span.start >= span.end:
            raise ExtractionError(f"{name}: span is outside the letter")
        if _squash(letter[span.start : span.end]) != _squash(span.value):
            raise ExtractionError(f"{name}: the value is not what the letter says at that place")
        spans[name] = (span.start, span.end)
    return ExtractedLetter(
        claim_number=fields.claim_number.value.strip(),
        letter_date=parse_date(fields.date.value),
        deducted_amount=parse_amount(fields.deducted_amount.value),
        reason_text=_squash(fields.reason_text.value),
        clause_refs=tuple(dict.fromkeys(span.value for span in fields.clauses_cited)),
        spans=spans,
    )


def read_letter(llm: LLMProvider, letter: str, attempts: int = 2) -> ExtractedLetter:
    problem = "no attempt made"
    for _ in range(attempts):
        try:
            return check_fields(letter, llm.locate("settlement_letter", letter))
        except (ExtractionError, LLMError) as error:
            problem = str(error)
    raise ExtractionError(f"Saathi could not read this letter reliably ({problem}). A specialist will review it.")
