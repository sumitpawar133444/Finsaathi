"""Savings-goal maths (core/decision/goals.py), ported from v1's computeGoal (services/api/src/goals.ts) and its tests
(services/api/test/conversation.test.ts, "goals and insights")."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from core.decision.goals import (
    GoalNumbers,
    add_months,
    compute_goal,
    goal_rules,
    initial_status,
    months_between,
    parse_rules,
    progress_pct,
    required_monthly,
    totals,
)
from core.rules import RuleFileError, load_rule_file

TODAY = date(2026, 12, 2)


def goal(
    target: str,
    saved: str,
    target_date: date | None = None,
    contribution: str | None = None,
    status: str = "active",
    today: date = TODAY,
) -> GoalNumbers:
    return compute_goal(
        target=Decimal(target),
        saved=Decimal(saved),
        target_date=target_date,
        contribution=None if contribution is None else Decimal(contribution),
        status=status,
        today=today,
    )


def test_v1_car_goal() -> None:
    # v1: target 10,00,000 by 2028-12-31 with 2,00,000 saved -> 8,00,000 left, 20%, a positive monthly need.
    numbers = goal("1000000", "200000", date(2028, 12, 31), today=date(2026, 11, 15))
    assert numbers.remaining == Decimal("800000.00")
    assert numbers.progress_pct == 20
    assert numbers.months_left == 25
    assert numbers.required_monthly == Decimal("32000.00")
    assert (numbers.expected_completion, numbers.on_track) == (None, None)


@pytest.mark.parametrize(
    ("start", "end", "months"),
    [
        (date(2026, 12, 2), date(2026, 12, 31), 0),
        (date(2026, 12, 2), date(2027, 1, 2), 1),
        (date(2026, 12, 2), date(2027, 1, 1), 0),
        (date(2026, 12, 2), date(2027, 12, 31), 12),
        (date(2026, 12, 2), date(2028, 12, 31), 24),
        (date(2026, 11, 15), date(2028, 12, 31), 25),
        (date(2026, 12, 31), date(2027, 2, 28), 1),
        (date(2026, 12, 2), date(2026, 1, 1), 0),
    ],
)
def test_months_between_counts_whole_months_and_never_goes_negative(start: date, end: date, months: int) -> None:
    assert months_between(start, end) == months


def test_add_months_rolls_years_and_clamps_to_the_month_end() -> None:
    assert add_months(date(2026, 12, 2), 46) == date(2030, 10, 2)
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2027, 12, 31), 2) == date(2028, 2, 29)
    assert add_months(date(2026, 12, 2), 0) == date(2026, 12, 2)


def test_without_a_date_there_is_no_monthly_need_or_on_track() -> None:
    numbers = goal("100000", "25000", None, "5000")
    assert (numbers.months_left, numbers.required_monthly, numbers.on_track) == (None, None, None)
    assert numbers.expected_completion == date(2028, 3, 2), "75,000 / 5,000 = 15 months"


def test_under_a_month_left_needs_the_whole_remaining_amount() -> None:
    numbers = goal("50000", "10000", date(2026, 12, 31), "5000")
    assert numbers.months_left == 0
    assert numbers.required_monthly == Decimal("40000.00")
    assert numbers.on_track is False


def test_monthly_need_is_rounded_up_to_the_next_hundred() -> None:
    # 6,80,000 over 24 months is 28,333.33 a month: rounding up keeps the goal on time.
    assert required_monthly(Decimal("680000"), 24) == Decimal("28400.00")
    assert required_monthly(Decimal("90000"), 12) == Decimal("7500.00"), "exact multiples stay put"
    assert required_monthly(Decimal("101"), 1) == Decimal("200.00")
    assert required_monthly(Decimal("1000"), 3, Decimal("500")) == Decimal("500.00")
    assert required_monthly(Decimal("0"), 12) == Decimal("0.00")
    assert required_monthly(Decimal("0"), None) == Decimal("0.00"), "nothing left needs nothing, date or not"
    assert required_monthly(Decimal("250.50"), 0) == Decimal("250.50")


def test_a_funded_goal_is_done_today() -> None:
    numbers = goal("100000", "120000", date(2028, 12, 31), "5000", status="completed")
    assert numbers.remaining == Decimal("0.00")
    assert numbers.progress_pct == 100
    assert numbers.required_monthly == Decimal("0.00")
    assert numbers.expected_completion == TODAY
    assert numbers.on_track is True


@pytest.mark.parametrize(
    ("contribution", "on_track"),
    [("7500", True), ("8000", True), ("7499", False), (None, None), ("0", None)],
)
def test_on_track_compares_the_contribution_with_the_monthly_need(
    contribution: str | None, on_track: bool | None
) -> None:
    numbers = goal("150000", "60000", date(2027, 12, 31), contribution)
    assert numbers.required_monthly == Decimal("7500.00")
    assert numbers.on_track is on_track


def test_expected_completion_only_for_active_goals_with_a_contribution() -> None:
    assert goal("150000", "60000", date(2027, 12, 31), "8000").expected_completion == date(2027, 12, 2)
    assert goal("800000", "120000", date(2028, 12, 31), "15000").expected_completion == date(2030, 10, 2)
    assert goal("150000", "60000", date(2027, 12, 31), "8000", status="paused").expected_completion is None
    assert goal("150000", "60000", date(2027, 12, 31), "0").expected_completion is None
    assert goal("150000", "60000", date(2027, 12, 31)).expected_completion is None


def test_a_finish_beyond_the_calendar_has_no_date() -> None:
    assert goal("1000000000", "0", None, "1").expected_completion is None
    assert goal("1000000000", "0", None, "100000").expected_completion == date(2860, 4, 2), "10,000 months"


def test_progress_rounds_halves_up_and_stops_at_100() -> None:
    assert progress_pct(Decimal("8"), Decimal("1")) == 13, "12.5% rounds up, like JavaScript's Math.round"
    assert progress_pct(Decimal("3"), Decimal("1")) == 33
    assert progress_pct(Decimal("100"), Decimal("250")) == 100
    assert progress_pct(Decimal("0"), Decimal("10")) == 0
    assert progress_pct(Decimal("100"), Decimal("0")) == 0


def test_a_goal_already_funded_at_creation_starts_completed() -> None:
    assert initial_status(Decimal("100"), Decimal("100")) == "completed"
    assert initial_status(Decimal("100"), Decimal("150")) == "completed"
    assert initial_status(Decimal("100"), Decimal("99.99")) == "active"


def test_totals_cover_active_goals_only() -> None:
    emergency = goal("150000", "60000", date(2027, 12, 31), "8000")
    car = goal("800000", "120000", date(2028, 12, 31), "15000")
    undated = goal("50000", "0")
    paused = goal("100000", "0", date(2027, 12, 31), status="paused")
    result = totals([("active", emergency), ("active", car), ("active", undated), ("paused", paused)])
    assert result.active == 3
    assert result.remaining == Decimal("820000.00")
    assert result.monthly_need == Decimal("35900.00"), "7,500 + 28,400; the undated goal has no monthly need"
    assert totals([]).monthly_need == Decimal("0.00")


def test_limits_come_from_config_with_a_source() -> None:
    data = load_rule_file("goals")
    assert data["source"] and data["last_verified"]
    rules = goal_rules()
    assert (rules.max_amount, rules.max_goals_per_user, rules.rounding_step) == (
        Decimal(1_000_000_000),
        20,
        Decimal(100),
    )


def test_bad_limits_are_refused() -> None:
    with pytest.raises(RuleFileError):
        parse_rules({"max_amount": 0, "max_goals_per_user": 20, "rounding_step": 100})
    with pytest.raises(RuleFileError):
        parse_rules({"max_amount": 100, "max_goals_per_user": 20})
    with pytest.raises(RuleFileError):
        parse_rules({"max_amount": "lots", "max_goals_per_user": 20, "rounding_step": 100})
