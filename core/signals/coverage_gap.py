"""Coverage gap finder (spec §6.2): compares a policy's terms with city benchmarks and cites the clause behind
each flag.

Works on structured policy terms (from the AA, or entered from an uploaded document). Extracting terms from PDFs
with an LLM arrives with the LLMProvider; that extraction must fill the same fields, each cited to a clause.
Config: config/rules/coverage.yaml and config/benchmarks/city_hospital_costs.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Any

from core.money import format_inr
from core.rules import BENCHMARKS_DIR, load_rule_file
from core.signals.context import PolicyView


@dataclass(frozen=True)
class CityBenchmark:
    city: str
    typical_major_hospitalisation: Decimal
    median_room_rent_per_day: Decimal


@dataclass(frozen=True)
class GapFlag:
    code: str
    label: str
    detail: str
    clause_ref: str | None
    clause_text: str | None
    values: dict[str, Any] = field(default_factory=dict)


@lru_cache
def _benchmarks() -> dict[str, Any]:
    return load_rule_file("city_hospital_costs", BENCHMARKS_DIR)


@lru_cache
def _flag_rules() -> dict[str, dict[str, Any]]:
    flags: dict[str, dict[str, Any]] = load_rule_file("coverage")["flags"]
    return flags


def benchmark_for(city: str | None) -> CityBenchmark:
    data = _benchmarks()
    lowered = (city or "").lower()
    key = next((name for name in data["cities"] if name in lowered), None)
    values = data["cities"][key] if key else data["default"]
    return CityBenchmark(
        city=key.title() if key else "your city",
        typical_major_hospitalisation=Decimal(str(values["typical_major_hospitalisation"])),
        median_room_rent_per_day=Decimal(str(values["median_room_rent_per_day"])),
    )


def room_cap_per_day(policy: PolicyView) -> Decimal | None:
    if policy.room_rent_cap_type == "none" or policy.room_rent_cap_value is None:
        return None
    if policy.room_rent_cap_type == "percent_of_sum_insured":
        return policy.sum_insured * policy.room_rent_cap_value / 100
    return policy.room_rent_cap_value


def effective_cover(policy: PolicyView, benchmark: CityBenchmark) -> Decimal:
    """What the policy is likely to pay on a typical claim: sum insured x room factor x (1 - co-pay).

    With a room-rent cap below the typical room, insurers pay associated expenses in the ratio cap / room rent.
    """
    cap = room_cap_per_day(policy)
    room_factor = min(Decimal(1), cap / benchmark.median_room_rent_per_day) if cap is not None else Decimal(1)
    return policy.sum_insured * room_factor * (1 - policy.copay_pct / 100)


def _clause_for(policy: PolicyView, code: str) -> tuple[str | None, str | None]:
    keywords = [keyword.lower() for keyword in _flag_rules()[code].get("clause_keywords", [])]
    for ref, text in policy.clauses:
        if any(keyword in text.lower() for keyword in keywords):
            return ref, text
    return None, None


def _waiting_period_active(policy: PolicyView, today: date) -> list[str]:
    active = []
    for name, period in policy.waiting_periods.items():
        if not isinstance(period, dict):
            continue
        ends_on = period.get("ends_on")
        if period.get("completed") is False or (ends_on and date.fromisoformat(str(ends_on)) > today):
            active.append(name)
    return active


def find_coverage_gaps(policy: PolicyView, benchmark: CityBenchmark, today: date) -> list[GapFlag]:
    found: dict[str, tuple[str, dict[str, Any]]] = {}
    cap = room_cap_per_day(policy)
    if cap is not None and cap < benchmark.median_room_rent_per_day:
        found["room_rent_cap"] = (
            f"Room rent is capped at {format_inr(cap)} a day; a typical room in {benchmark.city} costs "
            f"{format_inr(benchmark.median_room_rent_per_day)}, so a claim can be cut in the same ratio.",
            {
                "cap_per_day": str(cap.quantize(Decimal("0.01"))),
                "median_room_rent_per_day": str(benchmark.median_room_rent_per_day),
            },
        )
    if policy.copay_pct > 0:
        found["copay"] = (f"You pay {policy.copay_pct}% of every claim yourself.", {"copay_pct": str(policy.copay_pct)})
    sub_limit_ref, _ = _clause_for(policy, "sub_limit")
    if sub_limit_ref is not None:
        found["sub_limit"] = ("Some diseases or procedures have their own lower payout limits.", {})
    waiting = _waiting_period_active(policy, today)
    if waiting:
        found["waiting_period"] = (
            f"Waiting periods still apply: {', '.join(name.replace('_', ' ') for name in waiting)}.",
            {"active": waiting},
        )
    if policy.sum_insured < benchmark.typical_major_hospitalisation:
        found["sum_insured_below_benchmark"] = (
            f"Sum insured {format_inr(policy.sum_insured)} is below a typical major hospitalisation in "
            f"{benchmark.city} ({format_inr(benchmark.typical_major_hospitalisation)}).",
            {
                "sum_insured": str(policy.sum_insured),
                "typical_major_hospitalisation": str(benchmark.typical_major_hospitalisation),
            },
        )
    flags = []
    for code, rule in _flag_rules().items():  # config order is priority order
        if code in found:
            detail, values = found[code]
            clause_ref, clause_text = _clause_for(policy, code)
            flags.append(GapFlag(code, str(rule["label"]), detail, clause_ref, clause_text, values))
    return flags


def gap_title(policy: PolicyView, flags: list[GapFlag]) -> str:
    return f"{policy.possessive} policy: {flags[0].label} — consider a top-up"
