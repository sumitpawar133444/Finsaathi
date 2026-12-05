"""Off-plan nudges (FinSaathi Coach C8): deterministic, thresholds in config/rules/budget.yaml, text in
config/coach/nudges.yaml.

Data, consent first: the same account data and uploads the living profile reads (core/profile/service.py), and the
user's budget plan (saved, else the default from the 3-month averages).

For each planned category, on day d of a month of D days:
- spent = the month's debits so far in the category (spending as the profile counts it: not transfers or
  investments, and not a payment of a fixed-cost stream);
- pace = plan x d / D, in whole rupees; pace % = spent / pace x 100, rounded half up;
- projected = spent x D / d, in whole rupees; projected over = max(projected - plan, 0);
- off plan from day `drift.from_day`, once `drift.min_spent` is spent, when pace % >= `drift.pace_pct`, or projected
  over >= `drift.projected_over`, or the goal effect below is at least `drift.goal_slip_months`;
- goal effect: the projected overspend modelled as money not put towards goals next month (a one-off in month 1,
  core/decision/scenarios.py); the goal that moves most, in whole months against the baseline;
- the one modelled option: the category cut by `nudges.option_cut_pct` (never more than the planner's cap for it),
  simulated with the same one-off and the freed money going to that goal first. The What if the option opens holds
  exactly those changes (the one-off and the cut, `allocate_to` the goal), and the nudge's figures are read from
  that What if's own simulation, so the nudge and What if always agree.
A `goal_slip` nudge covers a goal pushed back by the overspend of several categories together when no category
nudge names it.

Nudge policy (`nudges`): at most one nudge per key (category or goal) in `per_key_days` days, kept in `nudge_log`
so the limit holds after an alert goes; no new nudge in quiet hours (one already shown is still refreshed); at most
`max_new_per_run` new nudges a run, the most severe and biggest overspend first; severity from the first band that
matches. Every number in a nudge has a fact with its source; the text is filled from those facts only.
"""

from __future__ import annotations

import calendar
import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.assistant.replies import load_replies
from core.clock import IST
from core.config import REPO_ROOT
from core.decision import scenarios as engine
from core.insights.views import fact
from core.money import format_day, format_inr
from core.profile import plan as planner
from core.profile import service as profile_service
from core.profile.service import CALCULATION, CONFIG, USER_INPUT, Profile
from core.rules import RuleFileError, load_rule_file
from core.signals.alerts import AlertDraft
from core.signals.context import TxnView
from core.signals.profile import profile_rules
from core.transactions.service import category_label
from db.models import Alert, NudgeLog, User

ENGINE: Final = "core.signals.drift"
RULES_SOURCE: Final = "config/rules/budget.yaml"
TEXT_SOURCE: Final = "config/coach/nudges.yaml"
ALERT_TYPES: Final = ("budget_drift", "goal_slip")
LANGUAGES: Final = ("en", "hi", "mr")
PLAN_ROUTE: Final = "plan"
RUPEE: Final = Decimal(1)
CENT: Final = Decimal("0.01")
_DIGIT: Final = re.compile(r"[0-9\u0966-\u096F]")
_TEXT_PARTS: Final = {
    "budget_drift": ("title", "fact", "goal", "option", "option_back", "option_less", "option_label"),
    "goal_slip": ("title", "fact"),
}
_SEVERITY_RANK: Final = {"high": 0, "medium": 1, "low": 2}


# --- rules ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SeverityBand:
    level: str
    pace_pct: Decimal | None
    goal_slip_months: int | None

    def matches(self, pace_pct: int | None, slip: int | None) -> bool:
        if self.pace_pct is None and self.goal_slip_months is None:
            return True
        by_pace = self.pace_pct is not None and pace_pct is not None and pace_pct >= self.pace_pct
        by_slip = self.goal_slip_months is not None and slip is not None and slip >= self.goal_slip_months
        return by_pace or by_slip


@dataclass(frozen=True)
class DriftRules:
    from_day: int
    pace_pct: Decimal
    projected_over: Decimal
    goal_slip_months: int
    min_spent: Decimal
    per_key_days: int
    max_new_per_run: int
    quiet_start: time
    quiet_end: time
    severity: tuple[SeverityBand, ...]
    option_cut_pct: Decimal
    last_verified: str

    def quiet(self, moment: datetime) -> bool:
        local = moment.astimezone(IST).time()
        if self.quiet_start <= self.quiet_end:
            return self.quiet_start <= local < self.quiet_end
        return local >= self.quiet_start or local < self.quiet_end

    def severity_for(self, pace_pct: int | None, slip: int | None) -> str:
        return next(band.level for band in self.severity if band.matches(pace_pct, slip))


