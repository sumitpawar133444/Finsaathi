"""Savings-goal maths (M10), ported from v1's computeGoal (services/api/src/goals.ts). Exact decimals, no LLM.

- remaining = max(target - saved, 0)
- progress_pct = min(round(saved / target x 100), 100), halves rounded up
- months_left = whole calendar months from today to the target date (0 once it is under a month away)
- required_monthly = remaining / months_left rounded up to the next rounding step (config/rules/goals.yaml); the
  whole remaining amount when months_left is 0; 0 when nothing remains; None without a target date
- expected_completion = today + ceil(remaining / contribution) months, for active goals with a contribution above 0;
  today when nothing remains; None when that lands past the year 9999
- on_track = contribution >= required_monthly, None when either is missing (or the contribution is 0)
"""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Final

from core.rules import RuleFileError, load_rule_file

GOAL_TYPES: Final = (
    "emergency_fund",
    "home",
    "vehicle",
    "education",
    "wedding",
    "travel",
    "retirement",
    "debt_repayment",
    "custom",
)
GOAL_PRIORITIES: Final = ("high", "medium", "low")
GOAL_STATUSES: Final = ("active", "paused", "completed")
RULES_SOURCE: Final = "config/rules/goals.yaml"
ENGINE: Final = "core.decision.goals"
PAISE: Final = Decimal("0.01")


@dataclass(frozen=True)
class GoalRules:
    max_amount: Decimal
    max_goals_per_user: int
    rounding_step: Decimal


def parse_rules(data: dict[str, object]) -> GoalRules:
    try:
        rules = GoalRules(
            max_amount=Decimal(str(data["max_amount"])),
            max_goals_per_user=int(str(data["max_goals_per_user"])),
            rounding_step=Decimal(str(data["rounding_step"])),
        )
    except (KeyError, ValueError, ArithmeticError) as error:
        raise RuleFileError(f"goals.yaml: {error}") from None
    if rules.max_amount <= 0 or rules.max_goals_per_user <= 0 or rules.rounding_step <= 0:
        raise RuleFileError("goals.yaml: max_amount, max_goals_per_user and rounding_step must be positive")
    return rules


@lru_cache
def goal_rules() -> GoalRules:
    return parse_rules(load_rule_file("goals"))


@dataclass(frozen=True)
class GoalNumbers:
    remaining: Decimal
    progress_pct: int
    months_left: int | None
    required_monthly: Decimal | None
    expected_completion: date | None
    on_track: bool | None


def months_between(start: date, end: date) -> int:
    """Whole calendar months from `start` to `end`; a month only counts once its day is reached. Never negative."""
    months = (end.year - start.year) * 12 + (end.month - start.month) - (0 if end.day >= start.day else 1)
    return max(months, 0)


def add_months(start: date, months: int) -> date:
    """`start` plus whole months; a day past the end of the target month lands on its last day (31 Jan + 1 = 28 Feb)."""
    index = start.year * 12 + start.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def remaining_of(target: Decimal, saved: Decimal) -> Decimal:
    return max(target - saved, Decimal(0)).quantize(PAISE)


def progress_pct(target: Decimal, saved: Decimal) -> int:
    if target <= 0:
        return 0
    return min(int((saved / target * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)), 100)


def required_monthly(remaining: Decimal, months_left: int | None, step: Decimal | None = None) -> Decimal | None:
    if remaining <= 0:
        return Decimal(0).quantize(PAISE)
    if months_left is None:
        return None
    if months_left == 0:
        return remaining.quantize(PAISE)
    step = step or goal_rules().rounding_step
    steps = (remaining / months_left / step).to_integral_value(rounding=ROUND_CEILING)
    return (steps * step).quantize(PAISE)


def compute_goal(
    *,
    target: Decimal,
    saved: Decimal,
    target_date: date | None,
    contribution: Decimal | None,
    status: str,
    today: date,
    step: Decimal | None = None,
) -> GoalNumbers:
    remaining = remaining_of(target, saved)
    months_left = months_between(today, target_date) if target_date else None
    required = required_monthly(remaining, months_left, step)
    expected: date | None = None
    if remaining == 0:
        expected = today
    elif contribution and contribution > 0 and status == "active":
        months = int((remaining / contribution).to_integral_value(rounding=ROUND_CEILING))
        # Past year 9999 (₹100 crore at ₹100 a month) there is no meaningful date to show.
        if months <= (date.max.year - today.year) * 12:
            expected = add_months(today, months)
    on_track = None if required is None or not contribution else contribution >= required
    return GoalNumbers(
        remaining=remaining,
        progress_pct=progress_pct(target, saved),
        months_left=months_left,
        required_monthly=required,
        expected_completion=expected,
        on_track=on_track,
    )


def initial_status(target: Decimal, saved: Decimal) -> str:
    """A goal that is already funded when it is created starts completed."""
    return "completed" if saved >= target else "active"


@dataclass(frozen=True)
class GoalsTotals:
    active: int
    remaining: Decimal
    monthly_need: Decimal


def totals(goals: Iterable[tuple[str, GoalNumbers]]) -> GoalsTotals:
    """Across active goals: how many, how much is still to save, and the sum of their monthly needs (goals with a
    target date only; the rest have no monthly need)."""
    active = [numbers for status, numbers in goals if status == "active"]
    return GoalsTotals(
        active=len(active),
        remaining=sum((n.remaining for n in active), Decimal(0)).quantize(PAISE),
        monthly_need=sum((n.required_monthly or Decimal(0) for n in active), Decimal(0)).quantize(PAISE),
    )
