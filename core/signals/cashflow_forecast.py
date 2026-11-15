"""EMI bounce predictor (spec §6.5): a deterministic 14-day balance projection per account.

1. Start from the account's latest balance, on its balance date.
2. Each following day: minus the baseline daily spend (median daily non-recurring debits over the last 90 days),
   plus recurring credits on their latest likely date (usual day + credit_delay_days), minus other recurring
   debits on their usual day.
3. For each EMI due in the window: shortfall = EMI + buffer - projected balance that day (before the EMI).
   Later EMIs assume earlier shortfalls were covered, so suggestions never double count.
Config: config/rules/emi_predictor.yaml.
"""

from __future__ import annotations

import calendar
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

from core.money import format_inr, ordinal
from core.rules import load_rule_file
from core.signals.context import AccountView, Stream, UserFinance
from core.signals.normalise import recurring_rules

ENGINE = "core.signals.cashflow_forecast"


@dataclass(frozen=True)
class EmiRules:
    horizon_days: int
    min_lead_days: int
    credit_delay_days: int
    discretionary_window_days: int
    buffer: Decimal
    high_severity_lead_days: int


@lru_cache
def emi_rules() -> EmiRules:
    data = load_rule_file("emi_predictor")
    return EmiRules(
        horizon_days=int(data["horizon_days"]),
        min_lead_days=int(data["min_lead_days"]),
        credit_delay_days=int(data["credit_delay_days"]),
        discretionary_window_days=int(data["discretionary_window_days"]),
        buffer=Decimal(str(data["buffer"])),
        high_severity_lead_days=int(data["high_severity_lead_days"]),
    )


@dataclass(frozen=True)
class Suggestion:
    kind: str
    text: str
    amount: Decimal | None = None
    from_account: str | None = None


@dataclass(frozen=True)
class EmiRisk:
    account: AccountView
    account_label: str
    emi: Stream
    due_date: date
    lead_days: int
    starting_balance: Decimal
    daily_spend: Decimal
    projected_balance: Decimal
    buffer: Decimal
    shortfall: Decimal
    salary: Stream | None
    suggestions: tuple[Suggestion, ...]
    facts: tuple[dict[str, Any], ...] = field(default=())


def is_emi_stream(stream: Stream) -> bool:
    rules = recurring_rules()
    return (
        stream.type == "DEBIT"
        and stream.mode.upper() in rules.emi_candidate_modes
        and (stream.category or "") not in rules.not_emi_categories
    )


def median_daily_spend(finance: UserFinance, account_id: Any, end: date, window_days: int) -> Decimal:
    """Median over every day in the window (days with no spend count as zero) of non-recurring debits."""
    start = end - timedelta(days=window_days - 1)
    per_day: dict[date, Decimal] = defaultdict(Decimal)
    for txn in finance.transactions:
        if (
            txn.account_id == account_id
            and txn.type == "DEBIT"
            and not txn.is_recurring
            and start <= txn.txn_date <= end
        ):
            per_day[txn.txn_date] += txn.amount
    days = [per_day.get(start + timedelta(days=offset), Decimal(0)) for offset in range(window_days)]
    return Decimal(statistics.median(days))


def _month_starts(start: date, end: date) -> list[date]:
    first = date(start.year, start.month, 1)
    first = (first - timedelta(days=1)).replace(day=1)  # a late credit from last month can land in the window
    months = []
    while first <= end:
        months.append(first)
        first = (first + timedelta(days=32)).replace(day=1)
    return months


def expected_dates(stream: Stream, start: date, end: date, *, delay_days: int) -> list[date]:
    """Dates in [start, end] the stream is expected, skipping occurrences that already happened."""
    tolerance = recurring_rules().day_tolerance
    found = []
    for month in _month_starts(start, end):
        nominal = month.replace(day=min(stream.day, calendar.monthrange(month.year, month.month)[1]))
        if stream.last_date >= nominal - timedelta(days=tolerance):
            continue  # this month's occurrence has already been seen
        expected = nominal + timedelta(days=delay_days)
        if start <= expected <= end:
            found.append(expected)
    return found


@dataclass(frozen=True)
class _Flows:
    """One account's expected money movements over the horizon (steps 1 and 2 of the module docstring)."""

    start: date
    end: date
    daily: Decimal
    flows: dict[date, Decimal]
    credits: dict[date, list[Stream]]
    dues: dict[date, list[Stream]]
    streams: list[Stream]


