"""The goal planner and what-if simulator for the API and the assistant (FinSaathi Coach C7).

The maths is core/decision/scenarios.py; this module builds its inputs from the profile (core/profile/service.py,
consent first: the same data the profile may read), the budget plan and the goals, turns API scenario JSON into
scenarios (months as YYYY-MM), and attaches a fact to every number (AGENTS rule 2):
- the profile's own facts for income, fixed costs, the plan and the bank balance;
- `user_input` for each scenario value the user gave (`request#scenarios[i].<field>`);
- `saathi_calculation` for what the simulator worked out; `saathi_config` for config/rules/plan.yaml.
The 30-day day-by-day view needs the what-if consent's data (core/signals/what_if.py); without it, `thirty_day` is
null and `needs` says so. Every result is labelled modelling, with the coach disclosure (config/coach/policy.yaml):
never advice.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Final

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.assistant.guard import coach_disclosure
from core.decision import scenarios as engine
from core.decision.goals import add_months
from core.gateway.audit import append_audit
from core.gateway.internal_tools import WHAT_IF_PURPOSE
from core.insights import service as insights
from core.insights.views import fact
from core.profile import service as profile_service
from core.profile.service import CALCULATION, CONFIG, USER_INPUT, Profile
from core.signals import subscriptions
from core.signals import what_if as forecast
from core.signals.cashflow_forecast import median_daily_spend
from core.signals.context import AccountView, consents_for, import_ids_for, load_finance
from core.signals.profile import profile_rules
from core.transactions.service import category_label
from db.models import PlanScenario, User

MONTH_FORMAT: Final = "%Y-%m"
LABEL: Final = "modelling"
CARD_MONTHS: Final = 12


class PlanUnavailable(Exception):
    def __init__(self, status: int, body: dict[str, Any]) -> None:
        super().__init__(str(body.get("detail")))
        self.status = status
        self.body = body


class ScenarioNotFound(LookupError):
    pass


# --- scenario JSON --------------------------------------------------------------------------------------------


def month_index(value: Any, today: date, rules: engine.PlanRules) -> int:
    """'YYYY-MM' as months from today's month (0 = this month)."""
    if value is None:
        return 0
    try:
        year, month = (int(part) for part in str(value).split("-"))
        index = (year - today.year) * 12 + month - today.month
    except ValueError:
        raise engine.ScenarioError("Months are YYYY-MM.") from None
    if not 1 <= month <= 12:
        raise engine.ScenarioError("Months are YYYY-MM.")
    if index < 0:
        raise engine.ScenarioError("A scenario can't start in the past.")
    if index > rules.max_horizon_months:
        raise engine.ScenarioError(f"A scenario can start at most {rules.max_horizon_months} months ahead.")
    return index


def month_text(today: date, index: int) -> str:
    return add_months(today.replace(day=1), index).strftime(MONTH_FORMAT)


def _decimal(data: Mapping[str, Any], key: str) -> Decimal | None:
    value = data.get(key)
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise engine.ScenarioError(f"{key} must be a number.") from None


