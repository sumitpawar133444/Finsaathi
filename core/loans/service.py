"""Loans and affordability for the API and the assistant (M11): the catalogue, the comparison and "Can I afford it?".

The maths is core/decision/loans.py and core/decision/afford.py; this module picks the inputs and attaches a fact with
its source to every number (AGENTS rule 2):
- what the user typed: `user_input` (or the chat message it came from);
- account data: only under an active consent whose template lists `affordability_check` (the `affordability`
  template; AGENTS rule 4), read through the gateway tool aa.fetch_afford_data, which re-checks the consent, reads
  only data fetched for that purpose and audits the read; facts carry the AA source of the rows;
- lender rates and fees: the lender's page (`url`) and the day it was read (`last_verified`);
- thresholds shown to the user (the longest wait planned for): `saathi_config`, with the rule file and key;
- everything computed: `saathi_calculation`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.decision import afford as engine
from core.decision.afford import AccountFigures, AffordResult, GoalImpact, GoalInput, Money, Scenario
from core.decision.loans import ENGINE as LOANS_ENGINE
from core.decision.loans import LenderQuote, compare
from core.gateway.gateway import CallContext, GatewayDenied, ToolGateway
from core.gateway.internal_tools import AFFORD_PURPOSE, AFFORD_TOOL
from core.gateway.registry import default_gateway
from core.loans.catalogue import RULES_SOURCE as LENDERS_SOURCE
from core.loans.catalogue import Category, load_catalogue
from core.signals.context import consents_for
from db.models import Goal, User

# The consent template for that purpose (config/rules/aa_consents.yaml); the app offers it when it is missing.
AFFORD_TEMPLATE: Final = "affordability"
USER_INPUT: Final = "user_input"
CALCULATION: Final = "saathi_calculation"
DEFAULT: Final = "saathi_default"
CONFIG: Final = "saathi_config"
MONEY_KEYS: Final = ("monthly_income", "monthly_expenses", "existing_emis", "savings")
REQUIRED_KEYS: Final = ("monthly_income", "monthly_expenses")
LABELS: Final = {
    "monthly_income": "Monthly income",
    "monthly_expenses": "Monthly spending (EMIs, investments and transfers to yourself left out)",
    "existing_emis": "EMIs you already pay each month",
    "savings": "Savings you can use (bank balances)",
}
_PRIORITY: Final = {"high": 0, "medium": 1, "low": 2}

DataSource = Literal["accounts", "you_entered", "mixed"]


class AffordInputError(ValueError):
    pass


@dataclass(frozen=True)
class Given:
    """A number the user gave, with where it came from (the request body, or a chat message)."""

    value: Decimal
    source: str = USER_INPUT
    source_ref: str = ""
    observed_at: datetime | None = None


@dataclass(frozen=True)
class AffordRequest:
    item: str
    price: Given
    category: Category | None = None
    down_payment: Given | None = None
    monthly_income: Given | None = None
    monthly_expenses: Given | None = None
    existing_emis: Given | None = None
    savings: Given | None = None


def fact(
    key: str, label: str, value: Any, *, source: str, source_ref: str, observed_at: datetime | date
) -> dict[str, Any]:
    rendered = value.isoformat() if isinstance(value, date) else str(value) if isinstance(value, Decimal) else value
    return {
        "key": key,
        "label": label,
        "value": rendered,
        "source": source,
        "source_ref": source_ref,
        "observed_at": observed_at.isoformat(),
    }


def _given_fact(key: str, label: str, given: Given, now: datetime) -> dict[str, Any]:
    return fact(
        key,
        label,
        given.value,
        source=given.source,
        source_ref=given.source_ref or f"request#{key}",
        observed_at=given.observed_at or now,
    )


def _calc(key: str, label: str, value: Any, ref: str, now: datetime) -> dict[str, Any]:
    return fact(key, label, value, source=CALCULATION, source_ref=ref, observed_at=now)


# --- catalogue and comparison ---------------------------------------------------------------------------------


def lenders_view() -> dict[str, Any]:
    return load_catalogue().model_dump(mode="json")


def quote_view(quote: LenderQuote) -> dict[str, Any]:
    return {
        "rank": quote.rank,
        "lender_id": quote.lender_id,
        "lender_name": quote.lender_name,
        "lender_kind": quote.lender_kind,
        "product": quote.product,
        "category": quote.category,
        "principal": quote.principal,
        "tenure_months": quote.tenure_months,
        "rate_min": quote.rate_min,
        "rate_max": quote.rate_max,
        "rate_basis": quote.rate_basis,
        "rate_note": quote.rate_note,
        "emi_min": quote.emi_min,
        "emi_max": quote.emi_max,
        "interest_min": quote.interest_min,
        "interest_max": quote.interest_max,
        "fee_min": quote.fee_min,
        "fee_max": quote.fee_max,
        "fee_plus_gst": quote.fee_plus_gst,
        "total_cost_min": quote.total_cost_min,
        "total_cost_max": quote.total_cost_max,
        "apr_min": quote.apr_min,
        "apr_max": quote.apr_max,
        "eligible": quote.eligible,
        "ineligible_reason": quote.ineligible_reason,
        "url": quote.url,
        "also_from": list(quote.also_from),
        "last_verified": quote.last_verified,
        "source_ref": quote.source_ref,
    }


def _header() -> dict[str, Any]:
    book = load_catalogue()
    return {
        "disclaimer": book.disclaimer,
        "ranking": book.ranking,
        "ranking_rationale": book.ranking_rationale,
        "gst_pct": book.gst_pct,
        "catalogue_last_verified": book.last_verified,
    }


def default_tenure(category: Category) -> int:
    return load_catalogue().default_tenure_months[category]


def tenure_limits() -> tuple[int, int]:
    limits = load_catalogue().tenure_months_limits
    return limits.min, limits.max


def compare_view(category: Category, amount: Decimal, tenure_months: int | None = None) -> dict[str, Any]:
    tenure = tenure_months or default_tenure(category)
    return {
        "category": category,
        "amount": amount,
        "tenure_months": tenure,
        **_header(),
        "quotes": [quote_view(q) for q in compare(category, amount, tenure)],
    }


def top_quotes(quotes: Sequence[LenderQuote], count: int = engine.TOP_QUOTES) -> list[LenderQuote]:
    return [q for q in quotes if q.eligible][:count]


# --- inputs ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Inputs:
    money: Money | None
    facts: list[dict[str, Any]]
    data_source: DataSource | None
    needs: list[str]


def account_figures(session: Session, user: User, gateway: ToolGateway | None = None) -> AccountFigures | None:
    """Income, spending, EMIs and savings from account data, only under an active consent whose purpose is
    `affordability_check` (the `affordability` template). Read through the gateway, which checks that consent again
    and audits the read; without such a consent nothing is called and nothing is read."""
    if not consents_for(session, user.id, AFFORD_PURPOSE):
        return None
    ctx = CallContext(session, user, None, frozenset({AFFORD_TOOL}), purposes=frozenset({AFFORD_PURPOSE}))
    try:
        result = (gateway or default_gateway()).invoke(AFFORD_TOOL, {}, ctx)
    except GatewayDenied:
        return None
    raw = result.data["figures"]
    if raw is None:
        return None

    def figure(key: str) -> engine.Figure:
        item = raw[key]
        return engine.Figure(
            Decimal(item["value"]), item["source"], item["source_ref"], datetime.fromisoformat(item["observed_at"])
        )

    start, end = (date.fromisoformat(day) for day in result.data["window"])
    return AccountFigures(
        monthly_income=figure("monthly_income"),
        monthly_expenses=figure("monthly_expenses"),
        existing_emis=figure("existing_emis"),
        savings=figure("savings"),
        window=(start, end),
    )


def resolve_inputs(session: Session, user: User, request: AffordRequest, today: date, now: datetime) -> Inputs:
    typed = {key: getattr(request, key) for key in MONEY_KEYS if getattr(request, key) is not None}
    figures = account_figures(session, user) if len(typed) < len(MONEY_KEYS) else None
    values: dict[str, Decimal] = {}
    facts: list[dict[str, Any]] = []
    used_typed = used_accounts = False
    for key in MONEY_KEYS:
        if (given := typed.get(key)) is not None:
            values[key] = given.value
            facts.append(_given_fact(key, LABELS[key], given, now))
            used_typed = True
        elif figures is not None:
            figure = getattr(figures, key)
            values[key] = figure.value
            facts.append(
                fact(
                    key,
                    LABELS[key],
                    figure.value,
                    source=figure.source,
                    source_ref=figure.source_ref,
                    observed_at=figure.observed_at,
                )
            )
            used_accounts = True
    needs = [key for key in REQUIRED_KEYS if key not in values]
    source: DataSource | None = None
    if used_typed or used_accounts:
        source = "mixed" if used_typed and used_accounts else "accounts" if used_accounts else "you_entered"
    if needs:
        return Inputs(None, facts, source, needs)
    for key in MONEY_KEYS:
        if key not in values:
            values[key] = Decimal(0)
            facts.append(
                fact(
                    key,
                    f"{LABELS[key]} (not given, taken as 0)",
                    Decimal(0),
                    source=DEFAULT,
                    source_ref=f"{key} not given and no account data",
                    observed_at=now,
                )
            )
    return Inputs(Money(**values), facts, source, [])


def goal_for_impact(session: Session, user: User) -> GoalInput | None:
    """The user's highest-priority active goal (not the emergency fund) that has a monthly contribution."""
    rows = session.execute(
        select(Goal).where(Goal.user_id == user.id, Goal.status == "active", Goal.type != "emergency_fund")
    ).scalars()
    ordered = sorted(rows, key=lambda goal: (_PRIORITY.get(goal.priority, 9), goal.created_at))
    return engine.first_goal(
        GoalInput(str(g.id), g.name, g.target_amount, g.current_savings, g.monthly_contribution or Decimal(0))
        for g in ordered
    )


