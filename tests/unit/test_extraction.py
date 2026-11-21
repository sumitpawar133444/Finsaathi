from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from core.config import REPO_ROOT
from core.recover.extraction import ExtractionError, check_fields, parse_amount, parse_date, read_letter
from integrations.llm.provider import MockLLMProvider

LETTER = (REPO_ROOT / "data" / "samples" / "settlement_letter_baba.txt").read_text(encoding="utf-8")


class ScriptedLLM:
    name = "scripted"

    def __init__(self, *answers: dict[str, Any]) -> None:
        self.answers = list(answers)
        self.calls = 0

    def locate(self, task: str, text: str) -> dict[str, Any]:
        self.calls += 1
        return self.answers.pop(0)

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        raise NotImplementedError


def test_the_fixture_letter_is_read_exactly() -> None:
    letter = read_letter(MockLLMProvider(), LETTER)
    assert (letter.claim_number, letter.letter_date, letter.deducted_amount) == (
        "SYN-CLM-2026-0001",
        date(2026, 12, 21),
        Decimal("18000"),
    )
    assert letter.clause_refs == ("4.2",)
    assert letter.reason_text.startswith("The room category occupied was higher")
    start, end = letter.spans["deducted_amount"]
    assert LETTER[start:end] == "18,000"


def test_a_value_that_is_not_in_the_letter_is_rejected() -> None:
    honest = MockLLMProvider().locate("settlement_letter", LETTER)
    start = honest["deducted_amount"]["start"]
    invented = {**honest, "deducted_amount": {"value": "8,000", "start": start, "end": start + 5}}
    with pytest.raises(ExtractionError, match="deducted_amount"):
        check_fields(LETTER, invented)
    moved = {**honest, "deducted_amount": {"value": "18,000", "start": 0, "end": 6}}
    with pytest.raises(ExtractionError, match="not what the letter says"):
        check_fields(LETTER, moved)


def test_a_bad_read_is_retried_once_then_handed_to_a_human() -> None:
    honest = MockLLMProvider().locate("settlement_letter", LETTER)
    llm = ScriptedLLM({"claim_number": honest["claim_number"]}, honest)
    assert read_letter(llm, LETTER).deducted_amount == Decimal("18000")
    assert llm.calls == 2
    with pytest.raises(ExtractionError, match="specialist will review"):
        read_letter(ScriptedLLM({}, {}), LETTER)


@pytest.mark.parametrize(("text", "amount"), [("18,000", "18000"), ("Rs 1,72,000", "172000"), ("₹ 500.50", "500.50")])
def test_parse_amount(text: str, amount: str) -> None:
    assert parse_amount(text) == Decimal(amount)


@pytest.mark.parametrize("text", ["eighteen thousand", "0", "-5"])
def test_parse_amount_rejects(text: str) -> None:
    with pytest.raises(ExtractionError):
        parse_amount(text)


def test_parse_date() -> None:
    assert parse_date("21 Dec 2026") == parse_date("21 December 2026") == parse_date("21/12/2026") == date(2026, 12, 21)
    with pytest.raises(ExtractionError):
        parse_date("next Monday")