def scenario_from_dict(data: Mapping[str, Any], today: date, rules: engine.PlanRules | None = None) -> engine.Scenario:
    config = rules or engine.plan_rules()
    kind = data.get("type")
    start = month_index(data.get("from_month"), today, config)
    if kind == "category_change":
        pct = _decimal(data, "pct")
        if pct is None or not data.get("category"):
            raise engine.ScenarioError("category_change needs a category and pct.")
        return engine.category_change(str(data["category"]), pct, start, config)
    if kind == "fixed_cost_change":
        return engine.fixed_cost_change(
            category=data.get("category"),
            stream_id=data.get("stream_id"),
            amount=_decimal(data, "amount"),
            delta=_decimal(data, "delta"),
            pct=_decimal(data, "pct"),
            from_month=start,
            rules=config,
        )
    if kind == "income_change":
        return engine.income_change(
            pct=_decimal(data, "pct"),
            delta=_decimal(data, "delta"),
            amount=_decimal(data, "amount"),
            from_month=start,
            rules=config,
        )
    if kind == "one_off":
        amount = _decimal(data, "amount")
        if amount is None or data.get("month") is None:
            raise engine.ScenarioError("one_off needs an amount and a month.")
        return engine.one_off(
            amount,
            month_index(data["month"], today, config),
            label=data.get("label"),
            income=data.get("direction") == "income",
            rules=config,
        )
    if kind == "contribution_change":
        amount = _decimal(data, "amount")
        if amount is None or not data.get("goal_id"):
            raise engine.ScenarioError("contribution_change needs a goal_id and an amount.")
        return engine.contribution_change(str(data["goal_id"]), amount, config)
    if kind == "pause_subscription":
        if not data.get("subscription_id"):
            raise engine.ScenarioError("pause_subscription needs a subscription_id.")
        return engine.pause_subscription(str(data["subscription_id"]), start)
    raise engine.ScenarioError(f"Unknown scenario type {kind!r}; one of {', '.join(engine.SCENARIO_TYPES)}.")


def scenario_json(scenario: engine.Scenario, today: date) -> dict[str, Any]:
    out = engine.scenario_dict(scenario)
    if isinstance(scenario, engine.OneOff):
        out["month"] = month_text(today, scenario.month)
        out.pop("income", None)
        out["direction"] = "income" if scenario.income else "expense"
    elif out.get("from_month"):
        out["from_month"] = month_text(today, int(out["from_month"]))
    else:
        out.pop("from_month", None)
    return out


def parse_all(raw: Sequence[Mapping[str, Any]], today: date) -> list[engine.Scenario]:
    rules = engine.plan_rules()
    if len(raw) > rules.max_scenarios:
        raise engine.ScenarioError(f"Up to {rules.max_scenarios} changes at a time.")
    return [scenario_from_dict(item, today, rules) for item in raw]


# --- inputs ---------------------------------------------------------------------------------------------------


def _require_data(profile: Profile) -> None:
    if profile.income is not None:
        return
    if profile.source.purpose is None:
        raise PlanUnavailable(
            403,
            {
                "detail": "This needs your consent first.",
                "needs_consent": insights.INSIGHTS_TEMPLATE,
                "purpose": profile_service.PROFILE_PURPOSES[0],
                "needs": profile.needs,
            },
        )
    raise PlanUnavailable(
        404,
        {
            "detail": "No account data to plan from yet. You can enter your income in your profile.",
            "needs": profile.needs,
        },
    )


def plan_inputs(
    session: Session, profile: Profile, *, with_subscriptions: bool = False
) -> tuple[engine.PlanInputs, list[profile_service.PlanLine]]:
    _require_data(profile)
    assert profile.income is not None
    lines = profile_service.budget_lines(session, profile)
    subs: tuple[engine.SubscriptionItem, ...] = ()
    if with_subscriptions:
        register, _ = subscriptions.load_register(session, profile.user, profile.now)
        subs = tuple(
            engine.SubscriptionItem(
                id=str(s.id),
                label=s.merchant,
                category=s.category,
                monthly=(s.yearly_cost / 12).quantize(engine.CENT),
                amount=s.amount,
                next_expected=s.next_expected,
            )
            for s in register.counted
        )
    inputs = engine.PlanInputs(
        today=profile.today,
        income=profile.income,
        fixed=tuple(engine.FixedItem(line.id, line.label, line.category, line.amount) for line in profile.fixed_costs),
        variable={line.category: line.amount for line in lines},
        liquid=profile.liquid or Decimal(0),
        essential_categories=profile_rules().essential_categories,
        goals=tuple(
            engine.PlanGoal(
                id=str(g.id),
                name=g.name,
                type=g.type,
                target=g.target_amount,
                saved=g.current_savings,
                contribution=g.monthly_contribution or Decimal(0),
                target_date=g.target_date,
                priority=g.priority,
                status=g.status,
            )
            for g in profile.goals
        ),
        subscriptions=subs,
    )
    return inputs, lines


