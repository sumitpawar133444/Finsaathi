"""The monthly review (FinSaathi Coach C9, docs/COACH_BUILD_PLAN.md): deterministic, text in config/coach/review.yaml.

Data, consent first: the account data and uploads the living profile reads (core/profile/service.py), the budget plan,
the goals and the subscription register. A month can be reviewed once it has ended and the data holds transactions
in it.

Sections, each built from server facts:
- money in, spending and what was kept (core/signals/insights.py month_figures);
- spending against plan by category: the plan is the budget plan (variable spending) plus the usual amount of the
  category's fixed costs; difference = spent - plan;
- the top changes on the month before, biggest first;
- subscriptions first charged in the month, whose price went up in the month, and those the user said they don't use;
- each active goal's progress and expected finish (core/decision/goals.py), and how far the month moves it: the net of
  planned variable spending against the plan, modelled as a one-off next month (core/decision/scenarios.py, as the
  off-plan nudges do);
- emergency-fund months (bank balance / essential spending, today) against the target;
- the financial health score for the month and the month before (core/signals/health.py), and the change;
- wins: planned categories that stayed under plan;
- one scenario to try: the planned category most over plan (else the biggest), cut by `nudges.option_cut_pct` within
  the planner's cap (config/rules/budget.yaml, plan.yaml), simulated.
Narration: sentences filled from those facts, in English, Hindi and Marathi. An LLM may rephrase the user's language;
its answer must pass core/assistant/guard.py check_rephrased (no number outside the facts, no named security), else
the template stands. Every review carries the coach disclosure (config/coach/policy.yaml).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final

from sqlalchemy.orm import Session

from core.assistant.guard import check_rephrased, coach_disclosure
from core.assistant.language import LANGUAGE_NAMES
from core.assistant.replies import load_replies
from core.clock import IST
from core.config import REPO_ROOT
from core.decision import scenarios as engine
from core.decision.goals import add_months
from core.goals.service import goal_facts, numbers_of
from core.insights.views import fact
from core.money import format_day, format_inr
from core.profile import plan as planner
from core.profile import service as profile_service
from core.profile.service import CALCULATION, CONFIG, USER_INPUT, Profile
from core.rules import RuleFileError, load_rule_file
from core.signals import subscriptions
from core.signals.alerts import AlertDraft
from core.signals.context import UserFinance, load_finance
from core.signals.drift import drift_rules
from core.signals.health import health_rules
from core.signals.insights import compute_insights, month_end, month_figures
from core.signals.profile import profile_rules
from core.transactions.service import category_label
from db.models import User
from integrations.llm.provider import LLMError, LLMProvider
from integrations.llm.scope import llm_scope

ENGINE: Final = "core.review.monthly"
TEXT_SOURCE: Final = "config/coach/review.yaml"
NARRATION_TASK: Final = "review_narration"
READY_TYPE: Final = "monthly_review_ready"
ALERT_TYPES: Final = (READY_TYPE,)
REVIEW_ROUTE: Final = "reviews"
PLAN_ROUTE: Final = "plan"
LANGUAGES: Final = ("en", "hi", "mr")
MONTH_FORMAT: Final = "%Y-%m"
CENT: Final = Decimal("0.01")
SENTENCE_KEYS: Final = (
    "summary_saved",
    "summary_short",
    "plan",
    "change_up",
    "change_down",
    "wins",
    "win_item",
    "no_wins",
    "subscriptions",
    "goal",
    "goal_no_date",
    "goal_later",
    "goal_earlier",
    "emergency",
    "health_up",
    "health_down",
    "health_same",
    "scenario",
    "scenario_label",
)
LABEL_KEYS: Final = (
    "title",
    "in_short",
    "income_spending",
    "income",
    "spending",
    "savings",
    "by_category",
    "category",
    "spent",
    "plan",
    "difference",
    "not_planned",
    "changes",
    "last_month",
    "change",
    "subscriptions",
    "added",
    "price_changed",
    "unused",
    "goals",
    "goal",
    "progress",
    "expected",
    "target_date",
    "moved",
    "emergency_fund",
    "health",
    "wins",
    "try_next",
    "nothing",
    "print_hint",
    "sources",
)
_DIGIT: Final = re.compile(r"[0-9\u0966-\u096F]")


# --- text -----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ReviewText:
    sentences: dict[str, dict[str, str]]
    alert: dict[str, dict[str, str]]
    labels: dict[str, dict[str, str]]
    ready_alert_days: int
    max_months: int
    top_changes: int
    narrated_wins: int
    last_verified: str


def _texts(where: str, value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or any(not str(value.get(lang) or "").strip() for lang in LANGUAGES):
        raise RuleFileError(f"review.yaml: {where} needs text in {list(LANGUAGES)}")
    texts = {lang: str(value[lang]) for lang in LANGUAGES}
    if any(_DIGIT.search(text) for text in texts.values()):
        raise RuleFileError(f"review.yaml: {where} has digits; numbers must come from facts")
    return texts


def parse_text(data: dict[str, Any]) -> ReviewText:
    try:
        text = ReviewText(
            sentences={key: _texts(f"sentences.{key}", data["sentences"][key]) for key in SENTENCE_KEYS},
            alert={key: _texts(f"alert.{key}", data["alert"][key]) for key in ("title", "body")},
            labels={key: _texts(f"labels.{key}", data["labels"][key]) for key in LABEL_KEYS},
            ready_alert_days=int(data["ready_alert_days"]),
            max_months=int(data["max_months"]),
            top_changes=int(data["top_changes"]),
            narrated_wins=int(data["narrated_wins"]),
            last_verified=str(data["last_verified"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise RuleFileError(f"review.yaml: {error!r}") from None
    if not 1 <= text.ready_alert_days <= 28 or text.max_months < 1 or text.top_changes < 1:
        raise RuleFileError("review.yaml: need 1 <= ready_alert_days <= 28, max_months >= 1 and top_changes >= 1")
    return text


@lru_cache
def review_text() -> ReviewText:
    return parse_text(load_rule_file("review", REPO_ROOT / "config" / "coach"))


class ReviewNotFound(LookupError):
    pass


def parse_month(value: str) -> date:
    try:
        return datetime.strptime(value, MONTH_FORMAT).date()
    except ValueError:
        raise ReviewNotFound("Months are YYYY-MM.") from None


def month_name(day: date, language: str) -> str:
    return load_replies().month_year(day.year, day.month, language)


def _day(value: date, language: str) -> str:
    return format_day(value) if language == "en" else load_replies().day(value, language)


def _category(category: str, language: str) -> str:
    label = category_label(category)[language]
    return label.lower() if language == "en" else label


def _unit(months: int, language: str) -> str:
    return load_replies().label("month_one" if months == 1 else "month_many", language)


def _pct(value: Decimal | int) -> str:
    return f"{Decimal(value).normalize():f}%"


# --- which months -------------------------------------------------------------------------------------------


def data_months(finance: UserFinance | None, today: date, limit: int) -> list[date]:
    """Months that have ended and hold transactions, newest first."""
    if finance is None or not finance.accounts:
        return []
    this_month = today.replace(day=1)
    months = {t.txn_date.replace(day=1) for t in finance.transactions if t.txn_date < this_month}
    return sorted(months, reverse=True)[:limit]


def _finance(session: Session, user: User) -> UserFinance | None:
    source = profile_service.data_source(session, user.id)
    return load_finance(session, user.id, source.purpose) if source.purpose else None


def available_months(session: Session, user: User, now: datetime) -> list[date]:
    return data_months(_finance(session, user), now.astimezone(IST).date(), review_text().max_months)


def list_view(session: Session, user: User, now: datetime) -> dict[str, Any]:
    months = available_months(session, user, now)
    return {
        "as_of": now.astimezone(IST).date().isoformat(),
        "months": [
            {"month": m.strftime(MONTH_FORMAT), "label": {lang: month_name(m, lang) for lang in LANGUAGES}}
            for m in months
        ],
        "needs": [] if months else [{"key": "account_data", "reason": "No finished month of account data yet."}],
    }


# --- composing ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CategoryRow:
    category: str
    spent_variable: Decimal
    spent_fixed: Decimal
    plan_budget: Decimal | None
    plan_fixed: Decimal | None

    @property
    def spent(self) -> Decimal:
        return (self.spent_variable + self.spent_fixed).quantize(CENT)

    @property
    def plan(self) -> Decimal | None:
        if self.plan_budget is None and self.plan_fixed is None:
            return None
        return ((self.plan_budget or Decimal(0)) + (self.plan_fixed or Decimal(0))).quantize(CENT)

    @property
    def difference(self) -> Decimal | None:
        return None if self.plan is None else (self.spent - self.plan).quantize(CENT)

    @property
    def status(self) -> str:
        if self.difference is None:
            return "not_planned"
        return "over" if self.difference > 0 else "under" if self.difference < 0 else "on_plan"


def category_rows(profile: Profile, lines: Sequence[profile_service.PlanLine], start: date) -> list[CategoryRow]:
    end = month_end(start)
    excluded = profile_rules().spend_excluded
    fixed_groups = {line.stream.group_id for line in profile.figures.fixed} if profile.figures is not None else set()
    variable: dict[str, Decimal] = {}
    fixed: dict[str, Decimal] = {}
    for txn in profile.finance.transactions if profile.finance is not None else ():
        category = txn.category or "other"
        if txn.type != "DEBIT" or not start <= txn.txn_date <= end or category in excluded:
            continue
        target = fixed if txn.group_id is not None and txn.group_id in fixed_groups else variable
        target[category] = target.get(category, Decimal(0)) + txn.amount
    budget = {line.category: line.amount for line in lines}
    fixed_plan = profile.fixed_by_category
    names = set(variable) | set(fixed) | set(budget) | set(fixed_plan)
    rows = [
        CategoryRow(
            name,
            variable.get(name, Decimal(0)).quantize(CENT),
            fixed.get(name, Decimal(0)).quantize(CENT),
            budget.get(name),
            fixed_plan.get(name),
        )
        for name in names
    ]
    return sorted(rows, key=lambda r: (-r.spent, -(r.plan or Decimal(0)), r.category))


def _calc(key: str, label: str, value: Any, how: str, now: datetime) -> dict[str, Any]:
    return fact(key, label, value, source=CALCULATION, source_ref=f"{ENGINE}:{how}", observed_at=now)


def _goal_moves(inputs: engine.PlanInputs | None, net_over: Decimal) -> dict[str, engine.GoalComparison]:
    if inputs is None or net_over == 0 or not inputs.goals:
        return {}
    change = engine.one_off(abs(net_over), 1, label="this month against plan", income=net_over < 0)
    sim = engine.simulate(inputs, [change])
    return {c.goal.id: c for c in sim.goals}


def _suggested(
    rows: Sequence[CategoryRow], inputs: engine.PlanInputs | None
) -> tuple[CategoryRow, Decimal, engine.Simulation | None] | None:
    caps = engine.plan_rules()
    candidates = [r for r in rows if r.plan_budget and r.plan_budget > 0 and caps.cap_for(r.category) > 0]
    if not candidates:
        return None
    over = [r for r in candidates if (r.difference or 0) > 0]
    pick = (
        max(over, key=lambda r: (r.difference or 0, r.category))
        if over
        else max(candidates, key=lambda r: (r.plan_budget or 0, r.category))
    )
    pct = min(drift_rules().option_cut_pct, caps.cap_for(pick.category))
    sim = None
    if inputs is not None and pick.category in inputs.variable:
        sim = engine.simulate(inputs, [engine.category_change(pick.category, -pct, 0, caps)])
    return pick, pct, sim


def compose(
    session: Session,
    user: User,
    month: date,
    now: datetime,
    *,
    llm: LLMProvider | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    """The review of `month` (its first day). Raises ReviewNotFound when the month hasn't ended or holds no data."""
    text = review_text()
    profile = profile_service.build_profile(session, user, now, with_net_worth=False)
    today = profile.today
    finance = profile.finance
    if not profile.has_data or finance is None or month not in data_months(finance, today, 10_000):
        raise ReviewNotFound("No review for that month yet.")
    lang = language if language in LANGUAGES else (user.language if user.language in LANGUAGES else "en")
    end = month_end(month)
    previous_start = add_months(month, -1)
    has_previous = any(previous_start <= t.txn_date <= month_end(previous_start) for t in finance.transactions)
    figures = month_figures(finance, month)
    insights = compute_insights(finance, month, today)
    previous = compute_insights(finance, previous_start, today) if has_previous else None
    lines = profile_service.budget_lines(session, profile)
    rows = category_rows(profile, lines, month)
    try:
        inputs: engine.PlanInputs | None = planner.plan_inputs(session, profile)[0]
    except planner.PlanUnavailable:
        inputs = None
    facts: list[dict[str, Any]] = []
    source = ", ".join(figures.sources) or CALCULATION
    span = f"transactions {month.isoformat()}..{end.isoformat()} ({figures.transactions} transactions)"
    observed = profile.observed

    def from_data(key: str, label: str, value: Any, ref: str = span) -> None:
        facts.append(fact(key, label, value, source=source, source_ref=ref, observed_at=observed))

    facts.append(_calc("month", "Month reviewed", month.strftime(MONTH_FORMAT), "compose (month)", now))
    from_data("income", "Money in (not transfers, refunds or interest)", figures.income)
    from_data("spending", "Spending (not transfers or investments)", figures.spending)
    facts.append(_calc("savings", "Kept (money in - spending)", (figures.income - figures.spending), "savings", now))

    # Spending against plan.
    category_views = []
    for row in rows:
        c = row.category
        label = category_label(c)["en"].lower()
        from_data(f"cat_{c}_spent", f"Spent on {label}", row.spent, f"{span}, category {c}")
        if row.plan_budget is not None:
            line = next(x for x in lines if x.category == c)
            budget_source = CALCULATION if line.source == "default" else USER_INPUT
            facts.append(
                fact(
                    f"cat_{c}_plan_budget",
                    f"Budget plan for {label}",
                    row.plan_budget,
                    source=budget_source,
                    source_ref=f"budget_plans/{c}" if line.source != "default" else "core.decision.budget:round_amount",
                    observed_at=line.set_at or observed,
                )
            )
        if row.plan_fixed is not None:
            facts.append(
                _calc(
                    f"cat_{c}_plan_fixed", f"Usual fixed costs in {label}", row.plan_fixed, "profile fixed costs", now
                )
            )
        if row.plan is not None:
            facts.append(_calc(f"cat_{c}_plan", f"Plan for {label}", row.plan, "plan (budget + fixed costs)", now))
            facts.append(_calc(f"cat_{c}_difference", f"{label}: against plan", row.difference, "spent - plan", now))
        category_views.append(
            {
                "category": c,
                "label": category_label(c),
                "spent": str(row.spent),
                "spent_variable": str(row.spent_variable),
                "spent_fixed": str(row.spent_fixed),
                "plan": None if row.plan is None else str(row.plan),
                "plan_budget": None if row.plan_budget is None else str(row.plan_budget),
                "plan_fixed": None if row.plan_fixed is None else str(row.plan_fixed),
                "difference": None if row.difference is None else str(row.difference),
                "status": row.status,
            }
        )
    planned = [r for r in rows if r.plan is not None]
    planned_spent = sum((r.spent for r in planned), Decimal(0)).quantize(CENT)
    planned_total = sum((r.plan or Decimal(0) for r in planned), Decimal(0)).quantize(CENT)
    if planned:
        facts.append(_calc("planned_spent", "Spent in planned categories", planned_spent, "sum of spent", now))
        facts.append(_calc("planned_total", "Plan for those categories", planned_total, "sum of plans", now))

    # Changes on the month before.
    changes: list[dict[str, Any]] = []
    if previous is not None:
        facts.append(
            _calc("previous_month", "Month compared with", previous_start.strftime(MONTH_FORMAT), "compose", now)
        )
        for name, now_amount, then_amount, delta in insights.category_changes:
            if delta == 0 or len(changes) >= text.top_changes:
                continue
            label = category_label(name)["en"].lower()
            facts.append(_calc(f"change_{name}_then", f"{label} last month", then_amount, "month_figures", now))
            facts.append(_calc(f"change_{name}_delta", f"{label}: change on last month", delta, "now - then", now))
            changes.append(
                {
                    "category": name,
                    "label": category_label(name),
                    "now": str(now_amount.quantize(CENT)),
                    "then": str(then_amount.quantize(CENT)),
                    "delta": str(delta.quantize(CENT)),
                    "direction": "up" if delta > 0 else "down",
                }
            )

    # Subscriptions.
    register, has_subscription_data = subscriptions.load_register(session, user, now)

    def sub_view(sub: subscriptions.Subscription, group: str) -> dict[str, Any]:
        for f in subscriptions.subscription_facts(sub, today):
            if f["key"] in ("amount", "yearly_cost", "price_from", "price_extra"):
                facts.append({**f, "key": f"sub_{group}_{sub.id}_{f['key']}"})
        return {
            "id": str(sub.id),
            "merchant": sub.merchant,
            "amount": str(sub.amount),
            "cadence": sub.cadence,
            "yearly_cost": str(sub.yearly_cost),
            "status": sub.status,
            "first_seen": sub.first_seen.isoformat(),
            "price_change": None
            if sub.price_extra is None
            else {"from": str(sub.price_from), "to": str(sub.amount), "extra": str(sub.price_extra)},
        }

    added = [sub_view(s, "added") for s in register.subscriptions if month <= s.first_seen <= end]
    changed = [
        sub_view(s, "changed")
        for s in register.subscriptions
        if s.price_extra is not None and s.latest is not None and month <= s.latest.txn_date <= end
    ]
    unused = [sub_view(s, "unused") for s in register.subscriptions if s.status == "marked_unused"]
    for key, items in (("added", added), ("changed", changed), ("unused", unused)):
        facts.append(_calc(f"subscriptions_{key}", f"Subscriptions {key}", len(items), "subscription register", now))

    # Goals.
    net_over = sum((r.difference or Decimal(0) for r in rows if r.plan_budget is not None), Decimal(0)).quantize(CENT)
    moves = _goal_moves(inputs, net_over)
    if moves:
        facts.append(
            _calc("month_net_over", "Planned spending against plan this month", net_over, "sum of (spent - plan)", now)
        )
    goal_views = []
    for goal in profile.active_goals:
        numbers = numbers_of(goal, today)
        gid = str(goal.id)
        facts += [{**f, "key": f"goal_{gid}_{f['key']}"} for f in goal_facts(goal, numbers, now)]
        comparison = moves.get(gid)
        goal_delta = comparison.delta_months if comparison is not None else None
        if goal_delta:
            facts.append(
                _calc(
                    f"goal_{gid}_month_delta_months",
                    f"{goal.name}: months moved by this month",
                    goal_delta,
                    "one-off next month (core.decision.scenarios:simulate)",
                    now,
                )
            )
        goal_views.append(
            {
                "id": gid,
                "name": goal.name,
                "type": goal.type,
                "target_amount": str(goal.target_amount),
                "current_savings": str(goal.current_savings),
                "target_date": goal.target_date.isoformat() if goal.target_date else None,
                "progress_pct": numbers.progress_pct,
                "remaining": str(numbers.remaining),
                "required_monthly": None if numbers.required_monthly is None else str(numbers.required_monthly),
                "expected_completion": numbers.expected_completion.isoformat() if numbers.expected_completion else None,
                "on_track": numbers.on_track,
                "month_delta_months": goal_delta or 0,
            }
        )

    # Emergency fund and health.
    keep = {"emergency_months", "emergency_fund_target_months", "override_emergency_fund_target_months", "liquid"}
    facts += [f for f in profile_service.profile_facts(profile) if f["key"] in keep]
    health_max = sum(health_rules().weights.values())
    facts.append(
        fact(
            "health_max",
            "Health score out of",
            health_max,
            source=CONFIG,
            source_ref="config/rules/health.yaml:weights",
            observed_at=health_rules().last_verified,
        )
    )
    facts.append(_calc("health_score", "Financial health score", insights.health.score, "core.signals.health", now))
    health_change = None
    if previous is not None:
        health_change = insights.health.score - previous.health.score
        facts.append(
            _calc("health_previous", "Health score last month", previous.health.score, "core.signals.health", now)
        )
        facts.append(_calc("health_change", "Change in health score", health_change, "score - last month's", now))

    # Wins and the scenario to try.
    wins = sorted(
        (r for r in rows if r.plan_budget is not None and r.difference is not None and r.difference < 0),
        key=lambda r: (r.difference or 0, r.category),
    )
    for row in wins:
        facts.append(
            _calc(
                f"win_{row.category}_under",
                f"{row.category}: under plan by",
                -(row.difference or 0),
                "plan - spent",
                now,
            )
        )
    suggestion = _suggested(rows, inputs)
    scenario_view = None
    if suggestion is not None:
        pick, pct, sim = suggestion
        scenario = {"type": "category_change", "category": pick.category, "pct": f"{-pct.normalize():f}"}
        saving = ((pick.plan_budget or Decimal(0)) * pct / 100).quantize(CENT)
        facts.append(
            fact(
                "scenario_pct",
                "Modelled cut (%)",
                pct,
                source=CONFIG,
                source_ref="config/rules/budget.yaml:nudges.option_cut_pct",
                observed_at=drift_rules().last_verified,
            )
        )
        facts.append(_calc("scenario_saving", "Freed a month by the cut", saving, "plan x cut", now))
        moved = []
        for move in sim.goals if sim is not None else ():
            if move.delta_months:
                moved.append(
                    {
                        "goal_id": move.goal.id,
                        "name": move.goal.name,
                        "delta_months": move.delta_months,
                        "baseline_completion": move.baseline.completion.isoformat()
                        if move.baseline.completion
                        else None,
                        "scenario_completion": move.scenario.completion.isoformat()
                        if move.scenario.completion
                        else None,
                    }
                )
                facts.append(
                    _calc(
                        f"scenario_goal_{move.goal.id}_delta_months",
                        f"{move.goal.name}: months with the cut",
                        move.delta_months,
                        "core.decision.scenarios:simulate",
                        now,
                    )
                )
        labels = {
            lang: text.sentences["scenario_label"][lang].format(
                category=category_label(pick.category)[lang], cut=_pct(pct)
            )
            for lang in LANGUAGES
        }
        scenario_view = {
            "category": pick.category,
            "pct": scenario["pct"],
            "saving": str(saving),
            "label": labels["en"],
            "labels": labels,
            "scenarios": [scenario],
            "route": PLAN_ROUTE,
            "params": {"scenarios": [scenario]},
            "goals": moved,
        }

    view: dict[str, Any] = {
        "month": month.strftime(MONTH_FORMAT),
        "label": {lang: month_name(month, lang) for lang in LANGUAGES},
        "as_of": today.isoformat(),
        "from": month.isoformat(),
        "to": end.isoformat(),
        "data_source": {"purpose": profile.source.purpose, "sources": list(figures.sources)},
        "summary": {
            "income": str(figures.income.quantize(CENT)),
            "spending": str(figures.spending.quantize(CENT)),
            "savings": str((figures.income - figures.spending).quantize(CENT)),
            "transactions": figures.transactions,
        },
        "categories": category_views,
        "planned": {"spent": str(planned_spent), "plan": str(planned_total)},
        "changes": {
            "previous_month": previous_start.strftime(MONTH_FORMAT) if previous is not None else None,
            "items": changes,
        },
        "subscriptions": {
            "has_data": has_subscription_data,
            "added": added,
            "price_changed": changed,
            "unused": unused,
        },
        "goals": goal_views,
        "emergency_fund": {
            "months": None if profile.emergency_months is None else str(profile.emergency_months),
            "target_months": str(profile.target_months),
            "liquid": None if profile.liquid is None else str(profile.liquid),
            "essential_monthly": str(profile.essential),
        },
        "health": {
            "score": insights.health.score,
            "max": health_max,
            "band": insights.health.band,
            "previous_score": None if previous is None else previous.health.score,
            "change": health_change,
        },
        "wins": [
            {"category": r.category, "label": category_label(r.category), "under": str(-(r.difference or 0))}
            for r in wins
        ],
        "suggested_scenario": scenario_view,
        "disclosure": coach_disclosure(),
        "rules": {"source": TEXT_SOURCE, "last_verified": text.last_verified},
        "facts": facts,
    }
    composed = {lang: narrate(view, lang) for lang in LANGUAGES}
    view["narration"] = _narration(composed, facts, lang, llm, user)
    return view


