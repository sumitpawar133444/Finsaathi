"""What-if scenarios and the goal planner (FinSaathi Coach C7): deterministic, exact decimals, no LLM. Rules in
config/rules/plan.yaml.

Months: month 0 is the current month; the projection shows months 1..horizon (next month onwards). A change "from"
month k applies to every month from k; a one-off in month 0 comes out of today's bank balance.

Each month, for the baseline (no scenario) and the scenario:
- income, fixed costs (by stream and category), variable spending (the budget plan, by category), one-offs and paused
  subscriptions give free cash = income - fixed - variable - one-offs + paused subscriptions;
- goal money: each active goal gets its monthly contribution (the user's, or a contribution_change) until it is
  funded. The scenario's change in free cash against the baseline then moves goal money (config allocation):
  more free cash goes to the first goal in order (or the goal named by `allocate_to`) until it is funded, then the
  next; less free cash comes out of the last goal first, then the one before it, then the bank balance;
- whatever free cash is not put towards a goal stays in the bank, and so does emergency-fund goal money: bank
  balance(k) = bank balance(k - 1) + unallocated(k) + emergency-fund contributions(k);
- emergency-fund months(k) = bank balance(k) / essential spend(k) (core/signals/profile.py).
Goals: the required monthly amount is core/decision/goals.py compute_goal's; the finish date is today plus the
months until the contributions add up to what remains (as compute_goal), and past the horizon the last month's
contribution carries on (core/decision/afford.py months_to_finish). With constant contributions this equals
compute_goal's expected completion. The change against the baseline is in whole months.

The 30-day view re-runs core/signals/what_if.py's day-by-day projection with the scenario applied to its expected
items (salary, recurring bills) and to the daily spend. It shows the 30 days from today: a balance from an earlier
day is carried forward to today first.

The planner finds, for one goal, the cheapest set of category cuts (fewest rupees a month, then fewest categories,
then the smallest cut) that lifts its contribution to the required monthly amount: every combination of up to
`max_categories` allowed categories, each cut in `step_pct` steps up to its cap. It is modelling, never advice.
"""

from __future__ import annotations

import itertools
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from core.decision.afford import months_to_finish
from core.decision.goals import add_months, compute_goal, remaining_of
from core.rules import RuleFileError, load_rule_file
from core.signals import what_if as forecast
from core.signals.profile import emergency_months

ENGINE: Final = "core.decision.scenarios"
RULES_SOURCE: Final = "config/rules/plan.yaml"
SCENARIO_TYPES: Final = (
    "category_change",
    "fixed_cost_change",
    "income_change",
    "one_off",
    "contribution_change",
    "pause_subscription",
)
LANGUAGES: Final = ("en", "hi", "mr")
CENT: Final = Decimal("0.01")
HUNDRED: Final = Decimal(100)
_DAYS_PER_MONTH: Final = Decimal(30)


class ScenarioError(ValueError):
    pass


# --- rules ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PlanRules:
    horizon_months: int
    max_horizon_months: int
    max_scenarios: int
    max_saved_scenarios: int
    pct_min: Decimal
    pct_max: Decimal
    max_amount: Decimal
    priority_order: tuple[str, ...]
    step_pct: Decimal
    default_cap_pct: Decimal
    caps_pct: dict[str, Decimal]
    never_cut: frozenset[str]
    max_categories: int
    disclosure: dict[str, str]
    last_verified: str

    def cap_for(self, category: str) -> Decimal:
        if category in self.never_cut:
            return Decimal(0)
        return self.caps_pct.get(category, self.default_cap_pct)