def _account_flows(finance: UserFinance, account: AccountView, config: EmiRules) -> _Flows:
    streams = [stream for stream in finance.streams if stream.account_id == account.id]
    emis = [stream for stream in streams if is_emi_stream(stream)]
    start = account.as_of + timedelta(days=1)
    end = start + timedelta(days=config.horizon_days - 1)
    daily = median_daily_spend(finance, account.id, account.as_of, config.discretionary_window_days)
    flows: dict[date, Decimal] = defaultdict(Decimal)
    credits: dict[date, list[Stream]] = defaultdict(list)
    for stream in streams:
        if stream in emis:
            continue
        if stream.type == "CREDIT":
            for when in expected_dates(stream, start, end, delay_days=config.credit_delay_days):
                flows[when] += stream.amount
                credits[when].append(stream)
        else:
            for when in expected_dates(stream, start, end, delay_days=0):
                flows[when] -= stream.amount
    dues: dict[date, list[Stream]] = defaultdict(list)
    for stream in emis:
        for when in expected_dates(stream, start, end, delay_days=0):
            dues[when].append(stream)
    return _Flows(start, end, daily, flows, credits, dues, streams)


@dataclass(frozen=True)
class ProjectedDay:
    day: date
    balance: Decimal  # expected balance that day, before any EMI due that day
    emis: tuple[Stream, ...]
    credits: tuple[Stream, ...]


@dataclass(frozen=True)
class Projection:
    account: AccountView
    account_label: str
    daily_spend: Decimal
    days: tuple[ProjectedDay, ...]
    facts: tuple[dict[str, Any], ...]


def project_balances(finance: UserFinance, today: date, rules: EmiRules | None = None) -> list[Projection]:
    """The day-by-day balance behind the EMI predictor, for each account with an EMI. Unlike the risk check, a
    shortfall is not assumed covered: the line shows what happens if nothing changes. Accounts whose balance is too
    old to project from are left out."""
    config = rules or emi_rules()
    projections: list[Projection] = []
    for account in finance.accounts:
        plan = _account_flows(finance, account, config)
        if not any(plan.dues.values()) or today > plan.end:
            continue
        balance, days = account.balance, []
        for offset in range(config.horizon_days):
            day = plan.start + timedelta(days=offset)
            balance += plan.flows.get(day, Decimal(0)) - plan.daily
            emis = tuple(sorted(plan.dues.get(day, []), key=lambda stream: stream.amount))
            days.append(ProjectedDay(day, balance, emis, tuple(plan.credits.get(day, []))))
            balance -= sum((emi.amount for emi in emis), Decimal(0))
        window_start = account.as_of - timedelta(days=config.discretionary_window_days - 1)
        observed = account.evidence.observed_at.isoformat()
        facts = [
            _fact("starting_balance", "Balance", account.balance, **account.evidence.as_dict()),
            _fact(
                "daily_spend",
                "Usual daily spend",
                plan.daily,
                source=ENGINE,
                source_ref=f"median daily non-recurring debits {window_start.isoformat()}..{account.as_of.isoformat()}",
                observed_at=observed,
            ),
            _fact(
                "projected_balance",
                "Expected balance each day",
                None,
                source=ENGINE,
                source_ref="balance - daily spend x days + expected credits - expected debits and EMIs",
                observed_at=observed,
            ),
        ]
        for stream in plan.streams:
            if is_emi_stream(stream) or (stream.type == "CREDIT" and any(stream in c for c in plan.credits.values())):
                facts.append(
                    _fact(
                        f"stream_{stream.group_id}",
                        stream.counterparty or stream.category or "",
                        stream.amount,
                        **stream.evidence.as_dict(),
                    )
                )
        projections.append(
            Projection(account, finance.account_label(account.id), plan.daily, tuple(days), tuple(facts))
        )
    return projections


def predict_emi_risks(finance: UserFinance, today: date, rules: EmiRules | None = None) -> list[EmiRisk]:
    config = rules or emi_rules()
    risks: list[EmiRisk] = []
    for account in finance.accounts:
        plan = _account_flows(finance, account, config)
        if not any(plan.dues.values()):
            continue
        if today > plan.end:
            continue  # balance is too old to project from
        start, daily, flows, dues, streams = plan.start, plan.daily, plan.flows, plan.dues, plan.streams
        salary = next((s for s in streams if s.type == "CREDIT" and s.category == "salary"), None)
        balance, covered = account.balance, Decimal(0)
        for offset in range(config.horizon_days):
            day = start + timedelta(days=offset)
            balance += flows.get(day, Decimal(0)) - daily
            for emi in sorted(dues.get(day, []), key=lambda stream: stream.amount):
                projected = balance + covered
                shortfall = max(Decimal(0), emi.amount + config.buffer - projected)
                covered += shortfall
                balance -= emi.amount
                if shortfall > 0 and day >= today:
                    risks.append(_risk(finance, account, emi, day, today, daily, projected, shortfall, salary, config))
    return risks