def parse_rules(data: dict[str, Any]) -> DriftRules:
    try:
        drift, nudges = data["drift"], data["nudges"]
        quiet = nudges["quiet_hours"]
        bands = tuple(
            SeverityBand(
                level=str(band["level"]),
                pace_pct=None if band.get("pace_pct") is None else Decimal(str(band["pace_pct"])),
                goal_slip_months=None if band.get("goal_slip_months") is None else int(band["goal_slip_months"]),
            )
            for band in nudges["severity"]
        )
        rules = DriftRules(
            from_day=int(drift["from_day"]),
            pace_pct=Decimal(str(drift["pace_pct"])),
            projected_over=Decimal(str(drift["projected_over"])),
            goal_slip_months=int(drift["goal_slip_months"]),
            min_spent=Decimal(str(drift["min_spent"])),
            per_key_days=int(nudges["per_key_days"]),
            max_new_per_run=int(nudges["max_new_per_run"]),
            quiet_start=time.fromisoformat(str(quiet["start"])),
            quiet_end=time.fromisoformat(str(quiet["end"])),
            severity=bands,
            option_cut_pct=Decimal(str(nudges["option_cut_pct"])),
            last_verified=str(data["last_verified"]),
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise RuleFileError(f"budget.yaml drift/nudges: {error!r}") from None
    if not 1 <= rules.from_day <= 28 or rules.pace_pct <= 100 or rules.projected_over <= 0:
        raise RuleFileError("budget.yaml: drift needs 1 <= from_day <= 28, pace_pct > 100 and projected_over > 0")
    if rules.per_key_days < 1 or rules.max_new_per_run < 1 or not 0 < rules.option_cut_pct <= 100:
        raise RuleFileError(
            "budget.yaml: nudges need per_key_days >= 1, max_new_per_run >= 1, 0 < option_cut_pct <= 100"
        )
    if not bands or bands[-1].pace_pct is not None or bands[-1].goal_slip_months is not None:
        raise RuleFileError("budget.yaml: nudges.severity must end with a band that has no test")
    if any(band.level not in _SEVERITY_RANK for band in bands):
        raise RuleFileError(f"budget.yaml: nudges.severity levels are {sorted(_SEVERITY_RANK)}")
    return rules


@lru_cache
def drift_rules() -> DriftRules:
    return parse_rules(load_rule_file("budget"))


def parse_text(data: dict[str, Any]) -> dict[str, dict[str, dict[str, str]]]:
    texts: dict[str, dict[str, dict[str, str]]] = {}
    for kind, parts in _TEXT_PARTS.items():
        texts[kind] = {}
        for part in parts:
            value = (data.get(kind) or {}).get(part)
            if not isinstance(value, dict) or any(not str(value.get(lang) or "").strip() for lang in LANGUAGES):
                raise RuleFileError(f"nudges.yaml: {kind}.{part} needs text in {list(LANGUAGES)}")
            found = {lang: str(value[lang]) for lang in LANGUAGES}
            if any(_DIGIT.search(text) for text in found.values()):
                raise RuleFileError(f"nudges.yaml: {kind}.{part} has digits; numbers must come from facts")
            texts[kind][part] = found
    return texts


@lru_cache
def nudge_text() -> dict[str, dict[str, dict[str, str]]]:
    return parse_text(load_rule_file("nudges", REPO_ROOT / "config" / "coach"))


# --- the maths ------------------------------------------------------------------------------------------------


def _rupees(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, rounding=ROUND_HALF_UP).quantize(CENT)


@dataclass(frozen=True)
class CategoryDrift:
    category: str
    plan: Decimal
    spent: Decimal
    today: date
    debits: int = 0

    @property
    def day(self) -> int:
        return self.today.day

    @property
    def days_in_month(self) -> int:
        return calendar.monthrange(self.today.year, self.today.month)[1]

    @property
    def pace(self) -> Decimal:
        return _rupees(self.plan * self.day / self.days_in_month)

    @property
    def pace_pct(self) -> int | None:
        if self.pace <= 0:
            return None
        return int((self.spent / self.pace * 100).to_integral_value(rounding=ROUND_HALF_UP))

    @property
    def projected(self) -> Decimal:
        return _rupees(self.spent * self.days_in_month / self.day)

    @property
    def over(self) -> Decimal:
        return max(self.projected - self.plan, Decimal(0)).quantize(CENT)


def measure(category: str, plan: Decimal, spent: Decimal, today: date, debits: int = 0) -> CategoryDrift:
    return CategoryDrift(category, plan.quantize(CENT), spent.quantize(CENT), today, debits)


def counts(drift: CategoryDrift, rules: DriftRules | None = None) -> bool:
    """Whether the category is judged at all today (late enough in the month, a plan, enough spent)."""
    config = rules or drift_rules()
    return drift.day >= config.from_day and drift.plan > 0 and drift.spent >= config.min_spent


def reasons(drift: CategoryDrift, slip: int | None, rules: DriftRules | None = None) -> list[str]:
    """Why the category is off plan ("pace", "projected", "goal_slip"); empty when it isn't."""
    config = rules or drift_rules()
    if not counts(drift, config):
        return []
    found = []
    if drift.pace_pct is not None and drift.pace_pct >= config.pace_pct:
        found.append("pace")
    if drift.over >= config.projected_over:
        found.append("projected")
    if drift.over > 0 and slip is not None and slip >= config.goal_slip_months:
        found.append("goal_slip")
    return found


@dataclass(frozen=True)
class GoalEffect:
    goal_id: str
    name: str
    baseline: date | None
    scenario: date | None
    delta_months: int


OVERSPEND_LABEL: Final = "This month's overspend"


def overspend_scenario(over: Decimal) -> engine.Scenario:
    return engine.one_off(over, 1, label=OVERSPEND_LABEL)


def goal_effect(inputs: engine.PlanInputs, over: Decimal) -> GoalEffect | None:
    """The goal pushed back most if `over` is not put towards goals next month (None when none moves). Less free
    cash comes out of the last goal first (config/rules/plan.yaml allocation), as in What if."""
    if over <= 0 or not inputs.goals:
        return None
    sim = engine.simulate(inputs, [overspend_scenario(over)])
    moved = [c for c in sim.goals if c.delta_months]
    if not moved:
        return None
    worst = max(moved, key=lambda c: (c.delta_months or 0, c.goal.name))
    return GoalEffect(
        worst.goal.id,
        worst.goal.name,
        worst.baseline.completion,
        worst.scenario.completion,
        int(worst.delta_months or 0),
    )


@dataclass(frozen=True)
class Option:
    """The one modelled option, and the What if it opens (`params`, the body POST /plan/simulate takes). With a goal
    effect the What if carries the overspend too, so what it shows is what the nudge says: the overspend alone moves
    the goal `effect.delta_months`; with the cut and freed money going to that goal first, `goal_delta_months`."""

    category: str
    pct: Decimal
    saving: Decimal
    goal_id: str | None
    goal_delta_months: int | None
    scenarios: tuple[dict[str, Any], ...] = ()

    def scenario_json(self) -> dict[str, Any]:
        return {"type": "category_change", "category": self.category, "pct": f"{-self.pct.normalize():f}"}

    def params(self) -> dict[str, Any]:
        params: dict[str, Any] = {"scenarios": list(self.scenarios) or [self.scenario_json()]}
        if self.goal_id is not None:
            params["allocate_to"] = self.goal_id
        return params


def option_for(
    inputs: engine.PlanInputs,
    category: str,
    over: Decimal,
    effect: GoalEffect | None,
    rules: DriftRules | None = None,
    plan: engine.PlanRules | None = None,
) -> Option | None:
    """Cut the category by the configured share (within the planner's cap). With a goal effect: the What if of the
    overspend and the cut together, freed money going to that goal first, read back exactly as POST /plan/simulate
    reads it (core/profile/plan.py parse_all, then core/decision/scenarios.py simulate); the goal's months against
    the baseline are that simulation's."""
    config = rules or drift_rules()
    caps = plan or engine.plan_rules()
    pct = min(config.option_cut_pct, caps.cap_for(category))
    base = inputs.variable.get(category)
    if pct <= 0 or base is None or base <= 0:
        return None
    saving = (base * pct / 100).quantize(CENT, rounding=ROUND_HALF_UP)
    if effect is None:
        return Option(category, pct, saving, None, None)
    option = Option(category, pct, saving, effect.goal_id, None)
    scenarios = (
        planner.scenario_json(overspend_scenario(over), inputs.today),
        option.scenario_json(),
    )
    sim = what_if_of(inputs, {"scenarios": list(scenarios), "allocate_to": effect.goal_id}, caps)
    comparison = next((c for c in sim.goals if c.goal.id == effect.goal_id), None)
    return Option(category, pct, saving, effect.goal_id, comparison.delta_months if comparison else None, scenarios)


def what_if_of(
    inputs: engine.PlanInputs, params: dict[str, Any], plan: engine.PlanRules | None = None
) -> engine.Simulation:
    """The simulation What if runs for a nudge's `params` (POST /plan/simulate's scenarios and allocate_to)."""
    caps = plan or engine.plan_rules()
    scenarios = [planner.scenario_from_dict(item, inputs.today, caps) for item in params["scenarios"]]
    return engine.simulate(inputs, scenarios, allocate_to=params.get("allocate_to"), rules=caps)


# --- reading the month so far ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class MonthSoFar:
    start: date
    today: date
    spent: dict[str, Decimal]
    debits: dict[str, int]
    sources: tuple[str, ...]


def month_so_far(profile: Profile) -> MonthSoFar:
    """This month's spending by category up to today, as the profile counts spending."""
    today = profile.today
    start = today.replace(day=1)
    excluded = profile_rules().spend_excluded
    fixed_groups = {line.stream.group_id for line in profile.figures.fixed} if profile.figures is not None else set()
    spent: dict[str, Decimal] = {}
    debits: dict[str, int] = {}
    sources: set[str] = set()
    rows: tuple[TxnView, ...] = profile.finance.transactions if profile.finance is not None else ()
    for txn in rows:
        category = txn.category or "other"
        if txn.type != "DEBIT" or not start <= txn.txn_date <= today or category in excluded:
            continue
        if txn.group_id is not None and txn.group_id in fixed_groups:
            continue
        spent[category] = spent.get(category, Decimal(0)) + txn.amount
        debits[category] = debits.get(category, 0) + 1
        if txn.evidence is not None:
            sources.add(txn.evidence.source)
    return MonthSoFar(start, today, spent, debits, tuple(sorted(sources)))


# --- nudges ---------------------------------------------------------------------------------------------------


@dataclass
class Nudge:
    kind: str
    key: str
    # The category nudged about (budget_drift), or the one that overspent most (goal_slip).
    drift: CategoryDrift
    # The overspend modelled: the category's (budget_drift), or every category's together (goal_slip).
    over: Decimal
    reasons: list[str]
    effect: GoalEffect | None
    option: Option | None
    severity: str
    plan_fact: dict[str, Any] = field(default_factory=dict)
    contributors: list[CategoryDrift] = field(default_factory=list)


def find_nudges(
    profile: Profile,
    lines: list[profile_service.PlanLine],
    inputs: engine.PlanInputs | None,
    rules: DriftRules | None = None,
) -> tuple[list[Nudge], MonthSoFar]:
    """Every category off plan today, and a goal_slip for a goal the overspend together pushes back that no
    category nudge names. No policy here (frequency, quiet hours): that is `drafts_for`."""
    config = rules or drift_rules()
    so_far = month_so_far(profile)
    plan_facts = _plan_facts(profile, lines)
    measured = [
        measure(
            line.category,
            line.amount,
            so_far.spent.get(line.category, Decimal(0)),
            profile.today,
            so_far.debits.get(line.category, 0),
        )
        for line in lines
    ]
    judged = [d for d in measured if counts(d, config)]
    nudges = []
    for d in judged:
        effect = goal_effect(inputs, d.over) if inputs is not None else None
        why = reasons(d, effect.delta_months if effect else None, config)
        if not why:
            continue
        option = option_for(inputs, d.category, d.over, effect, config) if inputs is not None else None
        severity = config.severity_for(d.pace_pct, effect.delta_months if effect else None)
        nudges.append(
            Nudge(
                "budget_drift",
                f"budget_drift:{d.category}",
                d,
                d.over,
                why,
                effect,
                option,
                severity,
                plan_facts[d.category],
            )
        )
    over_pace = [d for d in judged if d.over > 0]
    if inputs is not None and over_pace:
        total = sum((d.over for d in over_pace), Decimal(0)).quantize(CENT)
        effect = goal_effect(inputs, total)
        named = {n.effect.goal_id for n in nudges if n.effect is not None}
        if effect is not None and effect.delta_months >= config.goal_slip_months and effect.goal_id not in named:
            top = max(over_pace, key=lambda d: (d.over, d.category))
            option = option_for(inputs, top.category, total, effect, config)
            severity = config.severity_for(None, effect.delta_months)
            nudges.append(
                Nudge(
                    "goal_slip",
                    f"goal_slip:{effect.goal_id}",
                    top,
                    total,
                    ["goal_slip"],
                    effect,
                    option,
                    severity,
                    plan_facts[top.category],
                    sorted(over_pace, key=lambda d: (-d.over, d.category)),
                )
            )
    nudges.sort(key=lambda n: (_SEVERITY_RANK[n.severity], -n.over, n.key))
    return nudges, so_far


def _plan_facts(profile: Profile, lines: list[profile_service.PlanLine]) -> dict[str, dict[str, Any]]:
    out = {}
    for line in lines:
        label = f"Plan for {category_label(line.category)['en'].lower()} this month"
        if line.source == "default":
            source, ref = CALCULATION, f"core.decision.budget:round_amount (variable_{line.category})"
        else:
            source, ref = USER_INPUT, f"budget_plans/{line.category}"
        out[line.category] = fact(
            "plan", label, line.amount, source=source, source_ref=ref, observed_at=line.set_at or profile.observed
        )
    return out


def _calc(key: str, label: str, value: Any, how: str, now: datetime) -> dict[str, Any]:
    return fact(key, label, value, source=CALCULATION, source_ref=f"{ENGINE}:{how}", observed_at=now)


def _config(key: str, label: str, value: Any, path: str, rules: DriftRules) -> dict[str, Any]:
    return fact(key, label, value, source=CONFIG, source_ref=f"{RULES_SOURCE}:{path}", observed_at=rules.last_verified)


def _drift_facts(d: CategoryDrift, so_far: MonthSoFar, now: datetime, prefix: str = "") -> list[dict[str, Any]]:
    label = category_label(d.category)["en"].lower()
    return [
        fact(
            f"{prefix}spent",
            f"Spent on {label} this month so far",
            d.spent,
            source=", ".join(so_far.sources) or CALCULATION,
            source_ref=f"transactions {so_far.start.isoformat()}..{so_far.today.isoformat()} "
            f"({d.debits} debits in {d.category})",
            observed_at=now,
        ),
        _calc(f"{prefix}pace", f"Normal by now for {label}", d.pace, "pace (plan x day / days in month)", now),
        _calc(
            f"{prefix}pace_pct", f"{label}: spent against the pace (%)", d.pace_pct, "pace_pct (spent/pace x 100)", now
        ),
        _calc(
            f"{prefix}projected", f"{label}: month end at this rate", d.projected, "projected (spent x D / day)", now
        ),
        _calc(f"{prefix}projected_over", f"{label}: projected over plan", d.over, "over (projected - plan)", now),
    ]


def nudge_facts(nudge: Nudge, so_far: MonthSoFar, now: datetime) -> list[dict[str, Any]]:
    d, rules = nudge.drift, drift_rules()
    facts = [
        *_drift_facts(d, so_far, now),
        nudge.plan_fact,
        _calc("as_of", "Spending counted up to", d.today.isoformat(), "month_so_far (today)", now),
        _calc("day", "Day of the month", d.day, "measure (today)", now),
        _calc("days_in_month", "Days in the month", d.days_in_month, "measure (calendar)", now),
        _config(
            "threshold_pace_pct", "Off plan from this share of the pace (%)", rules.pace_pct, "drift.pace_pct", rules
        ),
        _config(
            "threshold_projected_over",
            "Off plan from this projected overspend",
            rules.projected_over,
            "drift.projected_over",
            rules,
        ),
    ]
    if nudge.kind == "goal_slip":
        for other in nudge.contributors:
            if other.category != d.category:
                facts += _drift_facts(other, so_far, now, prefix=f"{other.category}_")
        facts.append(
            _calc("total_over", "Projected over plan, all categories", nudge.over, "sum of projected over", now)
        )
    if nudge.effect is not None:
        e = nudge.effect
        how = "goal_effect (the projected overspend as a one-off next month, core.decision.scenarios:simulate)"
        facts.append(_calc("goal_delta_months", f"{e.name}: months later", e.delta_months, how, now))
        for key, label, when in (
            ("goal_baseline_completion", "expected to finish (plan)", e.baseline),
            ("goal_scenario_completion", "expected to finish (with the overspend)", e.scenario),
        ):
            if when is not None:
                facts.append(_calc(key, f"{e.name}: {label}", when.isoformat(), how, now))
    if nudge.option is not None:
        o = nudge.option
        facts.append(_config("option_cut_pct", "Modelled cut (%)", o.pct, "nudges.option_cut_pct", rules))
        facts.append(_calc("option_saving", "Freed a month by the cut", o.saving, "option_for (plan x cut)", now))
        if o.goal_delta_months is not None:
            facts.append(
                _calc(
                    "option_goal_delta_months",
                    "Goal months against the plan with the cut and the overspend",
                    o.goal_delta_months,
                    "option_for (what_if_of the option's params: the overspend and the cut, "
                    "core.decision.scenarios:simulate)",
                    now,
                )
            )
    return facts


def _unit(months: int, language: str) -> str:
    return load_replies().label("month_one" if months == 1 else "month_many", language)


def _day_text(value: date, language: str) -> str:
    return format_day(value) if language == "en" else load_replies().day(value, language)


def _category_text(category: str, language: str) -> tuple[str, str]:
    label = category_label(category)[language]
    return label, (label.lower() if language == "en" else label)


def pct_text(value: Decimal | int | None) -> str:
    return "-" if value is None else f"{Decimal(value).normalize():f}%"


def option_label(option: Option, language: str) -> str:
    name, _ = _category_text(option.category, language)
    return nudge_text()["budget_drift"]["option_label"][language].format(category=name, cut=pct_text(option.pct))


def _option_text(nudge: Nudge, language: str) -> str:
    """The option, and what its What if shows for the nudge's goal: back on plan, a smaller slip, or just the name."""
    assert nudge.option is not None
    part, option = nudge_text()["budget_drift"], nudge.option
    name = option_label(option, language)
    after, effect = option.goal_delta_months, nudge.effect
    if effect is None or after is None or after >= effect.delta_months:
        return part["option"][language].format(option=name)
    if after <= 0:
        return part["option_back"][language].format(option=name, goal=effect.name)
    return part["option_less"][language].format(option=name, months=str(after), unit=_unit(after, language))


def nudge_texts(nudge: Nudge) -> dict[str, dict[str, str]]:
    """Title and body in every language, filled from the nudge's facts."""
    d, texts = nudge.drift, nudge_text()
    out: dict[str, dict[str, str]] = {}
    for language in LANGUAGES:
        name, lower = _category_text(d.category, language)
        when = _day_text(d.today, language)
        goal = (
            {
                "goal": nudge.effect.name,
                "months": str(nudge.effect.delta_months),
                "unit": _unit(nudge.effect.delta_months, language),
            }
            if nudge.effect is not None
            else {}
        )
        if nudge.kind == "budget_drift":
            part = texts["budget_drift"]
            title = part["title"][language].format(category=name, pct=pct_text(d.pace_pct))
            body = [
                part["fact"][language].format(
                    spent=format_inr(d.spent),
                    category_lower=lower,
                    date=when,
                    plan=format_inr(d.plan),
                    pace=format_inr(d.pace),
                    projected=format_inr(d.projected),
                    over=format_inr(d.over),
                )
            ]
            if goal:
                body.append(part["goal"][language].format(**goal))
        else:
            part = texts["goal_slip"]
            title = part["title"][language].format(**goal)
            body = [part["fact"][language].format(date=when, over=format_inr(nudge.over), category_lower=lower, **goal)]
        if nudge.option is not None:
            body.append(_option_text(nudge, language))
        out[language] = {"title": title, "body": " ".join(body)}
    return out


def nudge_data(nudge: Nudge, so_far: MonthSoFar, now: datetime) -> dict[str, Any]:
    d = nudge.drift
    data: dict[str, Any] = {
        "kind": nudge.kind,
        "category": d.category,
        "reasons": list(nudge.reasons),
        "as_of": d.today.isoformat(),
        "spent": str(d.spent),
        "plan": str(d.plan),
        "pace": str(d.pace),
        "pace_pct": d.pace_pct,
        "projected": str(d.projected),
        "projected_over": str(d.over),
        "modelled_over": str(nudge.over),
        "goal_effect": None,
        "option": None,
        "suggestions": [],
        "text": nudge_texts(nudge),
        "facts": nudge_facts(nudge, so_far, now),
        "rules": {"source": RULES_SOURCE, "text": TEXT_SOURCE, "last_verified": drift_rules().last_verified},
    }
    if nudge.effect is not None:
        e = nudge.effect
        data["goal_effect"] = {
            "goal_id": e.goal_id,
            "name": e.name,
            "delta_months": e.delta_months,
            "baseline_completion": e.baseline.isoformat() if e.baseline else None,
            "scenario_completion": e.scenario.isoformat() if e.scenario else None,
        }
    if nudge.option is not None:
        o = nudge.option
        labels = {language: option_label(o, language) for language in LANGUAGES}
        data["option"] = {
            "category": o.category,
            "pct": str(-o.pct),
            "saving": str(o.saving),
            "goal_id": o.goal_id,
            "goal_delta_months": o.goal_delta_months,
            "route": PLAN_ROUTE,
            "params": o.params(),
            "label": labels["en"],
            "labels": labels,
        }
        data["suggestions"] = [
            {"kind": "open", "text": labels["en"], "texts": labels, "route": PLAN_ROUTE, "params": o.params()}
        ]
    return data


# --- the job --------------------------------------------------------------------------------------------------


def last_sent(session: Session, user_id: uuid.UUID) -> dict[str, NudgeLog]:
    """The latest nudge per key."""
    rows = session.execute(
        select(NudgeLog).where(NudgeLog.user_id == user_id).order_by(NudgeLog.sent_on, NudgeLog.created_at)
    ).scalars()
    return {row.key: row for row in rows}


def build(session: Session, user: User, now: datetime) -> tuple[list[Nudge], MonthSoFar | None]:
    rules = drift_rules()
    if now.astimezone(IST).day < rules.from_day:
        return [], None
    profile = profile_service.build_profile(session, user, now, with_net_worth=False)
    if not profile.has_data:
        return [], None
    lines = profile_service.budget_lines(session, profile)
    if not lines:
        return [], None
    try:
        inputs: engine.PlanInputs | None = planner.plan_inputs(session, profile)[0]
    except planner.PlanUnavailable:
        inputs = None
    return find_nudges(profile, lines, inputs, rules)


def drafts_for(session: Session, user: User, now: datetime) -> list[AlertDraft]:
    """One draft per off-plan category or slipping goal, with the nudge policy applied. A new nudge is recorded in
    `nudge_log` (the daily job's sync then creates its alert)."""
    rules = drift_rules()
    nudges, so_far = build(session, user, now)
    if not nudges or so_far is None:
        return []
    today = so_far.today
    sent = last_sent(session, user.id)
    existing = set(
        session.execute(select(Alert.dedupe_key).where(Alert.user_id == user.id, Alert.type.in_(ALERT_TYPES))).scalars()
    )
    quiet = rules.quiet(now)
    room = rules.max_new_per_run
    drafts = []
    for nudge in nudges:
        last = sent.get(nudge.key)
        if last is not None and (today - last.sent_on).days < rules.per_key_days:
            alert_key, may_create = last.alert_key, False
        else:
            alert_key, may_create = f"{nudge.key}:{today.isoformat()}", not quiet and room > 0
        data = nudge_data(nudge, so_far, now)
        drafts.append(
            AlertDraft(
                type=nudge.kind,
                dedupe_key=alert_key,
                severity=nudge.severity,
                title=data["text"]["en"]["title"],
                body=data["text"]["en"]["body"],
                data=data,
                may_create=may_create,
            )
        )
        if may_create and alert_key not in existing:
            room -= 1
            session.add(NudgeLog(user_id=user.id, kind=nudge.kind, key=nudge.key, sent_on=today, alert_key=alert_key))
    session.flush()
    return drafts
