"""Grounds checker (spec §6.13 step 3): which appeal arguments the evidence supports. Rules from
config/rules/appeal_grounds.yaml; a ground applies only when all of its patterns match."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from core.rules import load_rule_file


@dataclass(frozen=True)
class Ground:
    key: str
    title: str
    # Which kinds of evidence support it: "reason", "hospital_record", "clause:<ref>".
    supported_by: tuple[str, ...]


@lru_cache
def _rules() -> list[dict[str, Any]]:
    grounds: list[dict[str, Any]] = load_rule_file("appeal_grounds")["grounds"]
    return grounds


def _matches(pattern: str, texts: Sequence[str]) -> int | None:
    regex = re.compile(pattern, re.IGNORECASE)
    return next((i for i, text in enumerate(texts) if regex.search(text)), None)


def find_grounds(reason: str, cited_clauses: Mapping[str, str | None], hospital_notes: Sequence[str]) -> list[Ground]:
    """`cited_clauses` maps each clause the letter cites to its policy text (None if the policy has no such clause)."""
    found = []
    present = {ref: text for ref, text in cited_clauses.items() if text}
    for rule in _rules():
        when = rule["when"]
        support: list[str] = []
        if "deduction_reason" in when:
            if not re.search(when["deduction_reason"], reason, re.IGNORECASE):
                continue
            support.append("reason")
        if "hospital_record" in when:
            if _matches(when["hospital_record"], hospital_notes) is None:
                continue
            support.append("hospital_record")
        if "cited_clause" in when:
            refs = [ref for ref, text in present.items() if re.search(when["cited_clause"], text, re.IGNORECASE)]
            if not refs:
                continue
            support.extend(f"clause:{ref}" for ref in refs)
        if when.get("cited_clause_missing") and all(text for text in cited_clauses.values()):
            continue
        found.append(Ground(key=rule["key"], title=rule["title"], supported_by=tuple(support)))
    return found