def day_window(
    session: Session, user: User, today: date
) -> tuple[engine.DayWindow | None, AccountView | None, dict[str, Any] | None]:
    """The what-if engine's 30-day projection inputs, under the what-if consent (or uploads for it) only."""
    if not consents_for(session, user.id, WHAT_IF_PURPOSE) and not import_ids_for(session, user.id, [WHAT_IF_PURPOSE]):
        return (
            None,
            None,
            {
                "key": "thirty_day",
                "needs_consent": insights.WHAT_IF_TEMPLATE,
                "reason": "The day-by-day view needs the what-if consent.",
            },
        )
    finance = load_finance(session, user.id, WHAT_IF_PURPOSE)
    account = forecast.projection_account(finance)
    if account is None:
        return None, None, {"key": "thirty_day", "reason": "No regular payments to look ahead from."}
    rules = forecast.forecast_rules()
    start = account.as_of + timedelta(days=1)
    if today > start + timedelta(days=rules.horizon_days - 1):
        return None, None, {"key": "thirty_day", "reason": "Your account data is too old to look ahead from."}
    daily = median_daily_spend(finance, account.id, account.as_of, rules.discretionary_window_days)
    shown_from = max(today, start)
    end = shown_from + timedelta(days=rules.horizon_days - 1)
    items, _, _, _ = forecast.schedule(
        finance,
        account,
        start,
        end,
        salary_delay_days=0,
        skip=frozenset(),
        lookahead_days=rules.max_salary_delay_days + 31,
    )
    window = engine.DayWindow(
        account.balance, start, rules.horizon_days, tuple(items), daily, rules.min_balance, shown_from=shown_from
    )
    return window, account, None


# --- views ----------------------------------------------------------------------------------------------------


def _row(row: engine.MonthRow) -> dict[str, Any]:
    return {
        "month": row.month.strftime(MONTH_FORMAT),
        "income": str(row.income),
        "fixed": str(row.fixed),
        "variable": str(row.variable),
        "one_off": str(row.one_off),
        "paused_subscriptions": str(row.paused),
        "free_cash": str(row.free_cash),
        "goal_contributions": str(row.contributions),
        "unallocated": str(row.unallocated),
        "liquid": str(row.liquid),
        "essential": str(row.essential),
        "emergency_months": None if row.emergency_months is None else str(row.emergency_months),
    }


def _path(path: engine.GoalPath, comparison: engine.GoalComparison) -> dict[str, Any]:
    return {
        "months": path.months,
        "expected_completion": path.completion.isoformat() if path.completion else None,
        "on_track": comparison.on_track(path),
        "monthly": str(comparison.monthly(path)),
        "monthly_at_end": str(path.monthly_after),
    }


def _goal(comparison: engine.GoalComparison, today: date) -> dict[str, Any]:
    goal = comparison.goal
    return {
        "goal_id": goal.id,
        "name": goal.name,
        "type": goal.type,
        "priority": goal.priority,
        "target_amount": str(goal.target),
        "target_date": goal.target_date.isoformat() if goal.target_date else None,
        "contribution": str(goal.contribution),
        "required_monthly": None if comparison.required_monthly is None else str(comparison.required_monthly),
        # The month whose goal money `baseline.monthly` and `scenario.monthly` are.
        "monthly_month": month_text(today, comparison.compare_index + 1),
        "baseline": _path(comparison.baseline, comparison),
        "scenario": _path(comparison.scenario, comparison),
        "delta_months": comparison.delta_months,
    }


def _end(projection: engine.Projection) -> engine.MonthRow:
    return projection.months[-1]


