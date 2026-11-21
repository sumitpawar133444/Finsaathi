"""Budget plans (FinSaathi Coach C6): deterministic, rules in config/rules/budget.yaml.

- default amount for a category = its average monthly variable spend (core/signals/profile.py), rounded to the
  nearest step of the first band it falls in (halves round up); a category that rounds to nothing keeps one step;
- check: left over = income - fixed costs - plan total - goal contributions; the plan fits when the left over is at
  least `min_left_over`, otherwise the app warns (the plan is still saved: it is the user's call).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from core.rules import RuleFileError, load_rule_file

ENGINE: Final = "core.decision.budget"
RULES_SOURCE: Final = "config/rules/budget.yaml"
CENT: Final = Decimal("0.01")


@dataclass(frozen=True)
class Band:
    up_to: Decimal | None
    step: Decimal


@dataclass(frozen=True)
class BudgetRules:
    bands: tuple[Band, ...]
    max_amount: Decimal
    max_categories: int
    min_left_over: Decimal
    last_verified: str


def parse_rules(data: dict[str, Any]) -> BudgetRules:
    try:
        bands = tuple(
            Band(None if b.get("up_to") is None else Decimal(str(b["up_to"])), Decimal(str(b["step"])))
            for b in data["rounding"]
        )
        rules = BudgetRules(
            bands=bands,
            max_amount=Decimal(str(data["max_amount"])),
            max_categories=int(data["max_categories"]),
            min_left_over=Decimal(str(data["min_left_over"])),
            last_verified=str(data["last_verified"]),
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise RuleFileError(f"budget.yaml: {error!r}") from None
    if not bands or bands[-1].up_to is not None or any(b.up_to is None for b in bands[:-1]):
        raise RuleFileError("budget.yaml: rounding needs bounded bands and one open-ended last band")
    if any(b.step <= 0 for b in bands) or rules.max_amount <= 0 or rules.max_categories < 1:
        raise RuleFileError("budget.yaml: steps, max_amount and max_categories must be positive")
    return rules


@lru_cache
def budget_rules() -> BudgetRules:
    return parse_rules(load_rule_file("budget"))


def step_for(amount: Decimal, rules: BudgetRules) -> Decimal:
    return next(b.step for b in rules.bands if b.up_to is None or amount <= b.up_to)


def round_amount(amount: Decimal, rules: BudgetRules | None = None) -> Decimal:
    """The average rounded to the nearest step (halves up); never below one step for spending above zero."""
    config = rules or budget_rules()
    if amount <= 0:
        return Decimal(0).quantize(CENT)
    step = step_for(amount, config)
    rounded = (amount / step).quantize(Decimal(1), rounding=ROUND_HALF_UP) * step
    return max(rounded, step).quantize(CENT)


def default_plan(averages: Mapping[str, Decimal], rules: BudgetRules | None = None) -> dict[str, Decimal]:
    config = rules or budget_rules()
    return {name: round_amount(amount, config) for name, amount in averages.items() if amount > 0}


@dataclass(frozen=True)
class BudgetCheck:
    income: Decimal
    fixed: Decimal
    plan: Decimal
    goal_contributions: Decimal
    left_over: Decimal
    fits: bool


def check_plan(
    income: Decimal,
    fixed: Decimal,
    plan: Mapping[str, Decimal],
    goal_contributions: Decimal,
    rules: BudgetRules | None = None,
) -> BudgetCheck:
    config = rules or budget_rules()
    total = sum(plan.values(), Decimal(0)).quantize(CENT)
    left = (income - fixed - total - goal_contributions).quantize(CENT)
    return BudgetCheck(
        income=income.quantize(CENT),
        fixed=fixed.quantize(CENT),
        plan=total,
        goal_contributions=goal_contributions.quantize(CENT),
        left_over=left,
        fits=left >= config.min_left_over,
    )
