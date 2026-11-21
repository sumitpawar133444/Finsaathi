"""Shared golden-test checks (spec §12): every ₹ figure traced to evidence, no uncited numbers, right language."""

from __future__ import annotations

import json
import re
from decimal import Decimal
from typing import Any

RUPEES = re.compile(r"₹\s?(\d{1,3}(?:,\d{2,3})+|\d+)(\.\d+)?(?:\s?(K|lakh)\b)?")
SCALE = {"": Decimal(1), "K": Decimal(1000), "lakh": Decimal(100000)}


def rupee_figures(text: str) -> set[Decimal]:
    return {
        Decimal(whole.replace(",", "") + (fraction or "")) * SCALE[suffix]
        for whole, fraction, suffix in RUPEES.findall(text)
    }


def evidenced_amounts(facts: list[dict[str, Any]]) -> set[Decimal]:
    amounts: set[Decimal] = set()
    for fact in facts:
        assert fact.get("source") and fact.get("source_ref") and fact.get("observed_at"), fact
        blob = json.dumps(fact.get("value"), ensure_ascii=False)
        for token in re.findall(r"\d[\d,]*(?:\.\d+)?", blob):
            amounts.add(Decimal(token.replace(",", "")))
    return amounts


def assert_rupees_traced(text: str, facts: list[dict[str, Any]]) -> None:
    missing = rupee_figures(text) - evidenced_amounts(facts)
    assert not missing, f"₹ figures without evidence: {sorted(missing)} in {text!r}"


def assert_english(text: str) -> None:
    allowed = {"₹", "\u2014", "\u2019", "\u201c", "\u201d", "\u00b7"}  # rupee sign, em dash, curly quotes, middle dot
    stray = {ch for ch in text if ord(ch) > 127 and ch not in allowed}
    assert not stray, f"unexpected script in an English draft: {stray}"