def summary(sim: engine.Simulation) -> dict[str, Any]:
    base, scen = sim.baseline.months[0], sim.scenario.months[0]
    base_end, scen_end = _end(sim.baseline), _end(sim.scenario)
    changed = next(
        (i for i, (b, s) in enumerate(zip(sim.baseline.months, sim.scenario.months, strict=True)) if b != s), 0
    )
    base_changed, scen_changed = sim.baseline.months[changed], sim.scenario.months[changed]

    def pair(before: Decimal | None, after: Decimal | None) -> dict[str, str | None]:
        delta = None if before is None or after is None else str((after - before).quantize(engine.CENT))
        return {
            "baseline": None if before is None else str(before),
            "scenario": None if after is None else str(after),
            "delta": delta,
        }

    return {
        "first_month": base.month.strftime(MONTH_FORMAT),
        "last_month": base_end.month.strftime(MONTH_FORMAT),
        "free_cash_first_month": pair(base.free_cash, scen.free_cash),
        "change_month": base_changed.month.strftime(MONTH_FORMAT),
        "free_cash_change_month": pair(base_changed.free_cash, scen_changed.free_cash),
        "emergency_months_now": pair(base.emergency_months, scen.emergency_months),
        "emergency_months_end": pair(base_end.emergency_months, scen_end.emergency_months),
        "liquid_end": pair(base_end.liquid, scen_end.liquid),
    }


def _calc(key: str, label: str, value: Any, ref: str, now: datetime) -> dict[str, Any]:
    return fact(key, label, value, source=CALCULATION, source_ref=f"{engine.ENGINE}:{ref}", observed_at=now)


def _input_facts(profile: Profile, lines: Sequence[profile_service.PlanLine]) -> list[dict[str, Any]]:
    keep = {
        "income",
        "fixed_total",
        "liquid",
        "essential_monthly",
        "override_income",
        "override_rent",
        "average_income",
    }
    facts = [f for f in profile_service.profile_facts(profile) if f["key"] in keep or f["key"].startswith("fixed_")]
    observed = profile.observed
    for line in lines:
        user_set = line.source != "default"
        facts.append(
            fact(
                f"plan_{line.category}",
                f"Planned spending on {category_label(line.category)['en'].lower()}",
                line.amount,
                source=USER_INPUT if user_set else CALCULATION,
                source_ref=f"budget_plans/{line.category}" if user_set else "core.decision.budget:round_amount",
                observed_at=line.set_at or observed,
            )
        )
    for goal in profile.active_goals:
        facts.append(
            fact(
                f"goal_{goal.id}_monthly_contribution",
                f"{goal.name}: put aside each month",
                goal.monthly_contribution or Decimal(0),
                source=USER_INPUT,
                source_ref=f"goals/{goal.id}#monthly_contribution",
                observed_at=goal.updated_at,
            )
        )
    return facts


def _scenario_facts(raw: Sequence[Mapping[str, Any]], now: datetime) -> list[dict[str, Any]]:
    facts = []
    for n, item in enumerate(raw):
        for key in ("pct", "amount", "delta", "from_month", "month"):
            if item.get(key) is not None:
                facts.append(
                    fact(
                        f"scenario_{n}_{key}",
                        f"Change {n + 1} ({item.get('type')}): {key.replace('_', ' ')}",
                        str(item[key]),
                        source=USER_INPUT,
                        source_ref=f"request#scenarios[{n}].{key}",
                        observed_at=now,
                    )
                )
    return facts


def _config_facts() -> list[dict[str, Any]]:
    rules = engine.plan_rules()
    return [
        fact(
            "horizon_months_default",
            "Months shown month by month",
            rules.horizon_months,
            source=CONFIG,
            source_ref=f"{engine.RULES_SOURCE}:horizon_months",
            observed_at=rules.last_verified,
        ),
        fact(
            "allocation_rule",
            "Freed money goes to the first goal; a shortfall comes out of the last goal",
            ", ".join(rules.priority_order),
            source=CONFIG,
            source_ref=f"{engine.RULES_SOURCE}:allocation.priority_order",
            observed_at=rules.last_verified,
        ),
    ]