# --- views ----------------------------------------------------------------------------------------------------


def scenario_view(scenario: Scenario) -> dict[str, Any]:
    quote = scenario.quote
    return {
        "id": scenario.id,
        "kind": scenario.kind,
        "status": scenario.status,
        "reason": scenario.reason,
        "upfront": scenario.upfront,
        "savings_after": scenario.savings_after,
        "down_payment": scenario.down_payment,
        "principal": scenario.principal,
        "tenure_months": scenario.tenure_months,
        "emi_min": scenario.emi_min,
        "emi_max": scenario.emi_max,
        "total_cost_min": scenario.total_cost_min,
        "total_cost_max": scenario.total_cost_max,
        "emi_to_income": scenario.emi_to_income,
        "wait_months": scenario.wait_months,
        "monthly_saving": scenario.monthly_saving,
        "lender": None
        if quote is None
        else {
            "lender_id": quote.lender_id,
            "lender_name": quote.lender_name,
            "product": quote.product,
            "rate_min": quote.rate_min,
            "rate_max": quote.rate_max,
            "url": quote.url,
            "last_verified": quote.last_verified,
        },
    }


def impact_view(impact: GoalImpact | None) -> dict[str, Any] | None:
    if impact is None:
        return None
    return {
        "goal_id": impact.goal_id,
        "goal_name": impact.goal_name,
        "contribution": impact.contribution,
        "monthly_room": impact.monthly_room,
        "reduced_contribution": impact.reduced_contribution,
        "affected": impact.affected,
        "commitment_months": impact.commitment_months,
        "months_before": impact.months_before,
        "months_after": impact.months_after,
        "delay_months": impact.delay_months,
        "finish_before": impact.finish_before,
        "finish_after": impact.finish_after,
    }