def _risk(
    finance: UserFinance,
    account: AccountView,
    emi: Stream,
    due: date,
    today: date,
    daily: Decimal,
    projected: Decimal,
    shortfall: Decimal,
    salary: Stream | None,
    config: EmiRules,
) -> EmiRisk:
    others = sorted((a for a in finance.accounts if a.id != account.id), key=lambda a: a.balance, reverse=True)
    suggestions: list[Suggestion] = []
    if others and others[0].balance >= shortfall:
        label = finance.account_label(others[0].id)
        suggestions.append(Suggestion("move_funds", f"Move {format_inr(shortfall)} from {label}", shortfall, label))
    after = f" after your salary (usually the {ordinal(salary.day)})" if salary else ""
    suggestions.append(Suggestion("request_due_date_change", f"Ask the lender to move the due date{after}"))
    suggestions.append(Suggestion("pay_partial_in_advance", "Pay part of the EMI in advance"))
    window_start = account.as_of - timedelta(days=config.discretionary_window_days - 1)
    facts: list[dict[str, Any]] = [
        _fact("starting_balance", "Balance", account.balance, **account.evidence.as_dict()),
        _fact("emi_amount", "EMI", emi.amount, **emi.evidence.as_dict()),
        _fact(
            "emi_due_date",
            "EMI due",
            due.isoformat(),
            source=ENGINE,
            source_ref=f"recurring stream {emi.group_id}: usually the {ordinal(emi.day)}",
            observed_at=emi.evidence.observed_at.isoformat(),
        ),
        _fact(
            "daily_spend",
            "Usual daily spend",
            daily,
            source=ENGINE,
            source_ref=f"median daily non-recurring debits {window_start.isoformat()}..{account.as_of.isoformat()}",
            observed_at=account.evidence.observed_at.isoformat(),
        ),
        _fact(
            "projected_balance",
            "Expected balance on the due date",
            projected,
            source=ENGINE,
            source_ref="balance - daily spend x days + expected credits - expected debits",
            observed_at=account.evidence.observed_at.isoformat(),
        ),
        _fact(
            "buffer",
            "Buffer",
            config.buffer,
            source="config/rules/emi_predictor.yaml",
            source_ref="buffer",
            observed_at=account.evidence.observed_at.isoformat(),
        ),
        _fact(
            "shortfall",
            "Shortfall",
            shortfall,
            source=ENGINE,
            source_ref="EMI + buffer - expected balance",
            observed_at=account.evidence.observed_at.isoformat(),
        ),
    ]
    if salary is not None:
        facts.append(_fact("salary_usual_day", "Salary usually on", salary.day, **salary.evidence.as_dict()))
    if suggestions[0].kind == "move_funds":
        facts.append(
            _fact("move_from_balance", "Balance available to move", others[0].balance, **others[0].evidence.as_dict())
        )
    return EmiRisk(
        account=account,
        account_label=finance.account_label(account.id),
        emi=emi,
        due_date=due,
        lead_days=(due - today).days,
        starting_balance=account.balance,
        daily_spend=daily,
        projected_balance=projected,
        buffer=config.buffer,
        shortfall=shortfall,
        salary=salary,
        suggestions=tuple(suggestions),
        facts=tuple(facts),
    )


def _fact(key: str, label: str, value: Any, *, source: str, source_ref: str, observed_at: str) -> dict[str, Any]:
    rendered = str(value) if isinstance(value, Decimal) else value
    return {
        "key": key,
        "label": label,
        "value": rendered,
        "source": source,
        "source_ref": source_ref,
        "observed_at": observed_at,
    }


def risk_title(risk: EmiRisk) -> str:
    when = ordinal(risk.due_date.day)
    first = risk.suggestions[0]
    if first.kind == "move_funds":
        return f"EMI on {when} may bounce — move {format_inr(risk.shortfall)} from {first.from_account}?"
    return f"EMI on {when} may bounce — {format_inr(risk.shortfall)} short"


def risk_body(risk: EmiRisk) -> str:
    lender = f" to {risk.emi.counterparty}" if risk.emi.counterparty else ""
    salary = f" Your salary usually arrives on the {ordinal(risk.salary.day)}." if risk.salary else ""
    return (
        f"Your {format_inr(risk.emi.amount)} EMI{lender} is due on the {ordinal(risk.due_date.day)}. "
        f"We expect {format_inr(risk.projected_balance)} in your {risk.account_label} that day.{salary}"
    )
