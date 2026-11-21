"""Spending insights and "Saathi noticed" tips (M12), ported from v1's services/api/src/insights.ts.

Pure functions over the account data fetched under the `insights` consent (core.signals.context.UserFinance):
- a month's income (credits that are not transfers, refunds or interest), spending by category (debits that are not
  transfers to yourself or investments; EMIs included), what was invested, EMIs paid, and savings (income minus
  spending); the same for the month before, and the change;
- upcoming obligations: recurring debits expected in the next 30 days (core.signals.cashflow_forecast);
- tips from deterministic rules (config/rules/insights.yaml): spending changed by 5% or more, an EMI due within
  7 days, a projected EMI shortfall (the EMI predictor), a low emergency fund against spending or the emergency-fund
  goal, and a policy renewing within 30 days;
- the inputs of the financial health score (core/signals/health.py).
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from core.decision.goals import add_months
from core.money import format_day, format_inr
from core.rules import load_rule_file
from core.signals.cashflow_forecast import EmiRisk, expected_dates, is_emi_stream, predict_emi_risks
from core.signals.context import PolicyView, Stream, TxnView, UserFinance
from core.signals.health import HealthInputs, HealthScore, compute_health, health_rules

ENGINE: Final = "core.signals.insights"
RULES_SOURCE: Final = "config/rules/insights.yaml"
_MONTH_NAMES: Final = tuple(calendar.month_name)[1:]


@dataclass(frozen=True)
class InsightsRules:
    income_excluded: frozenset[str]
    spend_excluded: frozenset[str]
    invested: frozenset[str]
    upcoming_days: int
    average_months: int
    min_change: Decimal
    emi_within_days: int
    fund_min_months: Decimal
    fund_guideline_months: Decimal
    renewal_within_days: int
    last_verified: str


@lru_cache
def insights_rules() -> InsightsRules:
    data = load_rule_file("insights")
    tips = data["tips"]
    return InsightsRules(
        income_excluded=frozenset(data["income_excluded_categories"]),
        spend_excluded=frozenset(data["spend_excluded_categories"]),
        invested=frozenset(data["invested_categories"]),
        upcoming_days=int(data["upcoming_days"]),
        average_months=int(data["average_months"]),
        min_change=Decimal(str(tips["spending_change"]["min_change"])),
        emi_within_days=int(tips["emi_due"]["within_days"]),
        fund_min_months=Decimal(str(tips["emergency_fund"]["min_months"])),
        fund_guideline_months=Decimal(str(tips["emergency_fund"]["guideline_months"])),
        renewal_within_days=int(tips["policy_renewal"]["within_days"]),
        last_verified=str(data["last_verified"]),
    )


def month_label(start: date) -> str:
    return f"{_MONTH_NAMES[start.month - 1]} {start.year}"


def month_end(start: date) -> date:
    return start.replace(day=calendar.monthrange(start.year, start.month)[1])


def _q(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class MonthFigures:
    start: date
    end: date
    income: Decimal
    spending: Decimal
    invested: Decimal
    emis: Decimal
    by_category: dict[str, Decimal]
    transactions: int
    sources: tuple[str, ...]

    @property
    def savings(self) -> Decimal:
        return self.income - self.spending

    @property
    def savings_rate(self) -> Decimal | None:
        return self.savings / self.income if self.income > 0 else None


def _emi_groups(finance: UserFinance) -> set[Any]:
    return {stream.group_id for stream in finance.streams if is_emi_stream(stream)}


def is_emi_payment(txn: TxnView, emi_groups: set[Any]) -> bool:
    return txn.type == "DEBIT" and ((txn.group_id is not None and txn.group_id in emi_groups) or txn.category == "emi")


def month_figures(finance: UserFinance, start: date, rules: InsightsRules | None = None) -> MonthFigures:
    config = rules or insights_rules()
    end = month_end(start)
    rows = [t for t in finance.transactions if start <= t.txn_date <= end]
    emi_groups = _emi_groups(finance)
    income = spending = invested = emis = Decimal(0)
    by_category: dict[str, Decimal] = defaultdict(Decimal)
    for txn in rows:
        category = txn.category or "other"
        if txn.type == "CREDIT":
            if category not in config.income_excluded:
                income += txn.amount
            continue
        if category in config.invested:
            invested += txn.amount
        if category in config.spend_excluded:
            continue
        spending += txn.amount
        by_category[category] += txn.amount
        if is_emi_payment(txn, emi_groups):
            emis += txn.amount
    sources = tuple(sorted({t.evidence.source for t in rows if t.evidence is not None}))
    ordered = dict(sorted(by_category.items(), key=lambda item: (-item[1], item[0])))
    return MonthFigures(start, end, income, spending, invested, emis, ordered, len(rows), sources)


@dataclass(frozen=True)
class Obligation:
    stream: Stream
    due: date
    kind: str

    @property
    def label(self) -> str:
        return self.stream.counterparty or self.stream.category or self.stream.mode


def upcoming_obligations(finance: UserFinance, today: date, days: int) -> list[Obligation]:
    end = today + timedelta(days=days - 1)
    found = [
        Obligation(stream, when, "emi" if is_emi_stream(stream) else (stream.category or "other"))
        for stream in finance.streams
        if stream.type == "DEBIT"
        for when in expected_dates(stream, today, end, delay_days=0)
    ]
    return sorted(found, key=lambda o: (o.due, -o.stream.amount, str(o.stream.group_id)))


def next_salary(finance: UserFinance, today: date, within_days: int = 45) -> tuple[Stream, date] | None:
    """The salary stream and the next date it is expected (on its usual day), if one is seen."""
    end = today + timedelta(days=within_days)
    dates = [
        (when, stream)
        for stream in finance.streams
        if stream.type == "CREDIT" and stream.category == "salary"
        for when in expected_dates(stream, today, end, delay_days=0)
    ]
    if not dates:
        return None
    when, stream = min(dates, key=lambda item: (item[0], -item[1].amount))
    return stream, when


@dataclass(frozen=True)
class EmergencyGoal:
    goal_id: str
    name: str
    target: Decimal
    saved: Decimal


@dataclass(frozen=True)
class Tip:
    id: str
    kind: str
    tone: str  # good, info, warn, alert
    title: str
    detail: str
    ask: str | None
    data: dict[str, Any]
    fact_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class InsightsResult:
    today: date
    month: MonthFigures
    previous: MonthFigures | None
    complete_month: bool
    change: Decimal | None
    category_changes: list[tuple[str, Decimal, Decimal, Decimal]]
    upcoming: list[Obligation]
    emi_streams: list[tuple[Stream, date | None]]
    liquid: Decimal
    average_spending: Decimal
    average_window: tuple[date, date]
    emergency_months: Decimal | None
    salary: tuple[Stream, date] | None
    due_before_salary: Decimal
    before_salary_window: tuple[date, date]
    risks: list[EmiRisk]
    health: HealthScore
    tips: list[Tip] = field(default_factory=list)


def average_spending(finance: UserFinance, last_month: date, months: int, rules: InsightsRules) -> Decimal:
    starts = [add_months(last_month, -offset) for offset in range(months)]
    total = sum((month_figures(finance, start, rules).spending for start in starts), Decimal(0))
    # An average shown to the user: whole rupees, so no stray paise appear in "₹86,231 a month".
    return _q((total / months).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def due_before(finance: UserFinance, today: date, salary: tuple[Stream, date] | None, window_days: int) -> Decimal:
    end = salary[1] - timedelta(days=1) if salary else today + timedelta(days=window_days - 1)
    if end < today:
        return Decimal(0)
    return sum(
        (o.stream.amount for o in upcoming_obligations(finance, today, (end - today).days + 1)),
        Decimal(0),
    )


def compute_insights(
    finance: UserFinance,
    month: date,
    today: date,
    *,
    emergency_goal: EmergencyGoal | None = None,
    policies: list[PolicyView] | None = None,
    rules: InsightsRules | None = None,
) -> InsightsResult:
    """`month` is the first day of the month to show."""
    config = rules or insights_rules()
    current = month_figures(finance, month, config)
    previous_start = add_months(month, -1)
    earliest = min((t.txn_date for t in finance.transactions), default=None)
    previous = (
        month_figures(finance, previous_start, config)
        if earliest is not None and earliest <= month_end(previous_start)
        else None
    )
    change = None
    if previous is not None and previous.spending > 0:
        change = (current.spending - previous.spending) / previous.spending
    before = previous.by_category if previous else {}
    category_changes = []
    for name in sorted(set(current.by_category) | set(before)):
        now_amount, then_amount = current.by_category.get(name, Decimal(0)), before.get(name, Decimal(0))
        category_changes.append((name, now_amount, then_amount, now_amount - then_amount))
    category_changes.sort(key=lambda item: (-abs(item[3]), item[0]))

    upcoming = upcoming_obligations(finance, today, config.upcoming_days)
    emi_streams = [
        (stream, next((o.due for o in upcoming if o.stream.group_id == stream.group_id), None))
        for stream in finance.streams
        if is_emi_stream(stream)
    ]
    liquid = sum((account.balance for account in finance.accounts), Decimal(0))
    window_start = add_months(month, -(config.average_months - 1))
    average = average_spending(finance, month, config.average_months, config)
    emergency_months = _q(liquid / average) if average > 0 else None
    salary = next_salary(finance, today)
    hrules = health_rules()
    window_days = hrules.no_salary_window_days
    due = due_before(finance, today, salary, window_days)
    before_end = salary[1] - timedelta(days=1) if salary else today + timedelta(days=window_days - 1)
    health = compute_health(
        HealthInputs(
            income=current.income,
            savings=current.savings,
            monthly_emis=current.emis,
            liquid=liquid,
            average_spending=average,
            due_before_salary=due,
        ),
        hrules,
    )
    risks = sorted(predict_emi_risks(finance, today), key=lambda risk: risk.due_date)
    result = InsightsResult(
        today=today,
        month=current,
        previous=previous,
        complete_month=month_end(month) < today,
        change=change,
        category_changes=category_changes,
        upcoming=upcoming,
        emi_streams=emi_streams,
        liquid=liquid,
        average_spending=average,
        average_window=(window_start, month_end(month)),
        emergency_months=emergency_months,
        salary=salary,
        due_before_salary=due,
        before_salary_window=(today, before_end),
        risks=risks,
        health=health,
    )
    result.tips.extend(_tips(result, emergency_goal, policies or [], config))
    return result


# --- "Saathi noticed" -----------------------------------------------------------------------------------------


def _tips(
    result: InsightsResult, goal: EmergencyGoal | None, policies: list[PolicyView], config: InsightsRules
) -> list[Tip]:
    tips: list[Tip] = []
    month, previous = result.month, result.previous
    if previous is not None and result.change is not None and abs(result.change) >= config.min_change:
        rose = result.change > 0
        pct = int((abs(result.change) * 100).to_integral_value(rounding=ROUND_HALF_UP))
        drivers = [c for c in result.category_changes if (c[3] > 0) == rose and c[3] != 0]
        top = drivers[0] if drivers else None
        mostly = f", mostly {top[0]} ({'+' if top[3] > 0 else '-'}{format_inr(abs(top[3]))})" if top else ""
        tips.append(
            Tip(
                id="spending_change",
                kind="spending_change",
                tone="warn" if rose else "good",
                title=f"Spending {'rose' if rose else 'fell'} {pct}% in {month_label(month.start)}",
                detail=(
                    f"{format_inr(month.spending)} against {format_inr(previous.spending)} in "
                    f"{month_label(previous.start)}{mostly}."
                ),
                ask="Where did my spending go up last month?" if rose else None,
                data={
                    "change_pct": pct,
                    "direction": "up" if rose else "down",
                    "spending": str(month.spending),
                    "previous_spending": str(previous.spending),
                    "top_category": top[0] if top else None,
                    "top_category_change": str(top[3]) if top else None,
                },
                fact_keys=("spending", "previous_spending", "spending_change"),
            )
        )
    soon = result.today + timedelta(days=config.emi_within_days)
    for obligation in result.upcoming:
        if obligation.kind != "emi" or obligation.due > soon:
            continue
        days = (obligation.due - result.today).days
        when = "today" if days == 0 else f"in {days} day{'' if days == 1 else 's'}"
        tips.append(
            Tip(
                id=f"emi_due:{obligation.stream.group_id}:{obligation.due.isoformat()}",
                kind="emi_due",
                tone="warn",
                title=f"EMI of {format_inr(obligation.stream.amount)} to {obligation.label} is due {when}",
                detail=f"Due on {format_day(obligation.due)}.",
                ask=f"My EMI of {format_inr(obligation.stream.amount)} is due on {format_day(obligation.due)}. "
                "Can I pay it on time?",
                data={
                    "amount": str(obligation.stream.amount),
                    "due_date": obligation.due.isoformat(),
                    "days_away": days,
                    "lender": obligation.label,
                },
                fact_keys=(f"upcoming_{obligation.stream.group_id}_{obligation.due.isoformat()}",),
            )
        )
    if result.risks:
        risk = result.risks[0]
        tips.append(
            Tip(
                id=f"shortfall:{risk.emi.group_id}:{risk.due_date.isoformat()}",
                kind="shortfall",
                tone="alert",
                title=f"You may be {format_inr(risk.shortfall)} short for your EMI on {format_day(risk.due_date)}",
                detail=(
                    f"Your {risk.account_label} is expected to hold {format_inr(risk.projected_balance)} that day, "
                    f"against an EMI of {format_inr(risk.emi.amount)}."
                ),
                ask="I may be short of cash before my salary. What are my options?",
                data={
                    "shortfall": str(risk.shortfall),
                    "due_date": risk.due_date.isoformat(),
                    "projected_balance": str(risk.projected_balance),
                    "emi_amount": str(risk.emi.amount),
                    "account_label": risk.account_label,
                },
                fact_keys=("shortfall",),
            )
        )
    months = result.emergency_months
    below_goal = goal is not None and goal.saved < goal.target
    if months is not None and (months < config.fund_min_months or below_goal):
        if months >= config.fund_guideline_months:
            tone = "good"
        else:
            tone = "info" if months >= config.fund_min_months else "warn"
        goal_text = (
            f" Your {goal.name} goal is {format_inr(goal.target)}; you've put {format_inr(goal.saved)} towards it."
            if goal is not None and below_goal
            else ""
        )
        tips.append(
            Tip(
                id="emergency_fund",
                kind="emergency_fund",
                tone=tone,
                title=f"Your bank balance covers {months} months of spending",
                detail=(
                    f"A common guideline is {config.fund_min_months} to {config.fund_guideline_months} months. "
                    f"You hold {format_inr(result.liquid)} against about {format_inr(result.average_spending)} "
                    f"spent a month.{goal_text}"
                ),
                ask="Help me build my emergency fund",
                data={
                    "months": str(months),
                    "liquid": str(result.liquid),
                    "average_spending": str(result.average_spending),
                    "min_months": str(config.fund_min_months),
                    "guideline_months": str(config.fund_guideline_months),
                    "goal_id": goal.goal_id if goal else None,
                    "goal_target": str(goal.target) if goal else None,
                    "goal_saved": str(goal.saved) if goal else None,
                },
                fact_keys=("liquid_balance", "average_spending", "emergency_months"),
            )
        )
    renew_by = result.today + timedelta(days=config.renewal_within_days)
    for policy in policies:
        if policy.renewal_date is None or not result.today <= policy.renewal_date <= renew_by:
            continue
        days = (policy.renewal_date - result.today).days
        tips.append(
            Tip(
                id=f"policy_renewal:{policy.id}",
                kind="policy_renewal",
                tone="info",
                title=f"{policy.possessive} {policy.insurer} policy renews in {days} days",
                detail=f"Renewal date {format_day(policy.renewal_date)}. Renew on time to keep your waiting periods.",
                ask=None,
                data={
                    "policy_id": str(policy.id),
                    "insurer": policy.insurer,
                    "owner": policy.owner_label,
                    "renewal_date": policy.renewal_date.isoformat(),
                    "days_away": days,
                },
                fact_keys=(f"policy_{policy.id}_renewal",),
            )
        )
    return tips