def parse_rules(data: dict[str, Any]) -> PlanRules:
    try:
        planner = data["planner"]
        disclosure = {lang: str(data["disclosure"][lang]) for lang in LANGUAGES}
        rules = PlanRules(
            horizon_months=int(data["horizon_months"]),
            max_horizon_months=int(data["max_horizon_months"]),
            max_scenarios=int(data["max_scenarios"]),
            max_saved_scenarios=int(data["max_saved_scenarios"]),
            pct_min=Decimal(str(data["pct_min"])),
            pct_max=Decimal(str(data["pct_max"])),
            max_amount=Decimal(str(data["max_amount"])),
            priority_order=tuple(str(p) for p in data["allocation"]["priority_order"]),
            step_pct=Decimal(str(planner["step_pct"])),
            default_cap_pct=Decimal(str(planner["default_cap_pct"])),
            caps_pct={str(k): Decimal(str(v)) for k, v in (planner.get("caps_pct") or {}).items()},
            never_cut=frozenset(str(c) for c in planner["never_cut"]),
            max_categories=int(planner["max_categories"]),
            disclosure=disclosure,
            last_verified=str(data["last_verified"]),
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise RuleFileError(f"plan.yaml: {error!r}") from None
    if not 0 < rules.horizon_months <= rules.max_horizon_months:
        raise RuleFileError("plan.yaml: need 0 < horizon_months <= max_horizon_months")
    if not rules.pct_min < 0 < rules.pct_max or rules.max_amount <= 0:
        raise RuleFileError("plan.yaml: need pct_min < 0 < pct_max and a positive max_amount")
    caps = [rules.default_cap_pct, *rules.caps_pct.values()]
    if rules.step_pct <= 0 or any(not 0 <= cap <= 100 for cap in caps) or rules.max_categories < 1:
        raise RuleFileError("plan.yaml: step_pct > 0, caps within 0..100 and max_categories >= 1")
    if any(not text.strip() for text in disclosure.values()):
        raise RuleFileError("plan.yaml: disclosure needs text in every language")
    return rules


@lru_cache
def plan_rules() -> PlanRules:
    return parse_rules(load_rule_file("plan"))


def _q(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _scaled(value: Decimal, pct: Decimal) -> Decimal:
    return _q(value * (HUNDRED + pct) / HUNDRED)


# --- scenarios ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CategoryChange:
    category: str
    pct: Decimal
    from_month: int = 0
    type: str = field(default="category_change", init=False)


@dataclass(frozen=True)
class FixedCostChange:
    category: str | None
    stream_id: str | None
    amount: Decimal | None = None
    delta: Decimal | None = None
    pct: Decimal | None = None
    from_month: int = 0
    type: str = field(default="fixed_cost_change", init=False)


@dataclass(frozen=True)
class IncomeChange:
    pct: Decimal | None = None
    delta: Decimal | None = None
    amount: Decimal | None = None
    from_month: int = 0
    type: str = field(default="income_change", init=False)


@dataclass(frozen=True)
class OneOff:
    amount: Decimal
    month: int
    label: str | None = None
    income: bool = False
    type: str = field(default="one_off", init=False)


@dataclass(frozen=True)
class ContributionChange:
    goal_id: str
    amount: Decimal
    type: str = field(default="contribution_change", init=False)


@dataclass(frozen=True)
class PauseSubscription:
    subscription_id: str
    from_month: int = 0
    type: str = field(default="pause_subscription", init=False)


Scenario = CategoryChange | FixedCostChange | IncomeChange | OneOff | ContributionChange | PauseSubscription


def _pct(value: Decimal, rules: PlanRules) -> Decimal:
    if not rules.pct_min <= value <= rules.pct_max:
        raise ScenarioError(f"A change must be between {rules.pct_min}% and {rules.pct_max}%.")
    return Decimal(value)


def _amount(value: Decimal, rules: PlanRules, *, signed: bool = False) -> Decimal:
    if abs(value) > rules.max_amount or (not signed and value < 0):
        raise ScenarioError(f"Amounts must be between 0 and {rules.max_amount}.")
    return _q(Decimal(value))


def _month(value: int) -> int:
    if value < 0:
        raise ScenarioError("A scenario can't start in the past.")
    return value


def _one_of(**values: Decimal | None) -> None:
    given = [name for name, value in values.items() if value is not None]
    if len(given) != 1:
        raise ScenarioError(f"Give exactly one of {', '.join(values)}.")


def category_change(category: str, pct: Decimal, from_month: int = 0, rules: PlanRules | None = None) -> Scenario:
    config = rules or plan_rules()
    return CategoryChange(category.strip().lower(), _pct(pct, config), _month(from_month))


def fixed_cost_change(
    *,
    category: str | None = None,
    stream_id: str | None = None,
    amount: Decimal | None = None,
    delta: Decimal | None = None,
    pct: Decimal | None = None,
    from_month: int = 0,
    rules: PlanRules | None = None,
) -> Scenario:
    config = rules or plan_rules()
    if (category is None) == (stream_id is None):
        raise ScenarioError("Name either a fixed-cost category or a recurring payment.")
    _one_of(amount=amount, delta=delta, pct=pct)
    return FixedCostChange(
        category=category.strip().lower() if category else None,
        stream_id=stream_id,
        amount=None if amount is None else _amount(amount, config),
        delta=None if delta is None else _amount(delta, config, signed=True),
        pct=None if pct is None else _pct(pct, config),
        from_month=_month(from_month),
    )


def income_change(
    *,
    pct: Decimal | None = None,
    delta: Decimal | None = None,
    amount: Decimal | None = None,
    from_month: int = 0,
    rules: PlanRules | None = None,
) -> Scenario:
    config = rules or plan_rules()
    _one_of(pct=pct, delta=delta, amount=amount)
    return IncomeChange(
        pct=None if pct is None else _pct(pct, config),
        delta=None if delta is None else _amount(delta, config, signed=True),
        amount=None if amount is None else _amount(amount, config),
        from_month=_month(from_month),
    )


def one_off(
    amount: Decimal, month: int, *, label: str | None = None, income: bool = False, rules: PlanRules | None = None
) -> Scenario:
    config = rules or plan_rules()
    value = _amount(amount, config)
    if value <= 0:
        raise ScenarioError("A one-off needs an amount above 0.")
    return OneOff(value, _month(month), (label or "").strip()[:80] or None, income)


def contribution_change(goal_id: str, amount: Decimal, rules: PlanRules | None = None) -> Scenario:
    return ContributionChange(str(goal_id), _amount(amount, rules or plan_rules()))


def pause_subscription(subscription_id: str, from_month: int = 0) -> Scenario:
    return PauseSubscription(str(subscription_id), _month(from_month))


def scenario_dict(scenario: Scenario) -> dict[str, Any]:
    """A scenario as JSON (amounts as decimal strings), the shape the API takes."""
    out: dict[str, Any] = {"type": scenario.type}
    for key, value in scenario.__dict__.items():
        if key == "type" or value is None or (key == "income" and value is False):
            continue
        out[key] = str(value) if isinstance(value, Decimal) else value
    return out


# --- inputs ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FixedItem:
    id: str
    label: str
    category: str
    amount: Decimal


@dataclass(frozen=True)
class SubscriptionItem:
    id: str
    label: str
    category: str | None
    monthly: Decimal
    amount: Decimal
    next_expected: date | None = None


@dataclass(frozen=True)
class PlanGoal:
    id: str
    name: str
    type: str
    target: Decimal
    saved: Decimal
    contribution: Decimal
    target_date: date | None
    priority: str
    status: str = "active"


@dataclass(frozen=True)
class PlanInputs:
    today: date
    income: Decimal
    fixed: tuple[FixedItem, ...]
    variable: dict[str, Decimal]
    liquid: Decimal
    essential_categories: frozenset[str]
    goals: tuple[PlanGoal, ...] = ()
    subscriptions: tuple[SubscriptionItem, ...] = ()

    def goal(self, goal_id: str) -> PlanGoal | None:
        return next((g for g in self.goals if g.id == goal_id), None)

    @property
    def fixed_categories(self) -> set[str]:
        return {item.category for item in self.fixed}


def validate(inputs: PlanInputs, scenarios: Sequence[Scenario], rules: PlanRules | None = None) -> None:
    """Every scenario names something the profile holds (a category, a payment, a goal, a subscription)."""
    config = rules or plan_rules()
    if len(scenarios) > config.max_scenarios:
        raise ScenarioError(f"Up to {config.max_scenarios} changes at a time.")
    for scenario in scenarios:
        if isinstance(scenario, CategoryChange):
            if scenario.category not in inputs.variable and scenario.category not in inputs.fixed_categories:
                raise ScenarioError(f"No spending on {scenario.category} in your plan or fixed costs.")
        elif isinstance(scenario, FixedCostChange):
            if scenario.stream_id is not None and scenario.stream_id not in {i.id for i in inputs.fixed}:
                raise ScenarioError(f"Unknown recurring payment {scenario.stream_id}.")
            if (
                scenario.category is not None
                and scenario.category not in inputs.fixed_categories
                and scenario.amount is None
            ):
                raise ScenarioError(f"No fixed cost for {scenario.category}; give its new amount instead.")
        elif isinstance(scenario, ContributionChange):
            goal = inputs.goal(scenario.goal_id)
            if goal is None or goal.status != "active":
                raise ScenarioError(f"Unknown or inactive goal {scenario.goal_id}.")
        elif isinstance(scenario, PauseSubscription) and scenario.subscription_id not in {
            s.id for s in inputs.subscriptions
        }:
            raise ScenarioError(f"Unknown subscription {scenario.subscription_id}.")


# --- the month-by-month projection ----------------------------------------------------------------------------


@dataclass(frozen=True)
class MonthRow:
    index: int
    month: date
    income: Decimal
    fixed: Decimal
    variable: Decimal
    one_off: Decimal
    paused: Decimal
    free_cash: Decimal
    contributions: Decimal
    unallocated: Decimal
    liquid: Decimal
    essential: Decimal
    emergency_months: Decimal | None


@dataclass(frozen=True)
class GoalPath:
    goal_id: str
    months: int | None
    completion: date | None
    contributions: tuple[Decimal, ...]
    monthly_after: Decimal


@dataclass(frozen=True)
class Projection:
    opening_liquid: Decimal
    months: tuple[MonthRow, ...]
    goals: dict[str, GoalPath]


@dataclass(frozen=True)
class _Money:
    income: Decimal
    fixed: dict[str, Decimal]
    variable: dict[str, Decimal]
    one_off: Decimal
    paused: Decimal

    @property
    def free(self) -> Decimal:
        spent = sum(self.fixed.values(), Decimal(0)) + sum(self.variable.values(), Decimal(0)) + self.one_off
        return _q(self.income - spent + self.paused)

    def essential(self, essentials: frozenset[str]) -> Decimal:
        return _q(
            sum((v for k, v in self.fixed.items() if k in essentials), Decimal(0))
            + sum((v for k, v in self.variable.items() if k in essentials), Decimal(0))
        )


def _apply_change(value: Decimal, *, amount: Decimal | None, delta: Decimal | None, pct: Decimal | None) -> Decimal:
    if amount is not None:
        return amount
    if delta is not None:
        return max(_q(value + delta), Decimal(0))
    assert pct is not None
    return max(_scaled(value, pct), Decimal(0))


def month_money(inputs: PlanInputs, scenarios: Sequence[Scenario], k: int) -> _Money:
    """Income, fixed costs and variable spending by category, one-offs and paused subscriptions in month k."""
    income = inputs.income
    items = {item.id: item.amount for item in inputs.fixed}
    category_of = {item.id: item.category for item in inputs.fixed}
    for s in scenarios:
        if isinstance(s, FixedCostChange) and s.stream_id is not None and s.from_month <= k:
            items[s.stream_id] = _apply_change(items[s.stream_id], amount=s.amount, delta=s.delta, pct=s.pct)
    fixed: dict[str, Decimal] = {}
    for item_id, amount in items.items():
        fixed[category_of[item_id]] = fixed.get(category_of[item_id], Decimal(0)) + amount
    variable = dict(inputs.variable)
    one_offs = paused = Decimal(0)
    for s in scenarios:
        if isinstance(s, IncomeChange) and s.from_month <= k:
            income = _apply_change(income, amount=s.amount, delta=s.delta, pct=s.pct)
        elif isinstance(s, FixedCostChange) and s.category is not None and s.from_month <= k:
            fixed[s.category] = _apply_change(
                fixed.get(s.category, Decimal(0)), amount=s.amount, delta=s.delta, pct=s.pct
            )
        elif isinstance(s, CategoryChange) and s.from_month <= k:
            target = variable if s.category in variable else fixed
            target[s.category] = max(_scaled(target[s.category], s.pct), Decimal(0))
        elif isinstance(s, OneOff) and s.month == k:
            one_offs += -s.amount if s.income else s.amount
        elif isinstance(s, PauseSubscription) and s.from_month <= k:
            sub = next(x for x in inputs.subscriptions if x.id == s.subscription_id)
            paused += sub.monthly
    return _Money(_q(income), fixed, variable, _q(one_offs), _q(paused))


def goal_order(goals: Iterable[PlanGoal], rules: PlanRules | None = None) -> list[PlanGoal]:
    config = rules or plan_rules()
    rank = {name: i for i, name in enumerate(config.priority_order)}
    return sorted(
        (g for g in goals if g.status == "active" and remaining_of(g.target, g.saved) > 0),
        key=lambda g: (rank.get(g.priority, len(rank)), g.target_date or date.max, g.name, g.id),
    )


def _finish(today: date, months: int | None) -> date | None:
    if months is None or months > (date.max.year - today.year - 1) * 12:
        return None
    return add_months(today, months)


def project(
    inputs: PlanInputs,
    scenarios: Sequence[Scenario],
    horizon: int,
    *,
    allocate_to: str | None = None,
    rules: PlanRules | None = None,
) -> Projection:
    config = rules or plan_rules()
    order = goal_order(inputs.goals, config)
    base_contrib = {g.id: g.contribution for g in order}
    for s in scenarios:
        if isinstance(s, ContributionChange) and s.goal_id in base_contrib:
            base_contrib[s.goal_id] = s.amount
    left = {g.id: remaining_of(g.target, g.saved) for g in order}
    done: dict[str, int] = {}
    paid: dict[str, list[Decimal]] = {g.id: [] for g in order}
    liquid = inputs.liquid - month_money(inputs, scenarios, 0).one_off
    opening = _q(liquid)
    rows = []
    emergency = {g.id for g in order if g.type == "emergency_fund"}
    first = [allocate_to] if allocate_to in left else []
    for k in range(1, horizon + 1):
        money = month_money(inputs, scenarios, k)
        base_money = month_money(inputs, (), k)
        contrib = {gid: min(base_contrib[gid], left[gid]) for gid in left}
        delta = money.free - base_money.free
        if delta > 0:
            for gid in [*first, *(g.id for g in order if g.id not in first)]:
                add = min(delta, left[gid] - contrib[gid])
                contrib[gid] += add
                delta -= add
        elif delta < 0:
            for g in reversed(order):
                take = min(-delta, contrib[g.id])
                contrib[g.id] -= take
                delta += take
        for gid, amount in contrib.items():
            left[gid] -= amount
            paid[gid].append(amount)
            if left[gid] <= 0 and gid not in done:
                done[gid] = k
        total = sum(contrib.values(), Decimal(0))
        unallocated = money.free - total
        liquid += unallocated + sum((contrib[gid] for gid in emergency), Decimal(0))
        essential = money.essential(inputs.essential_categories)
        rows.append(
            MonthRow(
                index=k,
                month=add_months(inputs.today.replace(day=1), k),
                income=money.income,
                fixed=_q(sum(money.fixed.values(), Decimal(0))),
                variable=_q(sum(money.variable.values(), Decimal(0))),
                one_off=money.one_off,
                paused=money.paused,
                free_cash=money.free,
                contributions=_q(total),
                unallocated=_q(unallocated),
                liquid=_q(liquid),
                essential=essential,
                emergency_months=emergency_months(_q(liquid), essential),
            )
        )
    goals = {}
    for g in order:
        months: int | None = done.get(g.id)
        last = paid[g.id][-1] if paid[g.id] else Decimal(0)
        if months is None and left[g.id] > 0 and last > 0:
            months = horizon + months_to_finish(left[g.id], last, last, 0)
        goals[g.id] = GoalPath(g.id, months, _finish(inputs.today, months), tuple(paid[g.id]), last)
    return Projection(opening, tuple(rows), goals)


@dataclass(frozen=True)
class GoalComparison:
    goal: PlanGoal
    required_monthly: Decimal | None
    baseline: GoalPath
    scenario: GoalPath

    @property
    def delta_months(self) -> int | None:
        if self.baseline.months is None or self.scenario.months is None:
            return None
        return self.scenario.months - self.baseline.months

    def on_track(self, path: GoalPath) -> bool | None:
        if self.goal.target_date is None:
            return None
        return path.completion is not None and path.completion <= self.goal.target_date

    @property
    def compare_index(self) -> int:
        """The month (0 = month 1) whose goal money the row shows: the first the scenario changes, else month 1."""
        pairs = zip(self.baseline.contributions, self.scenario.contributions, strict=True)
        return next((i for i, (b, s) in enumerate(pairs) if b != s), 0)

    def monthly(self, path: GoalPath) -> Decimal:
        """What goes to the goal in the compared month (0 once it is funded)."""
        index = self.compare_index
        return path.contributions[index] if index < len(path.contributions) else Decimal(0)


@dataclass(frozen=True)
class Simulation:
    today: date
    horizon: int
    scenarios: tuple[Scenario, ...]
    allocate_to: str | None
    baseline: Projection
    scenario: Projection
    goals: tuple[GoalComparison, ...]


def simulate(
    inputs: PlanInputs,
    scenarios: Sequence[Scenario],
    *,
    horizon: int | None = None,
    allocate_to: str | None = None,
    rules: PlanRules | None = None,
) -> Simulation:
    """Baseline against the scenarios combined, month by month, with each goal's finish date."""
    config = rules or plan_rules()
    months = horizon or config.horizon_months
    if not 1 <= months <= config.max_horizon_months:
        raise ScenarioError(f"The horizon must be 1 to {config.max_horizon_months} months.")
    validate(inputs, scenarios, config)
    if allocate_to is not None and inputs.goal(allocate_to) is None:
        raise ScenarioError(f"Unknown goal {allocate_to}.")
    baseline = project(inputs, (), months, rules=config)
    scenario = project(inputs, scenarios, months, allocate_to=allocate_to, rules=config)
    comparisons = []
    for goal in goal_order(inputs.goals, config):
        numbers = compute_goal(
            target=goal.target,
            saved=goal.saved,
            target_date=goal.target_date,
            contribution=goal.contribution,
            status=goal.status,
            today=inputs.today,
        )
        comparisons.append(
            GoalComparison(goal, numbers.required_monthly, baseline.goals[goal.id], scenario.goals[goal.id])
        )
    return Simulation(inputs.today, months, tuple(scenarios), allocate_to, baseline, scenario, tuple(comparisons))


# --- the 30-day view ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DayWindow:
    """The what-if engine's projection inputs (core/signals/what_if.py schedule and median_daily_spend).

    The projection runs from `start` (the day after the balance's date); the `horizon` days shown, and judged for a
    shortfall, begin at `shown_from` (today on the app clock, when the balance is older), so a stale balance never
    puts past days in "the next 30 days". `items` must cover every day from `start` to the last day shown."""

    opening: Decimal
    start: date
    horizon: int
    items: tuple[forecast.Item, ...]
    daily: Decimal
    min_balance: Decimal
    shown_from: date | None = None

    @property
    def first_day(self) -> date:
        return max(self.shown_from or self.start, self.start)

    @property
    def lead(self) -> int:
        """Days projected before the first day shown."""
        return (self.first_day - self.start).days

    @property
    def last_day(self) -> date:
        return self.first_day + timedelta(days=self.horizon - 1)


@dataclass(frozen=True)
class DayView:
    days: tuple[forecast.Day, ...]
    shortfall: forecast.Shortfall


def _month_index(today: date, day: date) -> int:
    return (day.year - today.year) * 12 + day.month - today.month


def _stream_id(item: forecast.Item) -> str | None:
    return forecast.stream_id(item.stream) if item.stream is not None else None


def scenario_items(window: DayWindow, inputs: PlanInputs, scenarios: Sequence[Scenario]) -> list[forecast.Item]:
    """The window's items with the scenarios applied, from its first day shown (days before it are not changed)."""
    today = inputs.today
    items = list(window.items)
    first = window.first_day
    days = [first + timedelta(days=offset) for offset in range(window.horizon)]
    for n, s in enumerate(scenarios):
        changed = []
        for item in items:
            stream = item.stream
            if stream is None or item.day < first or _month_index(today, item.day) < getattr(s, "from_month", 0):
                changed.append(item)
                continue
            new = item
            if isinstance(s, FixedCostChange) and stream.type == "DEBIT":
                if s.stream_id == _stream_id(item) or (s.stream_id is None and stream.category == s.category):
                    new = replace(item, amount=-_apply_change(-item.amount, amount=s.amount, delta=s.delta, pct=s.pct))
            elif isinstance(s, CategoryChange) and stream.type == "DEBIT" and s.category not in inputs.variable:
                if stream.category == s.category:
                    new = replace(item, amount=-max(_scaled(-item.amount, s.pct), Decimal(0)))
            elif isinstance(s, IncomeChange) and item.kind == "salary":
                new = replace(item, amount=_apply_change(item.amount, amount=s.amount, delta=s.delta, pct=s.pct))
            elif isinstance(s, PauseSubscription) and stream.type == "DEBIT":
                sub = next((x for x in inputs.subscriptions if x.id == s.subscription_id), None)
                if sub is not None and -item.amount == sub.amount and stream.counterparty == sub.label:
                    continue
            changed.append(new)
        items = changed
        if isinstance(s, CategoryChange) and s.category in inputs.variable:
            base = inputs.variable[s.category]
            daily = _q((base - max(_scaled(base, s.pct), Decimal(0))) / _DAYS_PER_MONTH)
            items += [
                forecast.Item(f"scenario:{n}:{day.isoformat()}", day, daily, f"{s.category} change", "scenario")
                for day in days
                if daily != 0 and _month_index(today, day) >= s.from_month
            ]
        elif isinstance(s, OneOff):
            when = first if s.month == _month_index(today, first) else add_months(today.replace(day=1), s.month)
            if first <= when <= window.last_day:
                amount = s.amount if s.income else -s.amount
                items.append(forecast.Item(f"scenario:{n}:one_off", when, amount, s.label or "One-off", "scenario"))
    return items


def thirty_day(window: DayWindow, inputs: PlanInputs, scenarios: Sequence[Scenario]) -> tuple[DayView, DayView]:
    """(baseline, scenario) day-by-day balances and shortfalls over the days shown, through what_if.simulate and
    shortfall_of; the days before the first one shown carry the balance forward but are not shown or judged."""

    def view(items: Sequence[forecast.Item]) -> DayView:
        run = forecast.simulate(window.opening, window.start, window.lead + window.horizon, items, window.daily)
        days = run[window.lead :]
        return DayView(days, forecast.shortfall_of(days, window.min_balance))

    return view(window.items), view(scenario_items(window, inputs, scenarios))


# --- the planner ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Cut:
    category: str
    pct: Decimal
    before: Decimal
    saving: Decimal

    @property
    def after(self) -> Decimal:
        return self.before - self.saving


@dataclass(frozen=True)
class OnTrack:
    goal: PlanGoal
    required_monthly: Decimal | None
    needed: Decimal
    already_on_track: bool
    possible: bool
    cuts: tuple[Cut, ...]
    candidates: tuple[str, ...]
    simulation: Simulation | None

    @property
    def total_saving(self) -> Decimal:
        return sum((c.saving for c in self.cuts), Decimal(0))

    @property
    def scenarios(self) -> tuple[Scenario, ...]:
        return tuple(CategoryChange(c.category, -c.pct) for c in self.cuts)


def _saving(amount: Decimal, pct: Decimal) -> Decimal:
    return _q(amount * pct / HUNDRED)


def on_track(
    inputs: PlanInputs,
    goal_id: str,
    allowed: Collection[str] | None = None,
    *,
    horizon: int | None = None,
    rules: PlanRules | None = None,
) -> OnTrack:
    """The cheapest category cuts that bring `goal_id` back on track by its target date, or the most the allowed
    cuts can do when nothing within the caps is enough."""
    config = rules or plan_rules()
    goal = inputs.goal(goal_id)
    if goal is None or goal.status != "active":
        raise ScenarioError("Unknown or inactive goal.")
    if goal.target_date is None:
        raise ScenarioError("This goal has no target date to get back on track for.")
    numbers = compute_goal(
        target=goal.target,
        saved=goal.saved,
        target_date=goal.target_date,
        contribution=goal.contribution,
        status=goal.status,
        today=inputs.today,
    )
    required = numbers.required_monthly or Decimal(0)
    needed = max(required - goal.contribution, Decimal(0)).quantize(CENT)
    wanted = set(inputs.variable) if allowed is None else {c.strip().lower() for c in allowed}
    candidates = tuple(sorted(c for c in wanted if inputs.variable.get(c, Decimal(0)) > 0 and config.cap_for(c) > 0))
    if needed == 0:
        return OnTrack(goal, numbers.required_monthly, needed, True, True, (), candidates, None)
    levels = {
        c: [config.step_pct * n for n in range(1, int(config.cap_for(c) / config.step_pct) + 1)] for c in candidates
    }
    best: tuple[tuple[Any, ...], tuple[Cut, ...]] | None = None
    for size in range(1, min(config.max_categories, len(candidates)) + 1):
        for chosen in itertools.combinations(candidates, size):
            for pcts in itertools.product(*(levels[c] for c in chosen)):
                cuts = tuple(
                    Cut(c, p, inputs.variable[c], _saving(inputs.variable[c], p))
                    for c, p in zip(chosen, pcts, strict=True)
                )
                total = sum((cut.saving for cut in cuts), Decimal(0))
                if total < needed:
                    continue
                key = (total, size, max(pcts), chosen, pcts)
                if best is None or key < best[0]:
                    best = (key, cuts)
    possible = best is not None
    if best is not None:
        cuts = best[1]
    else:
        at_cap = sorted(
            (
                Cut(c, config.cap_for(c), inputs.variable[c], _saving(inputs.variable[c], config.cap_for(c)))
                for c in candidates
            ),
            key=lambda cut: (-cut.saving, cut.category),
        )[: config.max_categories]
        cuts = tuple(sorted(at_cap, key=lambda cut: cut.category))
    scenarios = [CategoryChange(c.category, -c.pct) for c in cuts]
    simulation = simulate(inputs, scenarios, horizon=horizon, allocate_to=goal.id, rules=config) if cuts else None
    return OnTrack(goal, numbers.required_monthly, needed, False, possible, cuts, candidates, simulation)
