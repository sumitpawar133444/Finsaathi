"""Crisis readiness score (spec §6.1): 0-100 from five deterministic components, plus the fixes worth most.

| Component            | Weight | Measure                                                                   |
| Emergency fund       | 30     | liquid balance / average monthly essential spend; 6+ months is full       |
| Health cover         | 30     | effective cover (sum insured x room factor x (1 - co-pay)) / city benchmark|
| Debt load            | 20     | EMIs / monthly income; <=30% full, >=60% zero, linear between             |
| Family preparedness  | 10     | Family Circle, nominee details, vault documents                           |
| Protection hygiene   | 10     | active alert consent, renewal dates known, no lapsed policy               |

The total is rounded down. Config: config/rules/readiness.yaml.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

from core.money import format_inr
from core.rules import load_rule_file
from core.signals.cashflow_forecast import is_emi_stream
from core.signals.context import Household, PolicyView, UserFinance
from core.signals.coverage_gap import CityBenchmark, effective_cover, find_coverage_gaps
from core.signals.renewal_guard import renewal_notice

_NON_INCOME = frozenset({"transfer", "refund", "interest"})
_DAYS_PER_MONTH = Decimal(30)


@lru_cache
def readiness_rules() -> dict[str, Any]:
    return load_rule_file("readiness")


@dataclass(frozen=True)
class Component:
    key: str
    points: Decimal
    max_points: int
    measure: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {"points": str(_q(self.points)), "max": self.max_points, "measure": self.measure}


@dataclass(frozen=True)
class Fix:
    key: str
    text: str
    gain: Decimal
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"key": self.key, "text": self.text, "estimated_gain": str(_q(self.gain)), **self.data}


@dataclass(frozen=True)
class ReadinessResult:
    score: int
    total: Decimal
    components: dict[str, Component]
    fixes: list[Fix]


def _q(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


def _linear(value: Decimal, full_at: Decimal, zero_at: Decimal) -> Decimal:
    """1 at or below full_at, 0 at or above zero_at, linear between."""
    if value <= full_at:
        return Decimal(1)
    if value >= zero_at:
        return Decimal(0)
    return (zero_at - value) / (zero_at - full_at)


def compute_readiness(
    finance: UserFinance,
    policies: list[PolicyView],
    household: Household,
    benchmark: CityBenchmark,
    today: date,
    rules: dict[str, Any] | None = None,
) -> ReadinessResult:
    config = rules or readiness_rules()
    weights = {key: int(value) for key, value in config["weights"].items()}
    parts = [
        _emergency_fund(finance, weights["emergency_fund"], config["emergency_fund"]),
        _health_cover(policies, benchmark, today, weights["health_cover"], config["health_cover"]),
        _debt_load(finance, weights["debt_load"], config["debt_load"]),
        _family(household, config["family_preparedness"]),
        _hygiene(policies, household, today, config["protection_hygiene"]),
    ]
    components = {component.key: component for component, _ in parts}
    fixes = sorted((fix for _, found in parts for fix in found), key=lambda fix: (-fix.gain, fix.key))
    total = sum((component.points for component in components.values()), Decimal(0))
    return ReadinessResult(
        score=math.floor(total), total=_q(total), components=components, fixes=fixes[: int(config["max_fixes"])]
    )


def _emergency_fund(finance: UserFinance, weight: int, config: dict[str, Any]) -> tuple[Component, list[Fix]]:
    full = Decimal(str(config["full_at_months"]))
    liquid = sum((account.balance for account in finance.accounts), Decimal(0))
    if not finance.accounts:
        return Component("emergency_fund", Decimal(0), weight, {"reason": "no linked accounts"}), [
            Fix("link_accounts", "link your bank accounts", Decimal(weight))
        ]
    end = max(account.as_of for account in finance.accounts)
    window = int(config["window_days"])
    start = end - timedelta(days=window - 1)
    essential = set(config["essential_categories"])
    spent = sum(
        (
            txn.amount
            for txn in finance.transactions
            if txn.type == "DEBIT" and txn.category in essential and start <= txn.txn_date <= end
        ),
        Decimal(0),
    )
    monthly = spent * _DAYS_PER_MONTH / window
    months = liquid / monthly if monthly > 0 else full
    points = Decimal(weight) * min(months, full) / full
    measure = {
        "liquid_balance": str(liquid),
        "monthly_essential_spend": str(_q(monthly)),
        "months": str(_q(months)),
        "window": f"{start.isoformat()}..{end.isoformat()}",
        "essential_categories": sorted(essential),
        "evidence": [account.evidence.as_dict() for account in finance.accounts],
    }
    fixes = []
    if months < full:
        gain = Decimal(weight) * (min(months + 1, full) - months) / full
        fixes.append(
            Fix(
                "emergency_fund",
                "build 1 more month of emergency fund",
                gain,
                {"amount": str(_q(monthly)), "amount_text": format_inr(monthly)},
            )
        )
    return Component("emergency_fund", points, weight, measure), fixes


def _health_cover(
    policies: list[PolicyView], benchmark: CityBenchmark, today: date, weight: int, config: dict[str, Any]
) -> tuple[Component, list[Fix]]:
    target = benchmark.typical_major_hospitalisation
    if not policies:
        return Component("health_cover", Decimal(0), weight, {"reason": "no health policy on file"}), [
            Fix("health_cover", "get health cover", Decimal(weight))
        ]
    effective = sum((effective_cover(policy, benchmark) for policy in policies), Decimal(0))
    ratio = min(effective / target, Decimal(1))
    penalties = config.get("penalty_points", {})
    codes = {flag.code for policy in policies for flag in find_coverage_gaps(policy, benchmark, today)}
    penalty = sum(
        (
            Decimal(str(points))
            for name, points in penalties.items()
            if name in codes or (name == "waiting_period_active" and "waiting_period" in codes)
        ),
        Decimal(0),
    )
    points = max(Decimal(0), Decimal(weight) * ratio - penalty)
    measure = {
        "effective_cover": str(_q(effective)),
        "benchmark": str(target),
        "city": benchmark.city,
        "ratio": str(_q(ratio)),
        "penalty": str(penalty),
        "flags": sorted(codes),
        "policies": [
            {"policy_id": str(policy.id), "owner": policy.owner_label, **policy.evidence.as_dict()}
            for policy in policies
        ],
    }
    fixes = []
    if effective < target:
        fixes.append(
            Fix(
                "health_top_up",
                "add a health top-up",
                Decimal(weight) * (1 - ratio),
                {
                    "suggested_top_up": str(_q(target - effective)),
                    "suggested_top_up_text": format_inr(target - effective),
                },
            )
        )
    return Component("health_cover", points, weight, measure), fixes


def _debt_load(finance: UserFinance, weight: int, config: dict[str, Any]) -> tuple[Component, list[Fix]]:
    emis = sum((stream.amount for stream in finance.streams if is_emi_stream(stream)), Decimal(0))
    income = sum(
        (
            stream.amount
            for stream in finance.streams
            if stream.type == "CREDIT" and (stream.category or "") not in _NON_INCOME
        ),
        Decimal(0),
    )
    # With no income, any EMI is unaffordable (ratio 1) and no EMI is no load (ratio 0).
    ratio = emis / income if income > 0 else Decimal(1 if emis else 0)
    full_at, zero_at = Decimal(str(config["full_at_or_below"])), Decimal(str(config["zero_at_or_above"]))
    points = Decimal(weight) * _linear(ratio, full_at, zero_at)
    measure = {"monthly_emis": str(emis), "monthly_income": str(income), "ratio": str(_q(ratio))}
    fixes = []
    if points < weight:
        fixes.append(Fix("debt_load", f"bring EMIs below {int(full_at * 100)}% of income", Decimal(weight) - points))
    return Component("debt_load", points, weight, measure), fixes


def _family(household: Household, config: dict[str, Any]) -> tuple[Component, list[Fix]]:
    checks = {
        "family_circle": (household.in_family_circle, "set up your Family Circle"),
        "nominee_details": (household.has_nominee_details, "add nominee details to your vault"),
        "vault_documents": (household.vault_documents > 0, "save your policy and ID documents in the vault"),
    }
    return _checklist("family_preparedness", checks, config)


def _hygiene(
    policies: list[PolicyView], household: Household, today: date, config: dict[str, Any]
) -> tuple[Component, list[Fix]]:
    renewals_known = bool(policies) and all(policy.renewal_date for policy in policies)
    lapsed = any(
        policy.renewal_date
        and (notice := renewal_notice(policy.renewal_date, today, policy.insurer)) is not None
        and notice.stage == "lapsed"
        for policy in policies
    )
    checks = {
        "active_alert_consent": (household.active_alert_consent, "turn on cash-flow alerts"),
        "renewal_dates_known": (renewals_known, "add your policy renewal dates"),
        "no_lapsed_policy": (not lapsed, "renew your lapsed policy"),
    }
    return _checklist("protection_hygiene", checks, config)


def _checklist(key: str, checks: dict[str, tuple[bool, str]], config: dict[str, Any]) -> tuple[Component, list[Fix]]:
    points = Decimal(0)
    fixes = []
    for name, (passed, fix_text) in checks.items():
        worth = Decimal(str(config[name]))
        if passed:
            points += worth
        else:
            fixes.append(Fix(name, fix_text, worth))
    weight = sum(int(value) for value in config.values())
    return Component(key, points, weight, {name: passed for name, (passed, _) in checks.items()}), fixes
