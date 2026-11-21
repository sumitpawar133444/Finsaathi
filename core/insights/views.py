"""API views for spending insights, the health score and cash-flow what-ifs (M12), with a fact for every number.

Called only by the gateway tools in core/gateway/internal_tools.py, which have already checked the consent; they
read only data fetched under a consent given for the call's purpose (`purposes`). Facts carry:
- the AA source of the rows a figure was added up from (`aa:<provider>`), with the window and transaction count;
- `saathi_calculation` for what Saathi worked out, naming the function;
- `saathi_config` for thresholds and weights, naming the rule file and key;
- `user_input` for the user's own goal.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Sequence
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import IST
from core.decision.goals import add_months
from core.decision.loans import ENGINE as LOANS_ENGINE
from core.decision.loans import best_eligible, compare
from core.loans.catalogue import Category
from core.money import format_inr
from core.signals import health as health_engine
from core.signals import insights as engine
from core.signals import what_if as forecast
from core.signals.context import PolicyView, UserFinance, load_finance, visible_policies
from core.signals.insights import EmergencyGoal, InsightsResult, MonthFigures, month_end, month_label
from core.signals.what_if import Plan, WhatIfResult
from db.models import Goal, Policy, User

CALCULATION: Final = "saathi_calculation"
CONFIG: Final = "saathi_config"
USER_INPUT: Final = "user_input"
MONTH_FORMAT: Final = "%Y-%m"


class InsightsInputError(ValueError):
    pass


class NoAccountData(LookupError):
    """The consent is active but holds no account data to work from yet."""


def fact(
    key: str, label: str, value: Any, *, source: str, source_ref: str, observed_at: datetime | date | str
) -> dict[str, Any]:
    when = observed_at if isinstance(observed_at, str) else observed_at.isoformat()
    return {
        "key": key,
        "label": label,
        "value": str(value) if isinstance(value, Decimal) else value,
        "source": source,
        "source_ref": source_ref,
        "observed_at": when,
    }


def _ratio(value: Decimal | None) -> str | None:
    return None if value is None else str(value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def _newest(finance: UserFinance) -> datetime:
    return max(a.evidence.observed_at for a in finance.accounts)


def _aa_source(finance: UserFinance) -> str:
    return ", ".join(sorted({a.evidence.source for a in finance.accounts}))


def _masked(finance: UserFinance) -> str:
    return ", ".join(sorted(a.masked_number for a in finance.accounts))


# --- spending insights ----------------------------------------------------------------------------------------


def parse_month(value: str | None, today: date, earliest: date) -> date:
    """The first day of the month to show: `value` (YYYY-MM), else the last whole month (this month if the data
    starts this month)."""
    this_month = today.replace(day=1)
    if value is None:
        last_whole = add_months(this_month, -1)
        return last_whole if month_end(last_whole) >= earliest else this_month
    try:
        start = datetime.strptime(value, MONTH_FORMAT).date()
    except ValueError:
        raise InsightsInputError("month must be YYYY-MM.") from None
    if start > this_month:
        raise InsightsInputError("month can't be in the future.")
    if month_end(start) < earliest:
        raise InsightsInputError(f"Your insights consent covers account data from {earliest.isoformat()}.")
    return start


def emergency_goal(session: Session, user_id: uuid.UUID) -> EmergencyGoal | None:
    goal = session.execute(
        select(Goal)
        .where(Goal.user_id == user_id, Goal.type == "emergency_fund", Goal.status == "active")
        .order_by(Goal.created_at)
        .limit(1)
    ).scalar_one_or_none()
    if goal is None:
        return None
    return EmergencyGoal(str(goal.id), goal.name, goal.target_amount, goal.current_savings)


def uploaded_policies(session: Session, user: User, now: datetime) -> list[PolicyView]:
    """Policies the family uploaded to the vault (and those shared with view_policy); never policies fetched under
    an AA consent for another purpose."""
    fetched = set(session.execute(select(Policy.id).where(Policy.consent_id.is_not(None))).scalars())
    return [p for p in visible_policies(session, user, now) if p.id not in fetched]


def _month_facts(prefix: str, label: str, m: MonthFigures, finance: UserFinance) -> list[dict[str, Any]]:
    source = ", ".join(m.sources) or _aa_source(finance)
    observed = _newest(finance)
    span = f"{m.start.isoformat()}..{m.end.isoformat()}, {m.transactions} transactions, accounts {_masked(finance)}"

    def total(key: str, what: str, value: Decimal) -> dict[str, Any]:
        return fact(
            f"{prefix}{key}",
            f"{what}, {label}",
            value,
            source=source,
            source_ref=f"{engine.ENGINE}:month_figures#{key} ({span})",
            observed_at=observed,
        )

    facts = [
        total("income", "Income (credits that are not transfers, refunds or interest)", m.income),
        total("spending", "Spending (debits that are not transfers to yourself or investments)", m.spending),
        total("invested", "Invested", m.invested),
        total("emis", "EMIs paid", m.emis),
        fact(
            f"{prefix}savings",
            f"Saved (income - spending), {label}",
            m.savings,
            source=CALCULATION,
            source_ref=f"{engine.ENGINE}:MonthFigures.savings",
            observed_at=observed,
        ),
    ]
    if not prefix:
        facts += [
            total(f"spending_{name}", f"Spent on {name.replace('_', ' ')}", v) for name, v in m.by_category.items()
        ]
    return facts


def _config_facts() -> list[dict[str, Any]]:
    rules = engine.insights_rules()
    hrules = health_engine.health_rules()
    src, hsrc = engine.RULES_SOURCE, health_engine.RULES_SOURCE
    items: list[tuple[str, str, Any, str, str, str]] = [
        (
            "tip_min_change",
            "Spending change worth a tip (share)",
            rules.min_change,
            src,
            "tips.spending_change",
            rules.last_verified,
        ),
        (
            "tip_emi_days",
            "EMIs due within this many days get a tip",
            rules.emi_within_days,
            src,
            "tips.emi_due",
            rules.last_verified,
        ),
        (
            "tip_fund_min_months",
            "Emergency fund below this many months gets a tip",
            rules.fund_min_months,
            src,
            "tips.emergency_fund",
            rules.last_verified,
        ),
        (
            "tip_renewal_days",
            "Policies renewing within this many days get a tip",
            rules.renewal_within_days,
            src,
            "tips.policy_renewal",
            rules.last_verified,
        ),
    ]
    items += [
        (
            f"health_weight_{key}",
            f"Health score: most points for {health_engine.LABELS[key].lower()}",
            weight,
            hsrc,
            f"weights.{key}",
            hrules.last_verified,
        )
        for key, weight in hrules.weights.items()
    ]
    return [
        fact(key, label, value, source=CONFIG, source_ref=f"{file}:{where}", observed_at=verified)
        for key, label, value, file, where, verified in items
    ]


def _tip_view(tip: engine.Tip) -> dict[str, Any]:
    return {
        "id": tip.id,
        "kind": tip.kind,
        "tone": tip.tone,
        "title": tip.title,
        "detail": tip.detail,
        "ask": tip.ask,
        "data": tip.data,
        "fact_keys": list(tip.fact_keys),
    }


def insights_view(
    result: InsightsResult,
    finance: UserFinance,
    goal: EmergencyGoal | None,
    policies: Sequence[PolicyView],
    now: datetime,
) -> dict[str, Any]:
    m, prev = result.month, result.previous
    observed = _newest(finance)
    facts = _month_facts("", month_label(m.start), m, finance)
    facts.append(
        fact(
            "savings_rate",
            "Savings rate (saved / income)",
            _ratio(m.savings_rate),
            source=CALCULATION,
            source_ref=f"{engine.ENGINE}:MonthFigures.savings_rate",
            observed_at=observed,
        )
    )
    mom = None
    if prev is not None:
        facts += _month_facts("previous_", month_label(prev.start), prev, finance)
        pct = None
        if result.change is not None:
            pct = int((result.change * 100).to_integral_value(rounding=ROUND_HALF_UP))
            facts.append(
                fact(
                    "spending_change",
                    f"Change in spending from {month_label(prev.start)} (share)",
                    _ratio(result.change),
                    source=CALCULATION,
                    source_ref=f"{engine.ENGINE}:compute_insights (spending - previous) / previous",
                    observed_at=observed,
                )
            )
        mom = {
            "previous_month": prev.start.strftime(MONTH_FORMAT),
            "previous_month_label": month_label(prev.start),
            "previous_income": str(prev.income),
            "previous_spending": str(prev.spending),
            "change": _ratio(result.change),
            "change_pct": pct,
        }
    upcoming_items = []
    for o in result.upcoming:
        key = f"upcoming_{o.stream.group_id}_{o.due.isoformat()}"
        upcoming_items.append(
            {
                "id": str(o.stream.group_id),
                "label": o.label,
                "category": o.stream.category,
                "kind": o.kind,
                "amount": str(o.stream.amount),
                "due_date": o.due.isoformat(),
                "fact_key": key,
            }
        )
        facts.append(
            fact(key, f"{o.label}, expected {o.due.isoformat()}", o.stream.amount, **o.stream.evidence.as_dict())
        )
    upcoming_total = sum((o.stream.amount for o in result.upcoming), Decimal(0))
    facts.append(
        fact(
            "upcoming_total",
            f"Bills and EMIs expected in the next {engine.insights_rules().upcoming_days} days",
            upcoming_total,
            source=CALCULATION,
            source_ref="core.signals.cashflow_forecast:expected_dates over the recurring debits",
            observed_at=observed,
        )
    )
    monthly_emis = sum((s.amount for s, _ in result.emi_streams), Decimal(0))
    loans = []
    for stream, due in result.emi_streams:
        loans.append(
            {
                "id": str(stream.group_id),
                "lender": stream.counterparty,
                "amount": str(stream.amount),
                "usual_day": stream.day,
                "next_due": due.isoformat() if due else None,
            }
        )
        facts.append(
            fact(
                f"emi_{stream.group_id}",
                f"EMI to {stream.counterparty or 'lender'}",
                stream.amount,
                **stream.evidence.as_dict(),
            )
        )
    window = f"{result.average_window[0].isoformat()}..{result.average_window[1].isoformat()}"
    facts += [
        fact(
            "liquid_balance",
            "Bank balances",
            result.liquid,
            source=_aa_source(finance),
            source_ref=f"latest balances of accounts {_masked(finance)}",
            observed_at=observed,
        ),
        fact(
            "average_spending",
            f"Average monthly spending, {window}",
            result.average_spending,
            source=CALCULATION,
            source_ref=f"{engine.ENGINE}:average_spending over {engine.insights_rules().average_months} months",
            observed_at=observed,
        ),
        fact(
            "emergency_months",
            "Months of spending your bank balance covers",
            result.emergency_months,
            source=CALCULATION,
            source_ref=f"{engine.ENGINE}:compute_insights (bank balances / average monthly spending)",
            observed_at=observed,
        ),
        fact(
            "due_before_salary",
            "Bills and EMIs due before your next salary",
            result.due_before_salary,
            source=CALCULATION,
            source_ref=f"{engine.ENGINE}:due_before {result.before_salary_window[0]}..{result.before_salary_window[1]}",
            observed_at=observed,
        ),
    ]
    salary_view = None
    if result.salary is not None:
        stream, when = result.salary
        salary_view = {"amount": str(stream.amount), "expected_date": when.isoformat(), "usual_day": stream.day}
        facts += [
            fact("salary", "Salary", stream.amount, **stream.evidence.as_dict()),
            fact(
                "next_salary_date",
                "Next salary expected",
                when.isoformat(),
                source=CALCULATION,
                source_ref=f"recurring stream {stream.group_id}: usually day {stream.day} of the month",
                observed_at=observed,
            ),
        ]
    goal_view = None
    if goal is not None:
        goal_view = {"goal_id": goal.goal_id, "name": goal.name, "target": str(goal.target), "saved": str(goal.saved)}
        facts += [
            fact(
                "goal_target",
                f"{goal.name}: target",
                goal.target,
                source=USER_INPUT,
                source_ref=f"goals/{goal.goal_id}#target_amount",
                observed_at=now,
            ),
            fact(
                "goal_saved",
                f"{goal.name}: saved so far",
                goal.saved,
                source=USER_INPUT,
                source_ref=f"goals/{goal.goal_id}#current_savings",
                observed_at=now,
            ),
        ]
    if result.risks:
        risk = result.risks[0]
        facts += [{**f, "key": f"shortfall_{f['key']}"} if f["key"] != "shortfall" else f for f in risk.facts]
    for policy in policies:
        if policy.renewal_date is not None:
            facts.append(
                fact(
                    f"policy_{policy.id}_renewal",
                    f"{policy.possessive} {policy.insurer} policy renews on",
                    policy.renewal_date.isoformat(),
                    **policy.evidence.as_dict(),
                )
            )
    health = result.health
    facts.append(
        fact(
            "health_score",
            "Financial health score (out of 100)",
            health.score,
            source=CALCULATION,
            source_ref=f"{health_engine.ENGINE}:compute_health ({health_engine.RULES_SOURCE})",
            observed_at=observed,
        )
    )
    facts += [
        fact(
            f"health_{part.key}",
            f"Health score: {part.label.lower()} points of {part.max_points}",
            part.points,
            source=CALCULATION,
            source_ref=f"{health_engine.ENGINE}:compute_health#{part.key}",
            observed_at=observed,
        )
        for part in health.parts
    ]
    facts += _config_facts()
    earliest = min(t.txn_date for t in finance.transactions)
    latest = max(t.txn_date for t in finance.transactions)
    return {
        "month": m.start.strftime(MONTH_FORMAT),
        "month_label": month_label(m.start),
        "period": {"from": m.start.isoformat(), "to": m.end.isoformat()},
        "complete": result.complete_month,
        "as_of": result.today.isoformat(),
        "data_window": {"from": earliest.isoformat(), "to": latest.isoformat()},
        "income": str(m.income),
        "spending": str(m.spending),
        "invested": str(m.invested),
        "savings": str(m.savings),
        "savings_rate": _ratio(m.savings_rate),
        "categories": [
            {"category": name, "amount": str(now_amount), "previous": str(then), "change": str(delta)}
            for name, now_amount, then, delta in sorted(result.category_changes, key=lambda c: (-c[1], c[0]))
        ],
        "month_over_month": mom,
        "upcoming": {
            "days": engine.insights_rules().upcoming_days,
            "total": str(upcoming_total),
            "count": len(upcoming_items),
            "items": upcoming_items,
        },
        "debt": {
            "monthly_emis": str(monthly_emis),
            "emis_paid_this_month": str(m.emis),
            "emi_to_income": _ratio(m.emis / m.income) if m.income > 0 else None,
            "loans": loans,
        },
        "emergency_fund": {
            "liquid": str(result.liquid),
            "average_spending": str(result.average_spending),
            "months": None if result.emergency_months is None else str(result.emergency_months),
            "window": {"from": result.average_window[0].isoformat(), "to": result.average_window[1].isoformat()},
            "goal": goal_view,
        },
        "salary": salary_view,
        "health": {
            "score": health.score,
            "max": 100,
            "band": health.band,
            "label": health.label,
            "parts": [
                {"key": p.key, "label": p.label, "points": p.points, "max_points": p.max_points, "measure": p.measure}
                for p in health.parts
            ],
            "rules_source": health_engine.RULES_SOURCE,
            "about": (
                "How healthy your everyday money is: saving, EMIs, a cushion and cash before salary. Not the crisis "
                "readiness score, which measures how ready your family is for an emergency."
            ),
        },
        "tips": [_tip_view(tip) for tip in result.tips],
        "rules_source": engine.RULES_SOURCE,
        "facts": facts,
    }


def build_insights(
    session: Session, subject: User, purposes: Collection[str], month: str | None, now: datetime
) -> dict[str, Any]:
    finance = load_finance(session, subject.id, purposes)
    if not finance.accounts or not finance.transactions:
        raise NoAccountData("No account data under your insights consent yet.")
    today = now.astimezone(IST).date()
    earliest = min(t.txn_date for t in finance.transactions)
    start = parse_month(month, today, earliest)
    goal = emergency_goal(session, subject.id)
    policies = uploaded_policies(session, subject, now)
    result = engine.compute_insights(finance, start, today, emergency_goal=goal, policies=policies)
    return insights_view(result, finance, goal, policies, now)


# --- what-ifs -------------------------------------------------------------------------------------------------


def bridge_quote(amount: Decimal) -> tuple[Any, str | None]:
    rules = forecast.forecast_rules()
    category: Category = rules.bridge_category  # type: ignore[assignment]
    quotes = compare(category, amount, rules.bridge_tenure_months)
    best = best_eligible(quotes)
    if best is not None:
        return best, None
    example = next((q for q in quotes if q.ineligible_reason), None)
    reason = (
        f"No {category} loan in the lender catalogue fits {format_inr(amount)} over "
        f"{rules.bridge_tenure_months} months"
        + (f" (for example {example.lender_name}: {example.ineligible_reason})" if example else "")
        + "."
    )
    return None, reason


def _shortfall_view(s: forecast.Shortfall) -> dict[str, Any]:
    return {
        "amount": str(s.amount),
        "first_date": s.first_day.isoformat() if s.first_day else None,
        "first_amount": str(s.first_amount),
        "lowest_date": s.lowest_day.isoformat(),
        "lowest_balance": str(s.lowest_balance),
    }


def _plan_view(plan: Plan | None, result: WhatIfResult) -> dict[str, Any] | None:
    if plan is None:
        return None
    titles = " + ".join(f.title for f in plan.fixes)
    cost = format_inr(plan.cost) + ("" if plan.cost_known else " plus any lender fee")
    return {
        "fix_ids": list(plan.fix_ids),
        "cost": str(plan.cost),
        "cost_known": plan.cost_known,
        "uses_loan": plan.uses_loan,
        "lowest_balance": str(plan.lowest_balance),
        "summary": f"{titles}: covers the {format_inr(result.shortfall.amount)} shortfall for {cost}.",
    }


def _fix_view(fix: forecast.Fix) -> dict[str, Any]:
    quote = fix.quote
    return {
        "id": fix.id,
        "kind": fix.kind,
        "title": fix.title,
        "detail": fix.detail,
        "cost": None if fix.cost is None else str(fix.cost),
        "cost_known": fix.cost is not None,
        "relief": str(fix.relief),
        "data": fix.data,
        "lender": None
        if quote is None
        else {
            "lender_id": quote.lender_id,
            "lender_name": quote.lender_name,
            "product": quote.product,
            "principal": str(quote.principal),
            "tenure_months": quote.tenure_months,
            "rate_max": None if quote.rate_max is None else str(quote.rate_max),
            "emi_max": None if quote.emi_max is None else str(quote.emi_max),
            "total_cost_max": None if quote.total_cost_max is None else str(quote.total_cost_max),
            "url": quote.url,
            "last_verified": quote.last_verified.isoformat(),
        },
    }


def _fix_facts(fix: forecast.Fix, now: datetime) -> list[dict[str, Any]]:
    rules = forecast.forecast_rules()
    src = forecast.RULES_SOURCE
    facts = []
    if fix.cost is not None:
        ref = {
            "card_minimum": f"{forecast.ENGINE}:card_minimum (carried x {src}:card.monthly_interest)",
            "bridge_loan": f"{LOANS_ENGINE}:total_cost at the highest published rate and fee",
            "shift_emi": f"{src}:due_date_change_fees",
        }.get(fix.kind, f"{forecast.ENGINE}:{fix.kind} (no charge)")
        facts.append(
            fact(
                f"fix_{fix.id}_cost",
                f"{fix.title}: cost",
                fix.cost,
                source=CALCULATION,
                source_ref=ref,
                observed_at=now,
            )
        )
    facts.append(
        fact(
            f"fix_{fix.id}_relief",
            f"{fix.title}: money freed before payday",
            fix.relief,
            source=CALCULATION,
            source_ref=f"{forecast.ENGINE}:candidate_fixes#{fix.kind}",
            observed_at=now,
        )
    )
    if fix.stream is not None:
        facts.append(
            fact(f"fix_{fix.id}_bill", f"{fix.title}: the payment", fix.stream.amount, **fix.stream.evidence.as_dict())
        )
    if fix.kind == "card_minimum":
        facts += [
            fact(
                "card_minimum_due_share",
                "Card minimum due (share of the bill)",
                rules.card_minimum_share,
                source=CONFIG,
                source_ref=f"{src}:card.minimum_due_share",
                observed_at=rules.last_verified,
            ),
            fact(
                "card_monthly_interest",
                "Card interest a month (share)",
                rules.card_monthly_interest,
                source=CONFIG,
                source_ref=f"{src}:card.monthly_interest",
                observed_at=rules.last_verified,
            ),
        ]
    if fix.kind == "use_savings":
        facts.append(
            fact(
                "savings_buffer",
                "Kept in your other accounts",
                rules.savings_buffer,
                source=CONFIG,
                source_ref=f"{src}:savings_buffer",
                observed_at=rules.last_verified,
            )
        )
    if fix.quote is not None:
        q = fix.quote
        facts.append(
            fact(
                f"fix_{fix.id}_rate_max",
                f"{q.lender_name}: highest published rate (% a year)",
                q.rate_max,
                source=q.url,
                source_ref=q.source_ref,
                observed_at=q.last_verified,
            )
        )
    return facts


def what_if_view(result: WhatIfResult, finance: UserFinance, now: datetime) -> dict[str, Any]:
    rules = forecast.forecast_rules()
    account = result.account
    observed = account.evidence.observed_at
    window_start = account.as_of.toordinal() - rules.discretionary_window_days + 1
    facts = [
        fact("starting_balance", "Balance", account.balance, **account.evidence.as_dict()),
        fact(
            "daily_spend",
            "Usual daily spend",
            result.daily_spend,
            source=CALCULATION,
            source_ref=(
                "core.signals.cashflow_forecast:median_daily_spend "
                f"{date.fromordinal(window_start).isoformat()}..{account.as_of.isoformat()}"
            ),
            observed_at=observed,
        ),
        fact(
            "projected_balance",
            "Expected balance each day",
            None,
            source=CALCULATION,
            source_ref=f"{forecast.ENGINE}:simulate (balance - daily spend x days + expected credits - debits)",
            observed_at=observed,
        ),
        fact(
            "salary_delay_days",
            "Salary late by (days)",
            result.salary_delay_days,
            source=USER_INPUT,
            source_ref="request#salary_delay_days",
            observed_at=now,
        ),
        fact(
            "horizon_days",
            "Days looked ahead",
            rules.horizon_days,
            source=CONFIG,
            source_ref=f"{forecast.RULES_SOURCE}:horizon_days",
            observed_at=rules.last_verified,
        ),
        fact(
            "min_balance",
            "Lowest balance allowed",
            rules.min_balance,
            source=CONFIG,
            source_ref=f"{forecast.RULES_SOURCE}:min_balance",
            observed_at=rules.last_verified,
        ),
        fact(
            "shortfall",
            "Shortfall (deepest point below the lowest balance allowed)",
            result.shortfall.amount,
            source=CALCULATION,
            source_ref=f"{forecast.ENGINE}:shortfall_of",
            observed_at=observed,
        ),
        fact(
            "lowest_balance",
            f"Lowest expected balance, {result.shortfall.lowest_day.isoformat()}",
            result.shortfall.lowest_balance,
            source=CALCULATION,
            source_ref=f"{forecast.ENGINE}:shortfall_of",
            observed_at=observed,
        ),
        fact(
            "baseline_shortfall",
            "Shortfall without the what-if",
            result.baseline.amount,
            source=CALCULATION,
            source_ref=f"{forecast.ENGINE}:shortfall_of (salary on time, nothing skipped)",
            observed_at=observed,
        ),
    ]
    if result.shortfall.first_day is not None:
        facts.append(
            fact(
                "first_shortfall",
                f"First short on {result.shortfall.first_day.isoformat()}",
                result.shortfall.first_amount,
                source=CALCULATION,
                source_ref=f"{forecast.ENGINE}:shortfall_of",
                observed_at=observed,
            )
        )
    salary_view = None
    if result.salary is not None:
        salary_view = {
            "id": forecast.stream_id(result.salary),
            "label": forecast.stream_label(result.salary),
            "amount": str(result.salary.amount),
            "usual_date": result.usual_payday.isoformat() if result.usual_payday else None,
            "expected_date": result.payday.isoformat() if result.payday else None,
        }
        facts.append(fact("salary", "Salary", result.salary.amount, **result.salary.evidence.as_dict()))
        if result.payday is not None:
            facts.append(
                fact(
                    "payday",
                    "Salary expected (with the delay)",
                    result.payday.isoformat(),
                    source=CALCULATION,
                    source_ref=(
                        f"recurring stream {result.salary.group_id}: usually day {result.salary.day}, "
                        f"{result.salary_delay_days} days late"
                    ),
                    observed_at=observed,
                )
            )
    for fix in result.fixes:
        facts += _fix_facts(fix, now)
    for key, plan in (("cheapest_plan", result.cheapest), ("cheapest_plan_without_loan", result.cheapest_without_loan)):
        if plan is not None:
            facts.append(
                fact(
                    f"{key}_cost",
                    "Cost of the cheapest plan"
                    if key == "cheapest_plan"
                    else "Cost of the cheapest plan without a new loan",
                    plan.cost,
                    source=CALCULATION,
                    source_ref=f"{forecast.ENGINE}:cheapest_plan (every subset re-projected)",
                    observed_at=now,
                )
            )
    for other in result.other_accounts:
        facts.append(
            fact(
                f"other_{other.masked_number}",
                f"{finance.account_label(other.id).capitalize()} balance",
                other.balance,
                **other.evidence.as_dict(),
            )
        )
    skipped = {forecast.stream_id(s) for s in result.skipped}
    return {
        "as_of": account.as_of.isoformat(),
        "horizon_days": rules.horizon_days,
        "from": result.start.isoformat(),
        "to": result.end.isoformat(),
        "scenario": {"salary_delay_days": result.salary_delay_days, "skip": sorted(skipped)},
        "account": {
            "account_id": str(account.id),
            "label": result.account_label,
            "masked_number": account.masked_number,
            "balance": str(account.balance),
            "as_of": account.as_of.isoformat(),
        },
        "salary": salary_view,
        "daily_spend": str(result.daily_spend),
        "recurring": [
            {
                "id": forecast.stream_id(s),
                "label": forecast.stream_label(s),
                "category": s.category,
                "kind": forecast.stream_kind(s),
                "amount": str(s.amount),
                "usual_day": s.day,
                "flexible": s.type == "DEBIT" and (s.category or "") in rules.flexible_categories,
                "skipped": forecast.stream_id(s) in skipped,
            }
            for s in result.recurring
        ],
        "days": [
            {
                "date": d.day.isoformat(),
                "balance": str(d.balance),
                "events": [{"id": i.id, "label": i.label, "kind": i.kind, "amount": str(i.amount)} for i in d.items],
            }
            for d in result.days
        ],
        "shortfall": _shortfall_view(result.shortfall),
        "without_what_if": _shortfall_view(result.baseline),
        "fixes": [_fix_view(f) for f in result.fixes],
        "unavailable": [{"kind": u.kind, "reason": u.reason} for u in result.unavailable],
        "cheapest_plan": _plan_view(result.cheapest, result),
        "cheapest_plan_without_loan": _plan_view(result.cheapest_without_loan, result),
        "other_accounts": [
            {"label": finance.account_label(o.id), "masked_number": o.masked_number, "balance": str(o.balance)}
            for o in result.other_accounts
        ],
        "spare_savings": str(result.spare_savings),
        "rules_source": forecast.RULES_SOURCE,
        "method": (
            "Latest balance, minus the usual daily spend, plus expected credits and minus expected bills and EMIs, "
            "with the salary moved by the delay and skipped bills left out. No model output."
        ),
        "facts": facts,
    }


def build_what_if(
    session: Session,
    subject: User,
    purposes: Collection[str],
    salary_delay_days: int,
    skip: Sequence[str],
    now: datetime,
) -> dict[str, Any]:
    finance = load_finance(session, subject.id, purposes)
    if not finance.accounts:
        raise NoAccountData("No account data under your what-if consent yet.")
    today = now.astimezone(IST).date()
    try:
        result = forecast.what_if(finance, today, salary_delay_days=salary_delay_days, skip=skip, bridge=bridge_quote)
    except forecast.WhatIfError as error:
        raise InsightsInputError(str(error)) from None
    if result is None:
        raise NoAccountData("Your account data is too old or has no regular payments to look ahead from.")
    return what_if_view(result, finance, now)