# --- narration ------------------------------------------------------------------------------------------------


def narrate(view: dict[str, Any], language: str) -> str:
    """The review in a few sentences, from the composed view only."""
    s, wins_n = review_text().sentences, review_text().narrated_wins
    month = date.fromisoformat(view["from"])
    summary = view["summary"]
    out: list[str] = []
    income, spending, savings = (Decimal(summary[k]) for k in ("income", "spending", "savings"))
    values = {"month": month_name(month, language), "income": format_inr(income), "spending": format_inr(spending)}
    if savings >= 0:
        out.append(s["summary_saved"][language].format(savings=format_inr(savings), **values))
    else:
        out.append(s["summary_short"][language].format(short=format_inr(-savings), **values))
    if any(row["plan"] is not None for row in view["categories"]):
        planned = view["planned"]
        out.append(
            s["plan"][language].format(
                spent=format_inr(Decimal(planned["spent"])), plan=format_inr(Decimal(planned["plan"]))
            )
        )
    changes = view["changes"]
    if changes["items"]:
        top = changes["items"][0]
        out.append(
            s[f"change_{top['direction']}"][language].format(
                previous=month_name(date.fromisoformat(changes["previous_month"] + "-01"), language),
                category=_category(top["category"], language),
                amount=format_inr(abs(Decimal(top["delta"]))),
            )
        )
    if any(row["plan_budget"] is not None for row in view["categories"]):
        if view["wins"]:
            items = "; ".join(
                s["win_item"][language].format(
                    category=_category(win["category"], language), amount=format_inr(Decimal(win["under"]))
                )
                for win in view["wins"][:wins_n]
            )
            out.append(s["wins"][language].format(items=items))
        else:
            out.append(s["no_wins"][language])
    subs = view["subscriptions"]
    counts = {
        key: len(subs[name]) for key, name in (("added", "added"), ("changed", "price_changed"), ("unused", "unused"))
    }
    if any(counts.values()):
        out.append(s["subscriptions"][language].format(**{k: str(v) for k, v in counts.items()}))
    for goal in view["goals"]:
        progress = _pct(goal["progress_pct"])
        if goal["expected_completion"]:
            when = _day(date.fromisoformat(goal["expected_completion"]), language)
            out.append(s["goal"][language].format(goal=goal["name"], progress=progress, date=when))
        else:
            out.append(s["goal_no_date"][language].format(goal=goal["name"], progress=progress))
        delta = int(goal["month_delta_months"])
        if delta:
            key = "goal_later" if delta > 0 else "goal_earlier"
            out.append(
                s[key][language].format(goal=goal["name"], months=str(abs(delta)), unit=_unit(abs(delta), language))
            )
    fund = view["emergency_fund"]
    if fund["months"] is not None:
        target = f"{Decimal(fund['target_months']).normalize():f}"
        out.append(s["emergency"][language].format(months=fund["months"], target=target))
    health = view["health"]
    if health["previous_score"] is not None and changes["previous_month"]:
        change = int(health["change"] or 0)
        key = "health_up" if change > 0 else "health_down" if change < 0 else "health_same"
        out.append(
            s[key][language].format(
                score=str(health["score"]),
                max=str(health["max"]),
                change=str(abs(change)),
                previous=month_name(date.fromisoformat(changes["previous_month"] + "-01"), language),
            )
        )
    if view["suggested_scenario"] is not None:
        out.append(s["scenario"][language].format(scenario=view["suggested_scenario"]["labels"][language]))
    return " ".join(out)


