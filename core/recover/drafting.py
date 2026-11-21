"""Appeal drafting (spec §6.13 step 4): prose may only restate facts, and every number must be cited.

Drafts cite facts as [F<n>]. `check_draft` rejects a draft when any sentence
- contains a number but cites no fact, or
- contains a number that none of its cited facts contains, or
- cites a fact that does not exist.
It is also rejected when it trips the coach securities filter (core/assistant/guard.py `find_securities`, C0).
A rejected LLM draft is replaced by the deterministic template, which always passes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from core.assistant.guard import find_securities
from core.money import format_inr
from integrations.llm.provider import LLMError, LLMProvider

CITATION = re.compile(r"\[F(\d+)\]")
# Numbers standing on their own: "18,000", "1,72,000", "4.2", "21", "2026". Digits inside identifiers such as
# SYN-CLM-2026-0001 or XXXX-XX-7781 are not counted as figures.
NUMBER = re.compile(r"(?<![\w.,/-])(\d{1,3}(?:,\d{2,3})+|\d+)(\.\d+)?(?![\w/-])")
ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass(frozen=True)
class Draft:
    text: str
    citations: tuple[dict[str, Any], ...]
    drafted_by: str
    rejected: tuple[str, ...] = ()

    def rendered(self) -> str:
        """The text to send: citation markers removed (the evidence stays with Saathi and the case)."""
        return re.sub(r"[ \t]*\[F\d+\]", "", self.text)


def numbers_in(text: str) -> set[Decimal]:
    found = set()
    for whole, fraction in NUMBER.findall(text):
        try:
            found.add(Decimal(whole.replace(",", "") + (fraction or "")))
        except InvalidOperation:
            continue
    return found


def _allowed(fact: dict[str, Any]) -> set[Decimal]:
    blob = json.dumps(fact["value"], ensure_ascii=False)
    allowed = numbers_in(blob)
    for year, month, day in ISO_DATE.findall(blob):
        allowed |= {Decimal(year), Decimal(int(month)), Decimal(int(day))}
    return allowed


def check_draft(text: str, facts: Sequence[dict[str, Any]]) -> list[str]:
    by_n = {int(fact["n"]): fact for fact in facts}
    problems = []
    for sentence in (part.strip() for part in SENTENCE_BREAK.split(text) if part.strip()):
        cited = [int(n) for n in CITATION.findall(sentence)]
        unknown = [n for n in cited if n not in by_n]
        if unknown:
            problems.append(f"cites missing facts {unknown}: {sentence[:80]}")
            continue
        figures = numbers_in(CITATION.sub("", sentence))
        if not figures:
            continue
        if not cited:
            problems.append(f"uncited number in: {sentence[:80]}")
            continue
        allowed = set().union(*(_allowed(by_n[n]) for n in cited))
        stray = sorted(figure for figure in figures if figure not in allowed)
        if stray:
            problems.append(f"numbers {[str(s) for s in stray]} are not in the cited facts: {sentence[:80]}")
    return problems


def _n(facts: Sequence[dict[str, Any]], key: str) -> int:
    return int(next(fact["n"] for fact in facts if fact["key"] == key))


def template_appeal(facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
    """The safe draft: fixed wording, every figure taken from a cited fact."""
    value = {fact["key"]: fact["value"] for fact in facts}
    claim, date_n, amount_n, reason_n = (
        _n(facts, key) for key in ("claim_number", "letter_date", "deducted_amount", "reason_text")
    )
    amount = format_inr(Decimal(value["deducted_amount"]["amount"]))
    lines = [
        f"To the Grievance Redressal Officer, {context['insurer']}",
        "",
        f"Subject: Appeal against the deduction in claim {value['claim_number']['text']} [F{claim}]",
        "",
        "Dear Sir or Madam,",
        "",
        f"My claim {value['claim_number']['text']} was settled by your letter dated {value['letter_date']['text']}, "
        f"with {amount} deducted [F{claim}][F{date_n}][F{amount_n}]. "
        f'The letter gives the reason as: "{value["reason_text"]["text"]}" [F{reason_n}].',
    ]
    grounds = set(context.get("grounds", []))
    if "room_upgrade_not_by_choice" in grounds:
        note_n = _n(facts, "hospital_record")
        clause_key = next(key for key in value if key.startswith("clause_"))
        clause_n = _n(facts, clause_key)
        lines.append(
            f'The hospital\'s record states: "{value["hospital_record"]["text"]}" [F{note_n}]. '
            f"Clause {value[clause_key]['ref']} of the policy does not allow a proportionate deduction where the "
            f"higher room category was not chosen by the insured person [F{clause_n}]. "
            "The room was allotted by the hospital, so the deduction should not apply."
        )
    if "document_missing" in grounds:
        lines.append(f"If a document is missing, please tell me which one and I will send it [F{reason_n}].")
    if "clause_not_applicable" in grounds:
        lines.append(f"The clause cited in the letter does not appear in my policy wording [F{reason_n}].")
    lines += [
        f"I request you to pay the deducted {amount} [F{amount_n}].",
        "",
        "Yours sincerely,",
        str(context["policyholder"]),
    ]
    return "\n".join(lines)


def compose(llm: LLMProvider, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> Draft:
    rejected: list[str] = []
    try:
        text = llm.draft("claim_appeal", facts, context)
        rejected = check_draft(text, facts) + find_securities(text)
    except LLMError as error:
        rejected = [str(error)]
    drafted_by = getattr(llm, "last_provider", None) or llm.name
    if rejected:
        text = template_appeal(facts, context)
        if check_draft(text, facts):  # the template is built from the facts; this would be a bug
            raise AssertionError("the appeal template produced an unverifiable draft")
        drafted_by = "template"
    used = sorted({int(n) for n in CITATION.findall(text)})
    by_n = {int(fact["n"]): fact for fact in facts}
    citations = tuple({"n": n, "fact_id": by_n[n]["id"], "key": by_n[n]["key"]} for n in used)
    return Draft(text=text, citations=citations, drafted_by=drafted_by, rejected=tuple(rejected))