def rate_fact(key: str, label: str, value: Decimal, quote: LenderQuote) -> dict[str, Any]:
    """A published rate: its source is the lender's page, observed on the day it was read."""
    return fact(key, label, value, source=quote.url, source_ref=quote.source_ref, observed_at=quote.last_verified)


def _quote_facts(prefix: str, quote: LenderQuote) -> list[dict[str, Any]]:
    name = quote.lender_name
    facts = [rate_fact(f"{prefix}_rate_min", f"{name}: lowest published rate (% a year)", quote.rate_min, quote)]
    if quote.rate_max is not None:
        facts.append(
            rate_fact(f"{prefix}_rate_max", f"{name}: highest published rate (% a year)", quote.rate_max, quote)
        )
    return facts


def _scenario_facts(s: Scenario, now: datetime) -> list[dict[str, Any]]:
    ref = f"{engine.ENGINE}:{s.kind}_scenario"
    facts = [
        _calc(f"{s.id}_upfront", f"{s.id}: paid from savings", s.upfront, ref, now),
        _calc(f"{s.id}_savings_after", f"{s.id}: savings left afterwards", s.savings_after, ref, now),
    ]
    numbers: list[tuple[str, str, Any, str]] = [
        ("down_payment", "down payment", s.down_payment, ref),
        ("principal", "loan amount", s.principal, ref),
        ("tenure_months", "loan length in months", s.tenure_months, f"{LENDERS_SOURCE}#default_tenure_months"),
        ("emi_min", "EMI at the lowest published rate", s.emi_min, f"{LOANS_ENGINE}:emi"),
        ("emi_max", "EMI at the highest published rate", s.emi_max, f"{LOANS_ENGINE}:emi"),
        ("total_cost_min", "interest and fees at best", s.total_cost_min, f"{LOANS_ENGINE}:total_cost"),
        ("total_cost_max", "interest and fees at worst", s.total_cost_max, f"{LOANS_ENGINE}:total_cost"),
        (
            "emi_to_income",
            "all EMIs as a share of income (worst case)",
            s.emi_to_income,
            f"{engine.ENGINE}:emi_to_income",
        ),
        ("wait_months", "months to save", s.wait_months, f"{engine.ENGINE}:wait_scenario"),
        ("monthly_saving", "saved each month", s.monthly_saving, f"{engine.ENGINE}:context_of"),
    ]
    facts += [
        _calc(f"{s.id}_{key}", f"{s.id}: {label}", value, r, now)
        for key, label, value, r in numbers
        if value is not None
    ]
    if s.wait_limit_months is not None:
        facts.append(
            fact(
                "wait_long_months",
                "Longest wait Saathi plans for (months)",
                s.wait_limit_months,
                source=CONFIG,
                source_ref=f"{engine.RULES_SOURCE}:wait_long_months",
                observed_at=engine.afford_rules().last_verified,
            )
        )
    if s.quote is not None:
        facts += _quote_facts(s.id, s.quote)
    return facts


