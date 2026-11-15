from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

import pytest

from core.recover.drafting import check_draft, compose, numbers_in, template_appeal
from integrations.llm.provider import LLMError

FACTS: list[dict[str, Any]] = [
    {"n": 1, "id": "f1", "key": "claim_number", "value": {"text": "SYN-CLM-2026-0001"}},
    {"n": 2, "id": "f2", "key": "letter_date", "value": {"text": "21 Dec 2026", "iso": "2026-12-21"}},
    {"n": 3, "id": "f3", "key": "deducted_amount", "value": {"amount": "18000.00", "text": "₹18,000"}},
    {"n": 4, "id": "f4", "key": "reason_text", "value": {"text": "Room category higher than eligible (Clause 4.2)."}},
    {"n": 5, "id": "f5", "key": "insurer", "value": {"text": "Suraksha Health Insurance (synthetic)"}},
    {
        "n": 6,
        "id": "f6",
        "key": "clause_4_2",
        "value": {"ref": "4.2", "text": "Up to 1% of the sum insured per day, except where not chosen by the insured."},
    },
    {"n": 7, "id": "f7", "key": "hospital_record", "value": {"text": "Requested room unavailable on admission."}},
]
CONTEXT = {
    "insurer": "Suraksha Health Insurance (synthetic)",
    "policyholder": "Vasant Deshmukh",
    "grounds": ["room_upgrade_not_by_choice"],
}


class FakeLLM:
    name = "fake"

    def __init__(self, text: str | None) -> None:
        self.text = text

    def locate(self, task: str, text: str) -> dict[str, Any]:
        raise LLMError("not used")

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        if self.text is None:
            raise LLMError("model unavailable")
        return self.text


def test_numbers_in_ignores_identifiers_and_reads_indian_grouping() -> None:
    assert numbers_in("Claim SYN-CLM-2026-0001, policy XXXX-XX-7781") == set()
    assert numbers_in("₹1,72,000 and ₹18,000 under clause 4.2 on 21 Dec 2026") == {
        Decimal("172000"),
        Decimal("18000"),
        Decimal("4.2"),
        Decimal("21"),
        Decimal("2026"),
    }


def test_the_template_draft_passes_and_cites_everything_it_states() -> None:
    draft = template_appeal(FACTS, CONTEXT)
    assert check_draft(draft, FACTS) == []
    assert "₹18,000" in draft and "Clause 4.2" in draft and "Requested room unavailable" in draft


@pytest.mark.parametrize(
    ("sentence", "problem"),
    [
        ("The hospital charged ₹1,72,000 in total.", "uncited number"),
        ("We also claim ₹25,000 for mental agony [F3].", "not in the cited facts"),
        ("The deduction was ₹18,000 [F9].", "cites missing facts"),
        ("Clause 4.3 applies [F6].", "not in the cited facts"),
        ("The letter is dated 22 Dec 2026 [F2].", "not in the cited facts"),
    ],
)
def test_drafts_with_unsupported_numbers_are_rejected(sentence: str, problem: str) -> None:
    problems = check_draft(sentence, FACTS)
    assert problems and problem in problems[0]


def test_numbers_must_come_from_the_facts_each_sentence_cites() -> None:
    # ₹18,000 is a real fact, but this sentence cites the date, not the amount.
    assert check_draft("You deducted ₹18,000 [F2].", FACTS)
    assert check_draft("You deducted ₹18,000 [F3].", FACTS) == []
    assert check_draft("Dated 21 Dec 2026 [F2].", FACTS) == []
    assert check_draft("A sentence without figures needs no citation.", FACTS) == []


def test_a_rejected_llm_draft_falls_back_to_the_template() -> None:
    invented = "Pay me ₹50,000 now [F3]. Thank you."
    draft = compose(FakeLLM(invented), FACTS, CONTEXT)
    assert draft.drafted_by == "template"
    assert draft.rejected and "50000" in draft.rejected[0]
    assert "₹50,000" not in draft.text
    assert check_draft(draft.text, FACTS) == []


def test_an_unavailable_llm_falls_back_too() -> None:
    draft = compose(FakeLLM(None), FACTS, CONTEXT)
    assert (draft.drafted_by, draft.rejected) == ("template", ("model unavailable",))


def test_a_good_llm_draft_is_kept_and_rendered_without_markers() -> None:
    text = "Please refund the ₹18,000 deducted [F3]. The room was not our choice [F7]."
    draft = compose(FakeLLM(text), FACTS, CONTEXT)
    assert (draft.drafted_by, draft.text) == ("fake", text)
    assert [c["key"] for c in draft.citations] == ["deducted_amount", "hospital_record"]
    assert draft.rendered() == "Please refund the ₹18,000 deducted. The room was not our choice."