def _result_facts(sim: engine.Simulation, now: datetime) -> list[dict[str, Any]]:
    base, scen = sim.baseline.months[0], sim.scenario.months[0]
    base_end, scen_end = _end(sim.baseline), _end(sim.scenario)
    facts = [
        _calc(
            "projection",
            "Month-by-month projection",
            None,
            "simulate (income - fixed - variable - one-offs; goal money moved by the change in free cash)",
            now,
        ),
        _calc(
            "baseline_free_cash_first_month",
            f"Free cash in {base.month:%b %Y} without the change",
            base.free_cash,
            "project#free_cash",
            now,
        ),
        _calc(
            "scenario_free_cash_first_month",
            f"Free cash in {scen.month:%b %Y} with the change",
            scen.free_cash,
            "project#free_cash",
            now,
        ),
        _calc(
            "baseline_liquid_end",
            f"Bank balance by {base_end.month:%b %Y} without the change",
            base_end.liquid,
            "project#liquid",
            now,
        ),
        _calc(
            "scenario_liquid_end",
            f"Bank balance by {scen_end.month:%b %Y} with the change",
            scen_end.liquid,
            "project#liquid",
            now,
        ),
    ]
    changed = next(
        (i for i, (b, s) in enumerate(zip(sim.baseline.months, sim.scenario.months, strict=True)) if b != s), None
    )
    if changed is not None:
        for key, rows in (("baseline", sim.baseline.months), ("scenario", sim.scenario.months)):
            row = rows[changed]
            facts.append(
                _calc(
                    f"{key}_free_cash_change_month",
                    f"Free cash in {row.month:%b %Y}, the first month that changes ({key})",
                    row.free_cash,
                    "project#free_cash",
                    now,
                )
            )
    for key, row in (("baseline", base_end), ("scenario", scen_end)):
        if row.emergency_months is not None:
            facts.append(
                _calc(
                    f"{key}_emergency_months_end",
                    f"Emergency fund months by {row.month:%b %Y} ({key})",
                    row.emergency_months,
                    "project#emergency_months (bank balance / essential spending)",
                    now,
                )
            )
    for comparison in sim.goals:
        gid = comparison.goal.id
        if comparison.required_monthly is not None:
            facts.append(
                fact(
                    f"goal_{gid}_required_monthly",
                    f"{comparison.goal.name}: needed each month",
                    comparison.required_monthly,
                    source=CALCULATION,
                    source_ref="core.decision.goals:compute_goal#required_monthly",
                    observed_at=now,
                )
            )
        compared = add_months(sim.today.replace(day=1), comparison.compare_index + 1)
        for key, path in (("baseline", comparison.baseline), ("scenario", comparison.scenario)):
            facts.append(
                _calc(
                    f"goal_{gid}_{key}_monthly",
                    f"{comparison.goal.name}: put towards it in {compared:%b %Y} ({key})",
                    comparison.monthly(path),
                    "project#goal contributions (allocation.priority_order)",
                    now,
                )
            )
            if path.completion is not None:
                facts.append(
                    _calc(
                        f"goal_{gid}_{key}_completion",
                        f"{comparison.goal.name}: expected to finish ({key})",
                        path.completion.isoformat(),
                        "project#goal months (core.decision.afford:months_to_finish past the horizon)",
                        now,
                    )
                )
        if comparison.delta_months is not None:
            facts.append(
                _calc(
                    f"goal_{gid}_delta_months",
                    f"{comparison.goal.name}: change in months",
                    comparison.delta_months,
                    "simulate (scenario months - baseline months)",
                    now,
                )
            )
    return facts


def _day_view(view: engine.DayView) -> dict[str, Any]:
    s = view.shortfall
    return {
        "days": [{"date": d.day.isoformat(), "balance": str(d.balance)} for d in view.days],
        "shortfall": {
            "short": s.amount > 0,
            "amount": str(s.amount),
            "first_date": s.first_day.isoformat() if s.first_day else None,
            "lowest_date": s.lowest_day.isoformat(),
            "lowest_balance": str(s.lowest_balance),
        },
    }


