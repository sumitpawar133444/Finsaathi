from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from core.signals.context import Household, PolicyView, Stream, UserFinance
from core.signals.coverage_gap import CityBenchmark
from core.signals.readiness import ReadinessResult, compute_readiness
from tests.builders import account, daily_spend, finance, household, policy, stream

TODAY = date(2026, 12, 2)
PUNE = CityBenchmark("Pune", Decimal("300000"), Decimal("5000"))


def money(
    balance: str, monthly_essentials: str, *, emi: str | None = None, income: str | None = "92000"
) -> UserFinance:
    acct = account(balance)
    daily = Decimal(monthly_essentials) / 30
    streams: list[Stream] = []
    if income:
        streams.append(stream(acct, "CREDIT", income, 7, date(2026, 11, 7), category="salary"))
    if emi:
        streams.append(stream(acct, "DEBIT", emi, 5, date(2026, 11, 5), category="emi", mode="NACH"))
    return finance([acct], streams, daily_spend(acct, str(daily), category="rent"))


def score(
    fin: UserFinance | None = None, policies: list[PolicyView] | None = None, home: Household | None = None
) -> ReadinessResult:
    return compute_readiness(
        fin or money("60000", "30000"), [policy()] if policies is None else policies, home or household(), PUNE, TODAY
    )


@pytest.mark.parametrize(("balance", "points"), [("0", "0"), ("90000", "15"), ("180000", "30"), ("270000", "30")])
def test_emergency_fund_is_linear_up_to_six_months(balance: str, points: str) -> None:
    component = score(money(balance, "30000")).components["emergency_fund"]
    assert component.points == Decimal(points)


def test_emergency_fund_counts_only_essential_categories() -> None:
    acct = account("60000")
    fin = finance([acct], [], daily_spend(acct, "1000", category="food"))
    assert score(fin).components["emergency_fund"].points == Decimal(30)  # dining out is not essential


@pytest.mark.parametrize(
    ("emi", "points"), [(None, "20"), ("27600", "20"), ("41400", "10"), ("55200", "0"), ("80000", "0")]
)
def test_debt_load_is_full_at_30_percent_and_zero_at_60(emi: str | None, points: str) -> None:
    assert score(money("60000", "30000", emi=emi)).components["debt_load"].points == Decimal(points)


def test_debt_without_income_scores_zero() -> None:
    assert score(money("60000", "30000", emi="5000", income=None)).components["debt_load"].points == 0


@pytest.mark.parametrize(
    ("built", "points"),
    [
        (policy("300000"), "30"),
        (policy("150000"), "15"),
        (policy("300000", cap_type="percent_of_sum_insured", cap_value="1"), "18"),  # 3,000/day vs 5,000 typical
        (policy("300000", cap_type="fixed_per_day", cap_value="6000"), "30"),
        (policy("300000", copay="20"), "24"),
        (policy("300000", waiting={"maternity": {"months": 24, "completed": False}}), "27"),
        (policy("300000", clauses=(("5.1", "Cataract has a sub-limit of Rs 40,000."),)), "27"),
    ],
)
def test_health_cover_uses_effective_cover_and_penalties(built, points: str) -> None:  # type: ignore[no-untyped-def]
    assert score(policies=[built]).components["health_cover"].points == Decimal(points)


def test_health_cover_adds_up_family_policies_and_caps_at_full() -> None:
    assert score(policies=[policy("200000"), policy("200000")]).components["health_cover"].points == 30
    assert score(policies=[]).components["health_cover"].points == 0


def test_family_and_hygiene_checklists() -> None:
    full = score(home=household(circle=True, nominee=True, vault=2, consent=True))
    assert (full.components["family_preparedness"].points, full.components["protection_hygiene"].points) == (
        Decimal(10),
        Decimal(10),
    )
    bare = score(policies=[policy(renewal=None)], home=household(circle=False, nominee=False, vault=0, consent=False))
    assert (bare.components["family_preparedness"].points, bare.components["protection_hygiene"].points) == (
        Decimal(0),
        Decimal(3),
    )
    lapsed = score(policies=[policy(renewal=date(2026, 9, 1))])
    assert lapsed.components["protection_hygiene"].points == 7


def test_score_is_rounded_down_and_fixes_are_ranked() -> None:
    # Rahul's shape: 1.49 months of essentials, room-capped 3L policy, EMI 15% of income.
    result = compute_readiness(
        money("71000", "47499", emi="14200"),
        [policy("300000", cap_type="percent_of_sum_insured", cap_value="1", owner="Baba")],
        household(),
        PUNE,
        TODAY,
    )
    assert result.total == Decimal("62.47")
    assert result.score == 62
    assert [fix.text for fix in result.fixes] == ["add a health top-up", "build 1 more month of emergency fund"]
    assert [fix.gain for fix in result.fixes] == [Decimal(12), Decimal(5)]
    assert result.fixes[0].data["suggested_top_up_text"] == "₹1,20,000"


def test_a_perfect_household_scores_100_with_no_fixes() -> None:
    result = score(money("200000", "30000"), [policy("500000")], household(nominee=True))
    assert (result.score, result.fixes) == (100, [])