def _context_facts(result: AffordResult, now: datetime) -> list[dict[str, Any]]:
    c = result.context
    ref = f"{engine.ENGINE}:context_of ({engine.RULES_SOURCE})"
    return [
        _calc("free_cash", "Free cash each month (income - spending - EMIs)", c.free_cash, ref, now),
        _calc("safety_buffer", "Savings kept for emergencies (months of spending)", c.buffer, ref, now),
        _calc("spare_savings", "Savings above the safety buffer", c.spare, ref, now),
        _calc("max_new_emi", "Largest new EMI that passes the check", c.max_new_emi, ref, now),
    ]


def _impact_facts(impact: GoalImpact, goal_ref: str, now: datetime) -> list[dict[str, Any]]:
    ref = f"{engine.ENGINE}:goal_impact"
    facts = [
        fact(
            "goal_contribution",
            f"You put aside for {impact.goal_name} each month",
            impact.contribution,
            source=USER_INPUT,
            source_ref=f"{goal_ref}#monthly_contribution",
            observed_at=now,
        ),
        _calc("goal_monthly_room", "Free cash left for goals during the plan", impact.monthly_room, ref, now),
        _calc("goal_months_before", f"Months to finish {impact.goal_name} today", impact.months_before, ref, now),
        _calc(
            "goal_months_after", f"Months to finish {impact.goal_name} with this plan", impact.months_after, ref, now
        ),
        _calc("goal_delay_months", f"Delay to {impact.goal_name} (months)", impact.delay_months, ref, now),
    ]
    if impact.finish_after is not None:
        facts.append(_calc("goal_finish_after", f"{impact.goal_name} finishes", impact.finish_after, ref, now))
    return facts


def assess_for_user(
    session: Session, user: User, request: AffordRequest, today: date, now: datetime
) -> tuple[AffordResult | None, dict[str, Any]]:
    """The assessment and its API view. Without income and spending (typed or from consented accounts), the verdict
    is null and `needs` lists what to ask for; the lender list for the purchase is still there."""
    price = request.price.value
    down = request.down_payment.value if request.down_payment else None
    if price <= 0:
        raise AffordInputError("The price must be above 0.")
    if down is not None and not 0 <= down <= price:
        raise AffordInputError("The down payment must be between 0 and the price.")
    category: Category = request.category or engine.category_of(request.item)
    inputs = resolve_inputs(session, user, request, today, now)
    facts = [_given_fact("price", "Price", request.price, now), *inputs.facts]
    if request.down_payment is not None:
        facts.append(_given_fact("down_payment", "Down payment you have in mind", request.down_payment, now))
    view: dict[str, Any] = {
        "item": request.item,
        "category": category,
        "price": price,
        "down_payment": down,
        "tenure_months": default_tenure(category),
        "data_source": inputs.data_source,
        "needs": inputs.needs,
        **_header(),
        "rules_source": engine.RULES_SOURCE,
    }
    if inputs.money is None:
        quotes = top_quotes(compare(category, price - (down or Decimal(0)), default_tenure(category)))
        view.update(verdict=None, recommended=None, scenarios=[], context=None, goal_impact=None)
        view["quotes"] = [quote_view(q) for q in quotes]
        view["facts"] = facts
        return None, view

    goal = goal_for_impact(session, user)
    result = engine.assess(request.item, category, price, inputs.money, today=today, down_payment=down, goal=goal)
    loans = [s for s in result.scenarios if s.kind == "loan"]
    shown = result.recommended if result.recommended and result.recommended.kind == "loan" else None
    shown = shown or next((s for s in loans if s.quotes), None)
    facts += _context_facts(result, now)
    for scenario in result.scenarios:
        facts += _scenario_facts(scenario, now)
    if result.goal_impact is not None:
        facts += _impact_facts(result.goal_impact, f"goals/{result.goal_impact.goal_id}", now)
    c = result.context
    view.update(
        verdict=result.verdict,
        recommended=result.recommended.id if result.recommended else None,
        scenarios=[scenario_view(s) for s in result.scenarios],
        context={
            "free_cash": c.free_cash,
            "safety_buffer": c.buffer,
            "spare_savings": c.spare,
            "max_new_emi": c.max_new_emi,
            "monthly_saving": c.monthly_saving,
        },
        goal_impact=impact_view(result.goal_impact),
        quotes=[quote_view(q) for q in (shown.quotes if shown else ())],
        facts=facts,
    )
    return result, view