def _thirty_day(
    session: Session, profile: Profile, inputs: engine.PlanInputs, scenarios: Sequence[engine.Scenario]
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], dict[str, Any] | None]:
    window, account, need = day_window(session, profile.user, profile.today)
    if window is None or account is None:
        return None, [], need
    baseline, scenario = engine.thirty_day(window, inputs, scenarios)
    rules = forecast.forecast_rules()
    now = profile.now
    facts = [
        fact(
            "thirty_day_opening_balance",
            f"Balance on {account.as_of:%d %b %Y}, carried forward to the 30-day view",
            account.balance,
            **account.evidence.as_dict(),
        ),
        fact(
            "thirty_day_daily_spend",
            "Usual daily spend",
            window.daily,
            source=CALCULATION,
            source_ref="core.signals.cashflow_forecast:median_daily_spend",
            observed_at=account.evidence.observed_at,
        ),
        fact(
            "thirty_day_min_balance",
            "Lowest balance allowed",
            rules.min_balance,
            source=CONFIG,
            source_ref=f"{forecast.RULES_SOURCE}:min_balance",
            observed_at=rules.last_verified,
        ),
        _calc(
            "thirty_day_baseline_shortfall",
            "30-day shortfall without the change",
            baseline.shortfall.amount,
            "thirty_day (core.signals.what_if:simulate, shortfall_of)",
            now,
        ),
        _calc(
            "thirty_day_scenario_shortfall",
            "30-day shortfall with the change",
            scenario.shortfall.amount,
            "thirty_day (core.signals.what_if:simulate, shortfall_of)",
            now,
        ),
    ]
    view = {
        "from": window.first_day.isoformat(),
        "to": window.last_day.isoformat(),
        "account": {"masked_number": account.masked_number, "as_of": account.as_of.isoformat()},
        "baseline": _day_view(baseline),
        "scenario": _day_view(scenario),
    }
    return view, facts, None


def disclosure() -> dict[str, str]:
    return dict(coach_disclosure())


def simulate_view(
    session: Session,
    user: User,
    now: datetime,
    raw: Sequence[Mapping[str, Any]],
    *,
    horizon: int | None = None,
    allocate_to: str | None = None,
    with_thirty_day: bool = True,
) -> dict[str, Any]:
    profile = profile_service.build_profile(session, user, now, with_net_worth=False)
    today = profile.today
    scenarios = parse_all(raw, today)
    needs_subs = any(isinstance(s, engine.PauseSubscription) for s in scenarios)
    inputs, lines = plan_inputs(session, profile, with_subscriptions=needs_subs)
    sim = engine.simulate(inputs, scenarios, horizon=horizon, allocate_to=allocate_to)
    needs = [n for n in profile.needs if n["key"] in ("account_data", "income", "goals")]
    thirty: dict[str, Any] | None = None
    thirty_facts: list[dict[str, Any]] = []
    if with_thirty_day:
        thirty, thirty_facts, need = _thirty_day(session, profile, inputs, scenarios)
        if need is not None:
            needs.append(need)
    return {
        "as_of": today.isoformat(),
        "label": LABEL,
        "disclosure": disclosure(),
        "horizon_months": sim.horizon,
        "scenarios": [scenario_json(s, today) for s in scenarios],
        "allocate_to": allocate_to,
        "inputs": {
            "income": str(inputs.income),
            "fixed": str(profile.fixed_total),
            "variable_plan": str(sum(inputs.variable.values(), Decimal(0)).quantize(engine.CENT)),
            "liquid": str(inputs.liquid),
            "goal_contributions": str(profile.goal_contributions),
        },
        "summary": summary(sim),
        "baseline": {"months": [_row(r) for r in sim.baseline.months]},
        "scenario": {"months": [_row(r) for r in sim.scenario.months]},
        "goals": [_goal(c, today) for c in sim.goals],
        "thirty_day": thirty,
        "needs": needs,
        "rules": {"source": engine.RULES_SOURCE, "last_verified": engine.plan_rules().last_verified},
        "facts": [
            *_input_facts(profile, lines),
            *_scenario_facts([scenario_json(s, today) for s in scenarios], now),
            *_result_facts(sim, now),
            *thirty_facts,
            *_config_facts(),
        ],
    }


