"""Financial health score (core/signals/health.py), with v1's weights and bands (services/api/src/insights.ts)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from core.signals.health import HealthInputs, band_for, compute_health, health_rules


def inputs(**changes: str) -> HealthInputs:
    base = {
        "income": "100000",
        "savings": "20000",
        "monthly_emis": "0",
        "liquid": "600000",
        "average_spending": "100000",
        "due_before_salary": "10000",
    }
    base.update(changes)
    return HealthInputs(**{key: Decimal(value) for key, value in base.items()})


def points(result: object) -> dict[str, int]:
    return {part.key: part.points for part in result.parts}  # type: ignore[attr-defined]


def test_weights_and_bands_come_from_config() -> None:
    rules = health_rules()
    assert rules.weights == {"savings_rate": 30, "emi_burden": 25, "emergency_fund": 25, "cash_before_salary": 20}
    assert (rules.savings_rate_full_at, rules.emi_burden_zero_at) == (Decimal("0.20"), Decimal("0.40"))
    assert [(b.min, b.label) for b in rules.bands] == [(75, "Healthy"), (50, "Fair"), (0, "Needs attention")]


def test_full_marks() -> None:
    result = compute_health(inputs())
    assert (result.score, result.band, result.label) == (100, "healthy", "Healthy")
    assert points(result) == {"savings_rate": 30, "emi_burden": 25, "emergency_fund": 25, "cash_before_salary": 20}


def test_each_part_scales_like_v1() -> None:
    # Savings 10% of income: half of 30. EMIs 20% of income: half of 25. Three months held: half of 25.
    result = compute_health(inputs(savings="10000", monthly_emis="20000", liquid="300000"))
    assert points(result) == {"savings_rate": 15, "emi_burden": 13, "emergency_fund": 13, "cash_before_salary": 20}
    assert result.score == 61 and result.band == "fair"


def test_negative_savings_and_heavy_emis_score_zero() -> None:
    result = compute_health(inputs(savings="-5000", monthly_emis="45000"))
    assert points(result)["savings_rate"] == 0
    assert points(result)["emi_burden"] == 0


def test_cash_before_salary_counts_the_share_covered() -> None:
    # Rs 10,000 due before salary, Rs 2,500 in the bank: 75% short, so 20 x 0.25 = 5 points.
    result = compute_health(inputs(liquid="2500", due_before_salary="10000"))
    assert points(result)["cash_before_salary"] == 5
    part = next(p for p in result.parts if p.key == "cash_before_salary")
    assert part.measure["shortfall"] == "7500"


def test_no_income_and_no_spending() -> None:
    result = compute_health(inputs(income="0", savings="0", monthly_emis="500", average_spending="0"))
    assert points(result)["savings_rate"] == 0
    assert points(result)["emi_burden"] == 0, "any EMI without income is a full burden"
    assert points(result)["emergency_fund"] == 25, "nothing spent: the cushion is not the problem"


@pytest.mark.parametrize(
    ("score", "band"),
    [(100, "healthy"), (75, "healthy"), (74, "fair"), (50, "fair"), (49, "needs_attention"), (0, "needs_attention")],
)
def test_bands(score: int, band: str) -> None:
    assert band_for(score).band == band