def _narration(
    composed: dict[str, str], facts: list[dict[str, Any]], language: str, llm: LLMProvider | None, user: User
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "language": language,
        "text": composed[language],
        "texts": composed,
        "narrated_by": "template",
        "rejected": [],
    }
    if llm is None:
        return result
    allowed = [{"key": f["key"], "label": f["label"], "value": f["value"]} for f in facts]
    try:
        with llm_scope(f"review:{user.id}", [user.name, user.phone]):
            answer = llm.draft(
                NARRATION_TASK, allowed, {"language": LANGUAGE_NAMES[language], "text": composed[language]}
            )
    except LLMError as error:
        result["rejected"] = [str(error)]
        return result
    provider = str(getattr(llm, "last_provider", None) or llm.name)
    if provider == "mock":
        result["rejected"] = ["no real LLM is configured"]
        return result
    problems = check_rephrased(answer, facts=facts, composed=composed[language])
    if problems:
        result["rejected"] = problems
        return result
    result.update(text=answer.strip(), narrated_by=provider)
    return result


# --- the review-ready alert -----------------------------------------------------------------------------------


def ready_drafts(session: Session, user: User, now: datetime) -> list[AlertDraft]:
    """On the first `ready_alert_days` days of a month, "Your <month> review is ready" for last month, when there is
    data for it; kept fresh (not raised again) for the rest of the month."""
    text = review_text()
    today = now.astimezone(IST).date()
    month = add_months(today.replace(day=1), -1)
    finance = _finance(session, user)
    if month not in data_months(finance, today, 1) or finance is None:
        return []
    figures = month_figures(finance, month)
    source = ", ".join(figures.sources) or CALCULATION
    span = f"transactions {month.isoformat()}..{month_end(month).isoformat()} ({figures.transactions} transactions)"
    observed = max(a.evidence.observed_at for a in finance.accounts)
    facts = [
        _calc("month", "Month reviewed", month.strftime(MONTH_FORMAT), "ready_drafts (last month)", now),
        fact("income", "Money in", figures.income, source=source, source_ref=span, observed_at=observed),
        fact("spending", "Spending", figures.spending, source=source, source_ref=span, observed_at=observed),
    ]
    texts = {
        lang: {
            part: text.alert[part][lang].format(
                month=month_name(month, lang), income=format_inr(figures.income), spending=format_inr(figures.spending)
            )
            for part in ("title", "body")
        }
        for lang in LANGUAGES
    }
    key = month.strftime(MONTH_FORMAT)
    return [
        AlertDraft(
            type=READY_TYPE,
            dedupe_key=f"{READY_TYPE}:{key}",
            severity="low",
            title=texts["en"]["title"],
            body=texts["en"]["body"],
            data={
                "month": key,
                "income": str(figures.income),
                "spending": str(figures.spending),
                "route": REVIEW_ROUTE,
                "params": {"month": key},
                "suggestions": [
                    {"kind": "open", "text": texts["en"]["title"], "route": REVIEW_ROUTE, "params": {"month": key}}
                ],
                "text": texts,
                "facts": facts,
            },
            may_create=today.day <= text.ready_alert_days,
        )
    ]