def card_data(view: dict[str, Any]) -> dict[str, Any]:
    """The assistant's compact scenario card: baseline against scenario, and the goal dates that move."""
    return {
        "label": view["label"],
        "disclosure": view["disclosure"],
        "scenarios": view["scenarios"],
        "summary": view["summary"],
        "months": [
            {"month": b["month"], "baseline": b["free_cash"], "scenario": s["free_cash"]}
            for b, s in zip(
                view["baseline"]["months"][:CARD_MONTHS], view["scenario"]["months"][:CARD_MONTHS], strict=True
            )
        ],
        "goals": [
            {
                "goal_id": g["goal_id"],
                "name": g["name"],
                "target_date": g["target_date"],
                "baseline_completion": g["baseline"]["expected_completion"],
                "scenario_completion": g["scenario"]["expected_completion"],
                "delta_months": g["delta_months"],
            }
            for g in view["goals"]
        ],
    }


# --- the planner ----------------------------------------------------------------------------------------------


def on_track_view(
    session: Session,
    user: User,
    now: datetime,
    goal_id: uuid.UUID,
    categories: Sequence[str] | None,
    horizon: int | None = None,
) -> dict[str, Any]:
    profile = profile_service.build_profile(session, user, now, with_net_worth=False)
    if not any(g.id == goal_id for g in profile.goals):
        raise ScenarioNotFound("Goal not found.")
    inputs, lines = plan_inputs(session, profile)
    result = engine.on_track(inputs, str(goal_id), categories, horizon=horizon)
    today = profile.today
    goal = result.goal
    facts = _input_facts(profile, lines)
    if result.required_monthly is not None:
        facts.append(
            fact(
                f"goal_{goal.id}_required_monthly",
                f"{goal.name}: needed each month",
                result.required_monthly,
                source=CALCULATION,
                source_ref="core.decision.goals:compute_goal#required_monthly",
                observed_at=now,
            )
        )
    facts.append(
        _calc(
            "needed_extra",
            f"{goal.name}: more needed each month",
            result.needed,
            "on_track (required monthly - contribution)",
            now,
        )
    )
    rules = engine.plan_rules()
    cuts = []
    for cut in result.cuts:
        cuts.append(
            {
                "category": cut.category,
                "label": category_label(cut.category),
                "pct": str(cut.pct),
                "before": str(cut.before),
                "after": str(cut.after),
                "saving": str(cut.saving),
                "cap_pct": str(rules.cap_for(cut.category)),
            }
        )
        facts.append(
            _calc(
                f"cut_{cut.category}_saving",
                f"Cutting {cut.category} by {cut.pct}% saves a month",
                cut.saving,
                "on_track (plan amount x cut)",
                now,
            )
        )
        facts.append(
            fact(
                f"cut_{cut.category}_cap",
                f"Most a {cut.category} cut is modelled at (%)",
                rules.cap_for(cut.category),
                source=CONFIG,
                source_ref=f"{engine.RULES_SOURCE}:planner.caps_pct",
                observed_at=rules.last_verified,
            )
        )
    if result.cuts:
        facts.append(
            _calc("total_saving", "Saved a month by these cuts", result.total_saving, "on_track (sum of cuts)", now)
        )
    comparison = None
    if result.simulation is not None:
        comparison = next(_goal(c, today) for c in result.simulation.goals if c.goal.id == goal.id)
        facts += [f for f in _result_facts(result.simulation, now) if f["key"].startswith(f"goal_{goal.id}_")]
    facts.append(
        fact(
            "planner_step_pct",
            "Cuts are tried in steps of (%)",
            rules.step_pct,
            source=CONFIG,
            source_ref=f"{engine.RULES_SOURCE}:planner.step_pct",
            observed_at=rules.last_verified,
        )
    )
    return {
        "as_of": today.isoformat(),
        "label": LABEL,
        "disclosure": disclosure(),
        "goal": {
            "id": goal.id,
            "name": goal.name,
            "target_amount": str(goal.target),
            "target_date": goal.target_date.isoformat() if goal.target_date else None,
            "contribution": str(goal.contribution),
        },
        "required_monthly": None if result.required_monthly is None else str(result.required_monthly),
        "needed_extra": str(result.needed),
        "already_on_track": result.already_on_track,
        "possible": result.possible,
        "candidates": list(result.candidates),
        "cuts": cuts,
        "total_saving": str(result.total_saving),
        "scenarios": [scenario_json(s, today) for s in result.scenarios],
        "allocate_to": goal.id,
        "goal_result": comparison,
        "rules": {"source": engine.RULES_SOURCE, "last_verified": rules.last_verified},
        "facts": facts,
    }


