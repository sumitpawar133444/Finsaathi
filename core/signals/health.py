"""Financial health score (M12): 0-100 from four parts of the month-to-month money, ported from v1's insights.ts.

| Part               | Weight | Points                                                                       |
| Savings rate       | 30     | savings / income; full at 20%, none at 0% or below                           |
| EMI burden         | 25     | EMIs / income; full with no EMIs, none at 40% or more                        |
| Emergency fund     | 25     | bank balance / average monthly spending; full at six months                  |
| Cash before salary | 20     | full when the balance covers what's due before the next salary, else the    |
|                    |        | share of it that is covered                                                  |

Each part is rounded half up to whole points and the score is their sum. Bands: 75+ Healthy, 50+ Fair, else Needs
attention. Config: config/rules/health.yaml.

Not the crisis readiness score (core/signals/readiness.py): readiness measures how ready a household is for an
emergency (health cover, family, vault, essentials-only spending); this measures the everyday money.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from core.rules import load_rule_file

ENGINE: Final = "core.signals.health"
RULES_SOURCE: Final = "config/rules/health.yaml"
PART_KEYS: Final = ("savings_rate", "emi_burden", "emergency_fund", "cash_before_salary")
LABELS: Final = {
    "savings_rate": "Savings rate",
    "emi_burden": "EMI burden",
    "emergency_fund": "Emergency fund",
    "cash_before_salary": "Cash before salary",
}
_RATIO: Final = Decimal("0.0001")


@dataclass(frozen=True)
class Band:
    min: int
    band: str
    label: str


@dataclass(frozen=True)
class HealthRules:
    weights: dict[str, int]
    savings_rate_full_at: Decimal
    emi_burden_zero_at: Decimal
    emergency_fund_full_at_months: Decimal
    no_salary_window_days: int
    bands: tuple[Band, ...]
    last_verified: str


@lru_cache
def health_rules() -> HealthRules:
    data = load_rule_file("health")
    weights = {key: int(value) for key, value in data["weights"].items()}
    if set(weights) != set(PART_KEYS) or sum(weights.values()) != 100:
        raise ValueError("health.yaml weights must be the four parts and add up to 100")
    bands = tuple(Band(int(b["min"]), str(b["band"]), str(b["label"])) for b in data["bands"])
    if [b.min for b in bands] != sorted((b.min for b in bands), reverse=True) or bands[-1].min != 0:
        raise ValueError("health.yaml bands must run from the highest minimum down to 0")
    return HealthRules(
        weights=weights,
        savings_rate_full_at=Decimal(str(data["savings_rate_full_at"])),
        emi_burden_zero_at=Decimal(str(data["emi_burden_zero_at"])),
        emergency_fund_full_at_months=Decimal(str(data["emergency_fund_full_at_months"])),
        no_salary_window_days=int(data["no_salary_window_days"]),
        bands=bands,
        last_verified=str(data["last_verified"]),
    )


@dataclass(frozen=True)
class HealthInputs:
    income: Decimal
    # Income minus spending for the month (negative when spending ran ahead of income).
    savings: Decimal
    monthly_emis: Decimal
    # Bank balances.
    liquid: Decimal
    average_spending: Decimal
    # Recurring bills and EMIs expected before the next salary.
    due_before_salary: Decimal


@dataclass(frozen=True)
class HealthPart:
    key: str
    label: str
    points: int
    max_points: int
    measure: dict[str, Any]


@dataclass(frozen=True)
class HealthScore:
    score: int
    band: str
    label: str
    parts: tuple[HealthPart, ...]


def _points(weight: int, share: Decimal) -> int:
    clamped = min(max(share, Decimal(0)), Decimal(1))
    return int((Decimal(weight) * clamped).to_integral_value(rounding=ROUND_HALF_UP))


def _ratio(value: Decimal) -> str:
    return str(value.quantize(_RATIO, rounding=ROUND_HALF_UP))


def band_for(score: int, rules: HealthRules | None = None) -> Band:
    config = rules or health_rules()
    return next(band for band in config.bands if score >= band.min)


def compute_health(inputs: HealthInputs, rules: HealthRules | None = None) -> HealthScore:
    config = rules or health_rules()
    w = config.weights
    savings_rate = inputs.savings / inputs.income if inputs.income > 0 else Decimal(0)
    # With no income, any EMI is a full burden and no EMI none (as readiness's debt load).
    if inputs.income > 0:
        emi_ratio = inputs.monthly_emis / inputs.income
    else:
        emi_ratio = Decimal(1 if inputs.monthly_emis > 0 else 0)
    full_months = config.emergency_fund_full_at_months
    months = inputs.liquid / inputs.average_spending if inputs.average_spending > 0 else full_months
    shortfall = max(inputs.due_before_salary - inputs.liquid, Decimal(0))
    covered = Decimal(1) - min(shortfall / max(inputs.due_before_salary, Decimal(1)), Decimal(1))
    parts = (
        HealthPart(
            "savings_rate",
            LABELS["savings_rate"],
            _points(w["savings_rate"], savings_rate / config.savings_rate_full_at),
            w["savings_rate"],
            {"savings_rate": _ratio(savings_rate), "full_at": str(config.savings_rate_full_at)},
        ),
        HealthPart(
            "emi_burden",
            LABELS["emi_burden"],
            _points(w["emi_burden"], Decimal(1) - emi_ratio / config.emi_burden_zero_at),
            w["emi_burden"],
            {"emi_to_income": _ratio(emi_ratio), "zero_at": str(config.emi_burden_zero_at)},
        ),
        HealthPart(
            "emergency_fund",
            LABELS["emergency_fund"],
            _points(w["emergency_fund"], months / full_months),
            w["emergency_fund"],
            {"months": str(months.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)), "full_at": str(full_months)},
        ),
        HealthPart(
            "cash_before_salary",
            LABELS["cash_before_salary"],
            w["cash_before_salary"] if shortfall <= 0 else _points(w["cash_before_salary"], covered),
            w["cash_before_salary"],
            {"due_before_salary": str(inputs.due_before_salary), "shortfall": str(shortfall)},
        ),
    )
    score = sum(part.points for part in parts)
    band = band_for(score, config)
    return HealthScore(score=score, band=band.band, label=band.label, parts=parts)