# --- saved scenarios ------------------------------------------------------------------------------------------


def scenario_view(row: PlanScenario) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "name": row.name,
        "scenarios": list(row.scenarios or []),
        "allocate_to": None if row.allocate_to is None else str(row.allocate_to),
        "created_at": row.created_at.isoformat(),
    }


def save_scenario(
    session: Session,
    user: User,
    now: datetime,
    name: str,
    raw: Sequence[Mapping[str, Any]],
    allocate_to: uuid.UUID | None = None,
) -> PlanScenario:
    """Checks the scenarios against the user's profile, then saves them under `name`. Audited."""
    rules = engine.plan_rules()
    clean = " ".join(name.split())[:80]
    if not clean:
        raise engine.ScenarioError("Give the scenario a name.")
    if not raw:
        raise engine.ScenarioError("Add at least one change.")
    count = session.execute(
        select(func.count()).select_from(PlanScenario).where(PlanScenario.user_id == user.id)
    ).scalar_one()
    if count >= rules.max_saved_scenarios:
        raise engine.ScenarioError(f"You can keep up to {rules.max_saved_scenarios} scenarios. Delete one first.")
    profile = profile_service.build_profile(session, user, now, with_net_worth=False)
    scenarios = parse_all(raw, profile.today)
    inputs, _ = plan_inputs(
        session, profile, with_subscriptions=any(isinstance(s, engine.PauseSubscription) for s in scenarios)
    )
    engine.validate(inputs, scenarios, rules)
    if allocate_to is not None and inputs.goal(str(allocate_to)) is None:
        raise engine.ScenarioError("Unknown goal to put freed money towards.")
    row = PlanScenario(
        user_id=user.id,
        name=clean,
        scenarios=[scenario_json(s, profile.today) for s in scenarios],
        allocate_to=allocate_to,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.flush()
    append_audit(
        session,
        action="plan.scenario_saved",
        actor_user_id=user.id,
        payload={"scenario": row.id, "types": [s.type for s in scenarios]},
    )
    return row


def list_scenarios(session: Session, user: User) -> list[PlanScenario]:
    return list(
        session.execute(
            select(PlanScenario)
            .where(PlanScenario.user_id == user.id)
            .order_by(PlanScenario.created_at.desc(), PlanScenario.id)
        ).scalars()
    )


def delete_scenario(session: Session, user: User, scenario_id: uuid.UUID) -> None:
    row = session.get(PlanScenario, scenario_id)
    if row is None or row.user_id != user.id:
        raise ScenarioNotFound("Scenario not found.")
    session.delete(row)
    session.flush()
    append_audit(session, action="plan.scenario_deleted", actor_user_id=user.id, payload={"scenario": scenario_id})
