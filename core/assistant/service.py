"""Saathi chat (M9, docs/V1_TO_V2_PARITY.md §7): any money worry in, one reply out.

Each message is routed to an intent (core/assistant/intents.py) and answered from deterministic code:
- hospital, scam, appeal, cashless: a short reply and the screen that handles it (Money SOS, Scam SOS, ...);
- refund: the money owed back, with each item's evidence (core/recover/money_owed.py);
- cashflow, emi: the cash-flow projection (core/signals/cashflow_forecast.py), only under an active consent for
  the EMI predictor; without one, Saathi asks for consent and reads nothing (AGENTS rule 4);
- readiness: the readiness score and its top fixes (core/signals/jobs.py);
- afford: collect the item and price across messages (conversation.slots), then the verdict from
  core/decision/afford.py (M11) with an `afford` card: account data only under the `affordability` consent,
  otherwise Saathi asks for income and spending on the afford screen or offers that consent;
- loan: collect the amount, then the lender comparison from core/decision/loans.py with a `loan_compare` card (M11);
- goal: the same slots, then a goal draft card with the monthly amount from core/decision/goals.py and a button to
  create it; "show my goals" gets a summary of the saved goals instead (M10);
- protection, specialist, greeting: fixed replies;
- investment_advice ("which fund should I buy"): how asset classes differ and a what-if, never a product (C0);
- subscriptions ("my subscriptions", "what am I paying for every month"): the subscription register with its monthly
  and yearly totals and a `subscriptions` card (C5);
- scenario ("what if I cut dining out by 30%", "what if my rent goes up by 5000", "what if I get a 10% raise"): the
  change read by core/assistant/scenarios.py, modelled by core/decision/scenarios.py against the profile, budget
  plan and goals, with a `scenario` card and the planner one tap away; modelling, never advice (C7);
- general: a short educational LLM answer, kept only if it passes core/assistant/guard.py; otherwise (and with no
  real LLM configured) a safe template with quick replies. An answer (or question) naming a security gets the
  investment_advice education instead.
Every number in a reply comes with a fact holding its source, source_ref and observed_at (AGENTS rule 2).
"""

from __future__ import annotations

import calendar
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.assistant.amounts import parse_amounts
from core.assistant.goal_types import FALLBACK as FALLBACK_GOAL_TYPE
from core.assistant.goal_types import asks_about_goals, goal_type_of
from core.assistant.guard import POLICY_SOURCE, check_general_answer, coach_disclosure, find_securities
from core.assistant.intents import SLOT_INTENTS, Intent, IntentMatch, match
from core.assistant.language import LANGUAGE_NAMES, reply_language
from core.assistant.phrases import asks_about_spending
from core.assistant.replies import Replies, load_replies
from core.assistant.scenarios import parse_scenario
from core.assistant.slots import parse_delay_days, parse_target_month, purchase_item
from core.clock import IST, utcnow
from core.config import get_settings
from core.credit import service as credit
from core.decision.afford import TOP_QUOTES, AffordResult, category_of
from core.decision.credit import RULES_SOURCE as CREDIT_SOURCE
from core.decision.credit import credit_rules
from core.decision.goals import ENGINE as GOALS_ENGINE
from core.decision.goals import PAISE, compute_goal, goal_rules
from core.decision.goals import RULES_SOURCE as GOALS_RULES_SOURCE
from core.decision.loans import ENGINE as LOANS_ENGINE
from core.decision.loans import LenderQuote, best_eligible, compare
from core.decision.scenarios import ScenarioError
from core.goals.service import CALCULATION, goals_totals, required_label
from core.goals.service import list_goals as saved_goals
from core.insights import service as insights
from core.insights.views import NoAccountData
from core.loans import service as loans
from core.loans.catalogue import RULES_SOURCE as LENDERS_SOURCE
from core.loans.catalogue import Category
from core.loans.service import AFFORD_TEMPLATE, AffordRequest, Given
from core.money import format_inr
from core.profile import plan
from core.recover import money_owed
from core.signals import subscriptions
from core.signals.cashflow_forecast import ENGINE, Projection, predict_emi_risks, project_balances
from core.signals.context import consents_for, load_finance
from core.signals.health import RULES_SOURCE as HEALTH_SOURCE
from core.signals.health import health_rules
from core.signals.insights import RULES_SOURCE as INSIGHTS_SOURCE
from core.signals.jobs import latest_readiness, store_readiness
from core.signals.what_if import RULES_SOURCE as FORECAST_SOURCE
from core.signals.what_if import forecast_rules
from core.transactions.service import category_label
from db.models import Conversation, ConversationMessage, MoneyOwed, User
from integrations.bureau.factory import get_bureau_provider
from integrations.bureau.provider import BureauError
from integrations.llm.provider import LLMError, LLMProvider
from integrations.llm.scope import llm_scope

MAX_TEXT: Final = 2000
TITLE_MAX: Final = 60
CASHFLOW_PURPOSE: Final = "emi_bounce_predictor"
GENERAL_TASK: Final = "assistant_general"
USER_SOURCE: Final = "user_message"
SLOTS_SOURCE: Final = "core.assistant.slots"
READINESS_SOURCE: Final = "core.signals.readiness"
SERVICE_REF: Final = "core.assistant.service"
TOP_FIXES: Final = 3
CONFIG: Final = "saathi_config"
INSIGHTS_MONTH_REF: Final = "core.insights.views:parse_month (the last whole month)"
CARD_CATEGORIES: Final = 5
CARD_UPCOMING: Final = 3
CARD_FIXES: Final = 4
CARD_GOALS: Final = 3
# Set in conversation.slots after a goals summary: it asked nothing, so nothing is pending.
SUMMARY_SLOT: Final = "summary"
LOAN_CATEGORY_SLOT: Final = "loan_category"
CARD_QUOTE_KEYS: Final = (
    "rank",
    "lender_id",
    "lender_name",
    "product",
    "rate_min",
    "rate_max",
    "emi_min",
    "emi_max",
    "fee_max",
    "total_cost_min",
    "total_cost_max",
    "url",
    "last_verified",
)


class AssistantError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class Reply:
    text: str
    facts: list[dict[str, Any]] = field(default_factory=list)
    actions: list[dict[str, Any]] = field(default_factory=list)
    card: dict[str, Any] | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    # The coach disclosure (config/coach/policy.yaml), on investment answers and modelled scenarios (C10).
    disclosure: dict[str, str] | None = None

    def payload(self) -> dict[str, Any]:
        body = {"facts": self.facts, "actions": self.actions, "card": self.card, "meta": self.meta}
        if self.disclosure is not None:
            body["disclosure"] = self.disclosure
        return body


@dataclass(frozen=True)
class Turn:
    session: Session
    user: User
    conversation: Conversation
    # The conversation's intent before this message (None for a new conversation).
    previous: Intent | None
    message: ConversationMessage
    text: str
    found: IntentMatch
    language: str
    now: datetime
    replies: Replies
    llm: LLMProvider | None
    helpline: str

    @property
    def today(self) -> date:
        return self.now.astimezone(IST).date()


# --- facts and actions ----------------------------------------------------------------------------------------


def fact(
    key: str, label: str, value: Any, *, source: str, source_ref: str, observed_at: datetime | str
) -> dict[str, Any]:
    when = observed_at.isoformat() if isinstance(observed_at, datetime) else observed_at
    rendered = str(value) if isinstance(value, Decimal) else value
    return {
        "key": key,
        "label": label,
        "value": rendered,
        "source": source,
        "source_ref": source_ref,
        "observed_at": when,
    }


def _open(turn: Turn, route: str, params: dict[str, Any] | None = None, *, label: str | None = None) -> dict[str, Any]:
    label = label or turn.replies.action_label(route, turn.language)
    return {"kind": "open", "label": label, "route": route, "params": params, "reply": None}


def _quick_replies(turn: Turn) -> list[dict[str, Any]]:
    texts = [entry[turn.language] for entry in turn.replies.quick_replies.values()]
    return [{"kind": "reply", "label": text, "route": None, "params": None, "reply": text} for text in texts]


def _say(turn: Turn, key: str, **values: str) -> str:
    return turn.replies.render(key, turn.language, **values)


# --- journeys that hand over to a screen ----------------------------------------------------------------------


def _hospital(turn: Turn) -> Reply:
    return Reply(_say(turn, "hospital"), actions=[_open(turn, "sos", {"text": turn.text})])


def _scam(turn: Turn) -> Reply:
    return Reply(_say(turn, "scam"), actions=[_open(turn, "scam_sos")])


def _appeal(turn: Turn) -> Reply:
    return Reply(_say(turn, "appeal"), actions=[_open(turn, "appeal_new")])


def _cashless(turn: Turn) -> Reply:
    return Reply(_say(turn, "cashless"), actions=[_open(turn, "hospitals")])


def _protection(turn: Turn) -> Reply:
    return Reply(_say(turn, "protection"), actions=[_open(turn, "help")])


def _specialist(turn: Turn) -> Reply:
    if not turn.helpline:
        return Reply(_say(turn, "specialist_none"), actions=[_open(turn, "help")])
    helpline = fact(
        "helpline",
        "Human Saathi helpline",
        turn.helpline,
        source="settings",
        source_ref="SAATHI_HELPLINE",
        observed_at=turn.now,
    )
    return Reply(_say(turn, "specialist_helpline", helpline=turn.helpline), [helpline], [_open(turn, "help")])


def _greeting(turn: Turn) -> Reply:
    return Reply(_say(turn, "greeting"), actions=_quick_replies(turn))


def _refund(turn: Turn) -> Reply:
    rows = (
        turn.session.execute(
            select(MoneyOwed)
            .where(MoneyOwed.user_id == turn.user.id, MoneyOwed.status != "resolved")
            .order_by(MoneyOwed.txn_date.desc())
        )
        .scalars()
        .all()
    )
    facts: list[dict[str, Any]] = []
    for row in rows:
        view = money_owed.owed_view(row, turn.today)
        payee = row.payee or "the payee"
        facts.append(
            fact(
                f"owed_{row.txn_ref}",
                f"Paid to {payee} on {row.txn_date.isoformat()}, not received",
                view["amount"],
                source=row.source,
                source_ref=row.source_ref,
                observed_at=row.observed_at,
            )
        )
        if view["rule"]:
            facts.append(
                fact(
                    f"owed_{row.txn_ref}_deadline",
                    "Bank's deadline to reverse it",
                    row.tat_deadline.isoformat(),
                    source=view["rule"]["source"],
                    source_ref=view["rule"]["key"],
                    observed_at=turn.now,
                )
            )
        if row.compensation_due > 0:
            facts.append(
                fact(
                    f"owed_{row.txn_ref}_compensation",
                    "Compensation due so far",
                    view["compensation_due"],
                    source="core.recover.money_owed",
                    source_ref="per-day compensation x days past the deadline",
                    observed_at=row.updated_at,
                )
            )
    key = "refund_found" if rows else "refund_none"
    return Reply(_say(turn, key), facts, [_open(turn, "money_owed")])


def _readiness(turn: Turn) -> Reply:
    row = latest_readiness(turn.session, turn.user.id) or store_readiness(turn.session, turn.user, turn.now)
    score = fact(
        "readiness_score",
        "Crisis readiness score",
        row.score,
        source=READINESS_SOURCE,
        source_ref=f"readiness_scores/{row.id}",
        observed_at=row.computed_at,
    )
    card = {
        "type": "readiness",
        "data": {"score": row.score, "computed_at": row.computed_at.isoformat(), "fixes": list(row.fixes[:TOP_FIXES])},
    }
    return Reply(_say(turn, "readiness", score=str(row.score)), [score], [_open(turn, "readiness")], card)


# --- cash flow and EMI (consent-gated) ------------------------------------------------------------------------


def _without_consent(turn: Turn) -> Reply:
    return Reply(_say(turn, "consent_needed"), actions=[_open(turn, "consents", {"purpose": CASHFLOW_PURPOSE})])


def _upcoming(projection: Projection, today: date) -> list[Any]:
    return [day for day in projection.days if day.day >= today] or list(projection.days)


def _cashflow_card(projection: Projection, today: date) -> dict[str, Any]:
    upcoming = _upcoming(projection, today)
    lowest = min(upcoming, key=lambda day: (day.balance, day.day))
    emi_day = next((day for day in upcoming if day.emis), None)
    return {
        "type": "cashflow",
        "data": {
            "account_label": projection.account_label,
            "masked_number": projection.account.masked_number,
            "as_of": projection.account.as_of.isoformat(),
            "balance": str(projection.account.balance),
            "daily_spend": str(projection.daily_spend),
            "lowest": {"date": lowest.day.isoformat(), "balance": str(lowest.balance)},
            "next_emi": (
                {
                    "date": emi_day.day.isoformat(),
                    "amount": str(emi_day.emis[0].amount),
                    "lender": emi_day.emis[0].counterparty,
                }
                if emi_day
                else None
            ),
            "days": [
                {
                    "date": day.day.isoformat(),
                    "balance": str(day.balance),
                    "emis": [str(stream.amount) for stream in day.emis],
                    "credits": [str(stream.amount) for stream in day.credits],
                }
                for day in projection.days
            ],
            "source": ENGINE,
        },
    }


def _method_facts(projection: Projection) -> list[dict[str, Any]]:
    return [f for f in projection.facts if f["key"] in ("daily_spend", "projected_balance")]


def _cashflow(turn: Turn) -> Reply:
    if asks_about_spending(turn.text):
        return _insights(turn)
    if not consents_for(turn.session, turn.user.id, CASHFLOW_PURPOSE):
        return _without_consent(turn)
    finance = load_finance(turn.session, turn.user.id, CASHFLOW_PURPOSE)
    projections = project_balances(finance, turn.today)
    if not projections:
        if not finance.accounts:
            return Reply(_say(turn, "cashflow_no_data"))
        account = max(finance.accounts, key=lambda a: (a.as_of, a.balance))
        balance = fact("current_balance", "Balance", account.balance, **account.evidence.as_dict())
        as_of = fact("balance_date", "Balance as of", account.as_of.isoformat(), **account.evidence.as_dict())
        text = _say(
            turn,
            "cashflow_balance",
            balance=format_inr(account.balance),
            as_of=turn.replies.day(account.as_of, turn.language),
        )
        return Reply(text, [balance, as_of])

    projection = projections[0]
    account = projection.account
    evidence = account.evidence.as_dict()
    upcoming = _upcoming(projection, turn.today)
    lowest = min(upcoming, key=lambda day: (day.balance, day.day))
    lowest_ref = f"projected balance on {lowest.day.isoformat()}, before any EMI due that day"
    facts = [
        fact("current_balance", "Balance", account.balance, **evidence),
        fact("balance_date", "Balance as of", account.as_of.isoformat(), **evidence),
        fact(
            "lowest_balance",
            "Lowest expected balance",
            lowest.balance,
            source=ENGINE,
            source_ref=lowest_ref,
            observed_at=evidence["observed_at"],
        ),
        fact(
            "lowest_balance_date",
            "Lowest on",
            lowest.day.isoformat(),
            source=ENGINE,
            source_ref=lowest_ref,
            observed_at=evidence["observed_at"],
        ),
        *_method_facts(projection),
    ]
    parts = [
        _say(
            turn,
            "cashflow_balance",
            balance=format_inr(account.balance),
            as_of=turn.replies.day(account.as_of, turn.language),
        ),
        _say(
            turn,
            "cashflow_lowest",
            lowest=format_inr(lowest.balance),
            lowest_day=turn.replies.day(lowest.day, turn.language),
        ),
    ]
    emi_day = next((day for day in upcoming if day.emis), None)
    if emi_day is not None:
        emi = emi_day.emis[0]
        facts += [
            fact("next_emi_amount", "Next EMI", emi.amount, **emi.evidence.as_dict()),
            fact(
                "next_emi_date",
                "Next EMI due",
                emi_day.day.isoformat(),
                source=ENGINE,
                source_ref=f"recurring stream {emi.group_id}: usually day {emi.day} of the month",
                observed_at=emi.evidence.observed_at.isoformat(),
            ),
        ]
        parts.append(
            _say(
                turn,
                "cashflow_next_emi",
                emi_amount=format_inr(emi.amount),
                emi_day=turn.replies.day(emi_day.day, turn.language),
            )
        )
    return Reply(" ".join(parts), facts, card=_cashflow_card(projection, turn.today))


def _credited_by(projection: Projection | None, group_id: uuid.UUID, due: date) -> bool:
    """Whether the projection expects this recurring credit (the salary) on or before `due`."""
    if projection is None:
        return False
    return any(day.day <= due and any(credit.group_id == group_id for credit in day.credits) for day in projection.days)


def _emi(turn: Turn) -> Reply:
    if not consents_for(turn.session, turn.user.id, CASHFLOW_PURPOSE):
        return _without_consent(turn)
    finance = load_finance(turn.session, turn.user.id, CASHFLOW_PURPOSE)
    projections = project_balances(finance, turn.today)
    risks = sorted(predict_emi_risks(finance, turn.today), key=lambda risk: risk.due_date)
    if risks:
        risk = risks[0]
        projection = next((p for p in projections if p.account.id == risk.account.id), None)
        parts = [
            _say(
                turn,
                "emi_shortfall",
                emi_amount=format_inr(risk.emi.amount),
                due_day=turn.replies.day(risk.due_date, turn.language),
                projected=format_inr(risk.projected_balance),
                shortfall=format_inr(risk.shortfall),
            )
        ]
        if risk.salary is not None and not _credited_by(projection, risk.salary.group_id, risk.due_date):
            parts.append(_say(turn, "emi_before_salary", salary_day=str(risk.salary.day)))
        card = _cashflow_card(projection, turn.today) if projection else None
        if card is not None:
            card["data"]["shortfall"] = {"date": risk.due_date.isoformat(), "amount": str(risk.shortfall)}
        return Reply(" ".join(parts), list(risk.facts), [_open(turn, "alerts")], card, {"shortfall": True})

    for projection in projections:
        emi_day = next((day for day in _upcoming(projection, turn.today) if day.emis), None)
        if emi_day is None:
            continue
        emi = emi_day.emis[0]
        observed = projection.account.evidence.observed_at.isoformat()
        facts = [
            fact("emi_amount", "EMI", emi.amount, **emi.evidence.as_dict()),
            fact(
                "emi_due_date",
                "EMI due",
                emi_day.day.isoformat(),
                source=ENGINE,
                source_ref=f"recurring stream {emi.group_id}: usually day {emi.day} of the month",
                observed_at=emi.evidence.observed_at.isoformat(),
            ),
            fact(
                "projected_balance",
                "Expected balance on the due date",
                emi_day.balance,
                source=ENGINE,
                source_ref="balance - daily spend x days + expected credits - expected debits",
                observed_at=observed,
            ),
            fact("starting_balance", "Balance", projection.account.balance, **projection.account.evidence.as_dict()),
        ]
        text = _say(
            turn,
            "emi_ok",
            emi_amount=format_inr(emi.amount),
            due_day=turn.replies.day(emi_day.day, turn.language),
            projected=format_inr(emi_day.balance),
        )
        return Reply(text, facts, card=_cashflow_card(projection, turn.today), meta={"shortfall": False})
    return Reply(_say(turn, "emi_none"))


# --- the money picture (M12): insights, what-ifs, net worth, credit health -------------------------------------


def _config_fact(key: str, label: str, value: Any, source_ref: str, verified: str) -> dict[str, Any]:
    return fact(key, label, value, source=CONFIG, source_ref=source_ref, observed_at=verified)


def _consent_reply(turn: Turn, key: str, template: str) -> Reply:
    return Reply(_say(turn, key), actions=[_open(turn, "consents", {"template": template})], meta={"consent": False})


def _insights(turn: Turn) -> Reply:
    """A spending question, answered from the monthly insights under the `insights` consent only."""
    try:
        view = insights.insights_for(turn.session, turn.user)
    except NoAccountData:
        return Reply(_say(turn, "cashflow_no_data"))
    if isinstance(view, insights.NeedsConsent):
        return _consent_reply(turn, "insights_consent", view.template)
    year, month = (int(part) for part in view["month"].split("-"))
    month_text = turn.replies.month_year(year, month, turn.language)
    income, spending, savings = (Decimal(view[key]) for key in ("income", "spending", "savings"))
    facts = list(view["facts"])
    facts.append(
        fact("month", "Month", view["month"], source=CALCULATION, source_ref=INSIGHTS_MONTH_REF, observed_at=turn.now)
    )
    values = {"month": month_text, "income": format_inr(income), "spending": format_inr(spending)}
    if savings >= 0:
        parts = [_say(turn, "insights_summary", savings=format_inr(savings), **values)]
    else:
        parts = [_say(turn, "insights_overspent", overspent=format_inr(-savings), **values)]
    mom = view["month_over_month"]
    if mom and mom["change_pct"]:
        pct = int(mom["change_pct"])
        key = "insights_change_up" if pct > 0 else "insights_change_down"
        parts.append(_say(turn, key, pct=str(abs(pct))))
        facts.append(
            fact(
                "spending_change_pct",
                "Change in spending from the month before (%)",
                abs(pct),
                source=CALCULATION,
                source_ref="core.signals.insights:compute_insights, rounded to a whole per cent",
                observed_at=turn.now,
            )
        )
    health = view["health"]
    band = turn.replies.label(f"health_band_{health['band']}", turn.language)
    parts.append(_say(turn, "insights_health", score=str(health["score"]), max=str(health["max"]), band=band))
    facts.append(
        _config_fact(
            "health_max",
            "Most points on the health score (the weights add up to it)",
            health["max"],
            f"{HEALTH_SOURCE}:weights",
            health_rules().last_verified,
        )
    )
    tips = view["tips"]
    if tips:
        parts.append(_say(turn, "insights_tips", count=str(len(tips))))
        facts.append(
            fact(
                "tips_count",
                "Things Saathi noticed",
                len(tips),
                source=CALCULATION,
                source_ref=f"core.signals.insights:_tips ({INSIGHTS_SOURCE})",
                observed_at=turn.now,
            )
        )
    card = {
        "type": "insights",
        "data": {
            key: view[key]
            for key in ("month", "month_label", "complete", "income", "spending", "invested", "savings", "savings_rate")
        }
        | {
            "categories": view["categories"][:CARD_CATEGORIES],
            "month_over_month": mom,
            "upcoming": {**view["upcoming"], "items": view["upcoming"]["items"][:CARD_UPCOMING]},
            "debt": {"monthly_emis": view["debt"]["monthly_emis"], "emi_to_income": view["debt"]["emi_to_income"]},
            "emergency_fund": view["emergency_fund"],
            "health": {k: health[k] for k in ("score", "max", "band", "label", "parts")},
            "tips": [{k: tip[k] for k in ("id", "kind", "tone", "title", "detail")} for tip in tips],
        },
    }
    meta = {"health_score": health["score"], "month": view["month"]}
    return Reply(" ".join(parts), facts, [_open(turn, "insights", {"month": view["month"]})], card, meta)


def _what_if(turn: Turn) -> Reply:
    """'What if my salary is late by 5 days?': the projection under that delay and the cheapest way to cover it."""
    rules = forecast_rules()
    limit = rules.max_salary_delay_days
    previous = dict(turn.conversation.slots or {}) if turn.previous is Intent.WHAT_IF else {}
    awaiting = turn.previous is Intent.WHAT_IF and "delay_days" not in previous
    found = parse_delay_days(turn.text, bare=awaiting)
    slots = {} if found is None and turn.found.strong and turn.found.intent is Intent.WHAT_IF else previous
    if found is not None:
        slots["delay_days"] = {
            "value": found.days,
            "raw": found.raw,
            "source": USER_SOURCE,
            "source_ref": f"conversation_messages/{turn.message.id}: {found.raw!r}",
            "observed_at": turn.message.created_at.isoformat(),
        }
    turn.conversation.slots = slots
    limit_fact = _config_fact(
        "max_salary_delay_days",
        "Most days late Saathi looks at",
        limit,
        f"{FORECAST_SOURCE}:max_salary_delay_days",
        rules.last_verified,
    )
    if "delay_days" not in slots:
        return Reply(
            _say(turn, "what_if_ask_days", max=str(limit)),
            [limit_fact],
            [_open(turn, "what_if")],
            meta={"missing": ["delay_days"]},
        )
    given = slots["delay_days"]
    days = int(given["value"])
    said = fact(
        "delay_days_mentioned",
        "Days late you mentioned",
        days,
        **{k: given[k] for k in ("source", "source_ref", "observed_at")},
    )
    if days > limit:
        del slots["delay_days"]
        return Reply(
            _say(turn, "what_if_too_long", max=str(limit)), [said, limit_fact], meta={"missing": ["delay_days"]}
        )
    try:
        view = insights.what_if_for(turn.session, turn.user, days)
    except NoAccountData:
        return Reply(_say(turn, "cashflow_no_data"), [said], meta={"missing": []})
    if isinstance(view, insights.NeedsConsent):
        reply = _consent_reply(turn, "what_if_consent", view.template)
        reply.facts.append(said)
        return reply
    facts = [said, *view["facts"]]
    action = _open(turn, "what_if", {"salary_delay_days": days})
    salary = view["salary"]
    shortfall = view["shortfall"]
    card = {
        "type": "what_if",
        "data": {
            "salary_delay_days": days,
            "payday": salary["expected_date"] if salary else None,
            "usual_payday": salary["usual_date"] if salary else None,
            "shortfall": shortfall,
            "without_what_if": view["without_what_if"],
            "cheapest_plan": view["cheapest_plan"],
            "cheapest_plan_without_loan": view["cheapest_plan_without_loan"],
            "fixes": [
                {k: fix[k] for k in ("id", "kind", "title", "cost", "cost_known", "relief")}
                for fix in view["fixes"][:CARD_FIXES]
            ],
            "days": [{"date": d["date"], "balance": d["balance"]} for d in view["days"]],
        },
    }
    meta: dict[str, Any] = {"missing": [], "shortfall": shortfall["amount"]}
    if salary is None or salary["expected_date"] is None:
        return Reply(_say(turn, "what_if_no_salary"), facts, [action], card, meta)
    payday = turn.replies.day(date.fromisoformat(salary["expected_date"]), turn.language)
    observed = view["account"]["as_of"]
    if Decimal(shortfall["amount"]) <= 0:
        lowest_day = date.fromisoformat(shortfall["lowest_date"])
        facts.append(
            fact(
                "lowest_balance_date",
                "Lowest on",
                lowest_day.isoformat(),
                source=CALCULATION,
                source_ref="core.signals.what_if:shortfall_of",
                observed_at=observed,
            )
        )
        text = _say(
            turn,
            "what_if_ok",
            days=str(days),
            payday=payday,
            lowest=format_inr(Decimal(shortfall["lowest_balance"])),
            lowest_day=turn.replies.day(lowest_day, turn.language),
        )
        return Reply(text, facts, [action], card, meta)
    first_day = date.fromisoformat(shortfall["first_date"])
    facts.append(
        fact(
            "first_shortfall_date",
            "First short on",
            first_day.isoformat(),
            source=CALCULATION,
            source_ref="core.signals.what_if:shortfall_of",
            observed_at=observed,
        )
    )
    parts = [
        _say(
            turn,
            "what_if_short",
            days=str(days),
            payday=payday,
            shortfall=format_inr(Decimal(shortfall["amount"])),
            first_day=turn.replies.day(first_day, turn.language),
        )
    ]
    plan = view["cheapest_plan"]
    if plan is None:
        parts.append(_say(turn, "what_if_no_plan"))
    else:
        cost = Decimal(plan["cost"])
        if plan["cost_known"] and cost == 0:
            parts.append(_say(turn, "what_if_plan_free"))
        else:
            key = "what_if_plan" if plan["cost_known"] else "what_if_plan_fee"
            parts.append(_say(turn, key, cost=format_inr(cost)))
        meta["plan"] = plan["fix_ids"]
    return Reply(" ".join(parts), facts, [action], card, meta)


def _net_worth(turn: Turn) -> Reply:
    view = insights.net_worth_for(turn.session, turn.user)
    if isinstance(view, insights.NeedsConsent):
        return _consent_reply(turn, "net_worth_consent", view.template)
    assets, liquid = format_inr(Decimal(view["total_assets"])), format_inr(Decimal(view["liquid"]))
    card = {
        "type": "net_worth",
        "data": {
            key: view[key]
            for key in ("as_of", "total_assets", "total_liabilities", "net_worth", "liquid", "allocation", "needs")
        }
        | {"liabilities": view["liabilities"], "not_covered": view["not_covered"]},
    }
    actions = [_open(turn, "net_worth")]
    if view["net_worth"] is None:
        text = _say(turn, "net_worth_assets_only", assets=assets, liquid=liquid)
        consent = turn.replies.action_label("consents", turn.language)
        actions.append(_open(turn, "credit", {"needs_consent": credit.PURPOSE}, label=consent))
    else:
        text = _say(
            turn,
            "net_worth_summary",
            assets=assets,
            liabilities=format_inr(Decimal(view["total_liabilities"])),
            net_worth=format_inr(Decimal(view["net_worth"])),
            liquid=liquid,
        )
    return Reply(text, list(view["facts"]), actions, card, {"liabilities_known": view["net_worth"] is not None})


def _credit_consent(turn: Turn) -> Reply:
    label = turn.replies.action_label("consents", turn.language)
    return Reply(
        _say(turn, "credit_consent"),
        actions=[_open(turn, "credit", {"needs_consent": credit.PURPOSE}, label=label)],
        meta={"consent": False},
    )


def _credit(turn: Turn) -> Reply:
    try:
        provider = get_bureau_provider()
        consent, row = credit.current_report(turn.session, turn.user, provider, turn.now, use=credit.HEALTH_USE)
    except credit.CreditConsentRequired:
        return _credit_consent(turn)
    except BureauError:
        return Reply(_say(turn, "credit_unavailable"), actions=[_open(turn, "credit")])
    if row is None:
        return Reply(_say(turn, "credit_no_record"), actions=[_open(turn, "credit")])
    view = credit.credit_view(consent, row, turn.now)
    rules = credit_rules()
    facts = [
        *view["facts"],
        _config_fact(
            "scale_min", "Lowest on the scale", rules.scale_min, f"{CREDIT_SOURCE}:scale.min", rules.last_verified
        ),
        _config_fact(
            "scale_max", "Highest on the scale", rules.scale_max, f"{CREDIT_SOURCE}:scale.max", rules.last_verified
        ),
    ]
    band = turn.replies.label(f"credit_band_{view['band']}", turn.language)
    parts = [
        _say(
            turn,
            "credit_summary",
            score=str(view["score"]),
            band=band,
            min=str(rules.scale_min),
            max=str(rules.scale_max),
        )
    ]
    weak = [f for f in view["factors"] if f["status"] != "good"]
    if weak:
        weakest = min(weak, key=lambda f: Decimal(f["points"]) / f["max_points"])
        parts.append(
            _say(turn, "credit_weakest", factor=turn.replies.label(f"credit_factor_{weakest['id']}", turn.language))
        )
    card = {
        "type": "credit",
        "data": {
            key: view[key]
            for key in ("score", "band", "band_label", "label", "model", "disclaimer", "scale", "simulations")
        }
        | {
            "factors": [
                {k: f[k] for k in ("id", "label", "value", "points", "max_points", "status")} for f in view["factors"]
            ],
            "report": {k: view["report"][k] for k in ("report_id", "bureau", "as_of", "synthetic")},
        },
    }
    return Reply(" ".join(parts), facts, [_open(turn, "credit")], card, {"score": view["score"]})


# --- afford and goal: slot filling ----------------------------------------------------------------------------


def slots_complete(intent: Intent, slots: dict[str, Any]) -> bool:
    if intent in (Intent.AFFORD, Intent.LOAN):
        return "amount" in slots
    if intent is Intent.GOAL:
        # A goals summary asks nothing back, so it waits for no follow-up.
        return bool(slots.get(SUMMARY_SLOT)) or ("amount" in slots and "target" in slots)
    if intent is Intent.WHAT_IF:
        return "delay_days" in slots
    return True


def gives_slot(text: str, today: date) -> bool:
    return bool(parse_amounts(text) or purchase_item(text) or parse_target_month(text, today, bare_year=True))


def _collect(turn: Turn, intent: Intent) -> dict[str, Any]:
    previous = dict(turn.conversation.slots or {}) if turn.previous in SLOT_INTENTS else {}
    if previous.get(SUMMARY_SLOT):
        previous = {}
    fresh_question = (
        turn.found.strong and turn.found.intent == intent == turn.previous and slots_complete(intent, previous)
    )
    slots = {} if fresh_question else previous
    where = f"conversation_messages/{turn.message.id}"
    observed = turn.message.created_at.isoformat()
    if amounts := parse_amounts(turn.text):
        largest = max(amounts, key=lambda mention: mention.value)
        slots["amount"] = {
            "value": str(largest.value),
            "raw": largest.raw,
            "source": USER_SOURCE,
            "source_ref": f"{where}#chars={largest.start}-{largest.end}",
            "observed_at": observed,
        }
    if item := purchase_item(turn.text):
        slots["item"] = item
    if intent is Intent.GOAL and (kind := goal_type_of(turn.text)) != FALLBACK_GOAL_TYPE:
        slots["goal_type"] = kind
    awaiting_date = intent is Intent.GOAL and turn.previous is Intent.GOAL
    if target := parse_target_month(turn.text, turn.today, bare_year=awaiting_date):
        slots["target"] = {
            "value": target.iso,
            "raw": target.raw,
            "source": USER_SOURCE if target.explicit else SLOTS_SOURCE,
            "source_ref": f"{where}: {target.raw!r}" + ("" if target.explicit else f" from {turn.today.isoformat()}"),
            "observed_at": observed,
        }
    return slots


def _slot_facts(intent: Intent, slots: dict[str, Any]) -> list[dict[str, Any]]:
    facts = []
    if amount := slots.get("amount"):
        key, label = {
            Intent.AFFORD: ("price", "Price you mentioned"),
            Intent.LOAN: ("loan_amount", "Amount to borrow"),
        }.get(intent, ("goal_amount", "Amount to save"))
        facts.append(
            fact(key, label, amount["value"], **{k: amount[k] for k in ("source", "source_ref", "observed_at")})
        )
    if (target := slots.get("target")) and intent is Intent.GOAL:
        facts.append(
            fact(
                "target_month",
                "Target month",
                target["value"],
                **{k: target[k] for k in ("source", "source_ref", "observed_at")},
            )
        )
    return facts


def _jsonable(value: Any) -> Any:
    """Card data is stored as JSON: amounts as decimal strings, dates as ISO strings."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(item) for item in value]
    return value


def _card_quotes(quotes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: quote[key] for key in CARD_QUOTE_KEYS} for quote in quotes[:TOP_QUOTES]]


def _given(slot: dict[str, Any]) -> Given:
    return Given(
        Decimal(slot["value"]),
        source=slot["source"],
        source_ref=slot["source_ref"],
        observed_at=datetime.fromisoformat(slot["observed_at"]),
    )


def _verdict_text(turn: Turn, result: AffordResult, item: str) -> list[str]:
    price = format_inr(result.price)
    chosen = result.recommended
    if result.verdict == "yes":
        return [_say(turn, "afford_yes", price=price, item=item, buffer=format_inr(result.context.buffer))]
    if chosen is not None and chosen.kind == "loan" and chosen.quote is not None:
        values = {
            "item": item,
            "price": price,
            "lender": chosen.quote.lender_name,
            "emi_min": format_inr(chosen.emi_min or Decimal(0)),
            "tenure": str(chosen.tenure_months),
        }
        if chosen.emi_max is not None:
            parts = [_say(turn, "afford_plan_loan", emi_max=format_inr(chosen.emi_max), **values)]
        else:
            parts = [_say(turn, "afford_plan_loan_from", **values)]
        if chosen.down_payment:
            parts.append(_say(turn, "afford_down", down=format_inr(chosen.down_payment)))
        return parts
    if chosen is not None and chosen.kind == "wait" and chosen.wait_months is not None:
        values = {
            "item": item,
            "monthly": format_inr(chosen.monthly_saving or Decimal(0)),
            "months": str(chosen.wait_months),
        }
        if result.verdict == "yes_with_plan":
            return [_say(turn, "afford_plan_wait", **values)]
        return [_say(turn, "afford_not_now_wait", price=price, **values)]
    return [_say(turn, "afford_not_now", price=price, item=item)]


def _afford(turn: Turn) -> Reply:
    slots = _collect(turn, Intent.AFFORD)
    turn.conversation.slots = slots
    item = slots.get("item")
    if "amount" not in slots:
        facts = _slot_facts(Intent.AFFORD, slots)
        if item:
            return Reply(_say(turn, "afford_ask_price", item=item), facts, meta={"missing": ["amount"]})
        return Reply(_say(turn, "afford_ask_what"), facts, meta={"missing": ["item", "amount"]})
    label = item or turn.replies.label("item_purchase", turn.language)
    price = _given(slots["amount"])
    request = AffordRequest(item=item or "", price=price)
    result, view = loans.assess_for_user(turn.session, turn.user, request, turn.today, turn.now)
    category: Category = view["category"]
    params = {"item": item, "price": str(price.value), "category": category}
    if result is None:
        text = _say(turn, "afford_needs_input", item=label, price=format_inr(price.value))
        actions = [_open(turn, "afford", params), _open(turn, "consents", {"template": AFFORD_TEMPLATE})]
        return Reply(text, view["facts"], actions, meta={"missing": [], "needs": view["needs"]})

    facts = list(view["facts"])
    parts = _verdict_text(turn, result, label)
    impact = result.goal_impact
    if impact is not None and impact.delay_months > 0:
        facts.append(
            fact(
                "goal_name",
                "Goal affected",
                impact.goal_name,
                source="user_input",
                source_ref=f"goals/{impact.goal_id}#name",
                observed_at=turn.now,
            )
        )
        parts.append(_say(turn, "afford_goal_delay", goal=impact.goal_name, delay=str(impact.delay_months)))
    chosen = result.recommended
    borrow = chosen.principal if chosen is not None and chosen.principal is not None else price.value
    recommended = next((s for s in view["scenarios"] if chosen is not None and s["id"] == chosen.id), None)
    card = {
        "type": "afford",
        "data": _jsonable(
            {
                "item": item,
                "category": category,
                "price": price.value,
                "verdict": result.verdict,
                "data_source": view["data_source"],
                "recommended": recommended,
                "goal_impact": view["goal_impact"],
                "quotes": _card_quotes(view["quotes"]),
                "disclaimer": view["disclaimer"],
            }
        ),
    }
    actions = [
        _open(turn, "afford", params, label=turn.replies.label("afford_details", turn.language)),
        _open(turn, "loans", {"category": category, "amount": str(borrow)}),
    ]
    meta = {"missing": [], "verdict": result.verdict, "data_source": view["data_source"]}
    return Reply(" ".join(parts), facts, actions, card, meta)


# --- loan: the honest comparison ------------------------------------------------------------------------------


def _loan_category(turn: Turn, slots: dict[str, Any]) -> Category:
    """From this message's words; a bare "loan chahiye" keeps the kind already asked about, or the item's."""
    found = category_of(turn.text)
    if found == "personal":
        found = slots.get(LOAN_CATEGORY_SLOT) or category_of(str(slots.get("item") or ""))
    return found


def _loan_facts(quote: LenderQuote, now: datetime) -> list[dict[str, Any]]:
    name = quote.lender_name
    facts = [
        loans.rate_fact("best_rate_min", f"{name}: lowest published rate (% a year)", quote.rate_min, quote),
        fact(
            "best_emi_min",
            f"{quote.lender_name}: EMI at the lowest published rate",
            quote.emi_min,
            source=loans.CALCULATION,
            source_ref=f"{LOANS_ENGINE}:emi",
            observed_at=now,
        ),
    ]
    if quote.rate_max is not None and quote.emi_max is not None:
        facts += [
            loans.rate_fact("best_rate_max", f"{name}: highest published rate (% a year)", quote.rate_max, quote),
            fact(
                "best_emi_max",
                f"{quote.lender_name}: EMI at the highest published rate",
                quote.emi_max,
                source=loans.CALCULATION,
                source_ref=f"{LOANS_ENGINE}:emi",
                observed_at=now,
            ),
        ]
    return facts


def _loan(turn: Turn) -> Reply:
    slots = _collect(turn, Intent.LOAN)
    category = _loan_category(turn, slots)
    slots[LOAN_CATEGORY_SLOT] = category
    turn.conversation.slots = slots
    kind = turn.replies.label(f"loan_{category}", turn.language)
    tenure = loans.default_tenure(category)
    params: dict[str, Any] = {"category": category, "tenure_months": tenure}
    facts = _slot_facts(Intent.LOAN, slots)
    if "amount" not in slots:
        return Reply(
            _say(turn, "loan_ask_amount", loan=kind),
            facts,
            [_open(turn, "loans", params)],
            meta={"missing": ["amount"]},
        )
    amount = Decimal(slots["amount"]["value"])
    params["amount"] = str(amount)
    quotes = compare(category, amount, tenure)
    top = loans.top_quotes(quotes)
    facts.append(
        fact(
            "tenure_months",
            "Loan length in months (Saathi's usual length for this kind of loan)",
            tenure,
            source=LENDERS_SOURCE,
            source_ref=f"default_tenure_months.{category}",
            observed_at=turn.now,
        )
    )
    values = {"loan": kind, "amount": format_inr(amount), "tenure": str(tenure)}
    best = best_eligible(quotes)
    if best is None:
        text = _say(turn, "loan_compare_none", **values)
    else:
        facts += _loan_facts(best, turn.now)
        values |= {"lender": best.lender_name, "emi_min": format_inr(best.emi_min)}
        if best.emi_max is not None:
            text = _say(turn, "loan_compare", emi_max=format_inr(best.emi_max), **values)
        else:
            text = _say(turn, "loan_compare_from", **values)
    header = loans.compare_view(category, amount, tenure)
    card = {
        "type": "loan_compare",
        "data": _jsonable(
            {
                "category": category,
                "amount": amount,
                "tenure_months": tenure,
                "quotes": _card_quotes([loans.quote_view(q) for q in top]),
                "disclaimer": header["disclaimer"],
                "ranking": header["ranking"],
            }
        ),
    }
    return Reply(text, facts, [_open(turn, "loans", params)], card, meta={"missing": []})


def _goal_word(turn: Turn, slots: dict[str, Any], kind: str) -> str:
    """How templates name the thing: the user's word, else the goal type ("emergency fund"), else "goal"."""
    if item := slots.get("item"):
        return str(item)
    if kind == FALLBACK_GOAL_TYPE:
        return turn.replies.label("item_goal", turn.language)
    word = turn.replies.label(f"goal_{kind}", turn.language)
    return word.lower() if turn.language == "en" else word


def _goal_name(turn: Turn, slots: dict[str, Any], kind: str) -> str:
    """The draft's name: the user's word capitalised ("Car", "iPhone 15", "कार"), else the goal type's label."""
    item = str(slots.get("item") or "")
    if item and item.lower() not in ("home", "house"):
        return item[0].upper() + item[1:] if item.islower() else item
    return turn.replies.label(f"goal_{kind}", turn.language)


def _goals_summary(turn: Turn) -> Reply:
    turn.conversation.slots = {SUMMARY_SLOT: True}
    action = _open(turn, "goals", label=turn.replies.label("goals_open", turn.language))
    totals = goals_totals(saved_goals(turn.session, turn.user), turn.today)
    if totals.active == 0:
        return Reply(_say(turn, "goals_none"), actions=[action], meta={"summary": True})

    def total(key: str, label: str, value: Any) -> dict[str, Any]:
        ref = f"{GOALS_ENGINE}:totals ({key}, active goals)"
        return fact(key, label, value, source=CALCULATION, source_ref=ref, observed_at=turn.now)

    facts = [
        total("active_goals", "Active goals", totals.active),
        total("total_remaining", "Still to save, all active goals", totals.remaining),
        total("total_monthly_need", "Needed each month, active goals with a date", totals.monthly_need),
    ]
    text = _say(
        turn,
        "goals_summary",
        count=str(totals.active),
        remaining=format_inr(totals.remaining),
        monthly=format_inr(totals.monthly_need),
    )
    return Reply(text, facts, [action], meta={"summary": True})


def _goal_draft(turn: Turn, slots: dict[str, Any], facts: list[dict[str, Any]], kind: str) -> Reply:
    """The goal as Saathi understood it, with the monthly amount it needs (core.decision.goals), ready to save."""
    amount = Decimal(slots["amount"]["value"])
    year, month = (int(part) for part in slots["target"]["value"].split("-"))
    target_date = date(year, month, calendar.monthrange(year, month)[1])
    numbers = compute_goal(
        target=amount, saved=Decimal(0), target_date=target_date, contribution=None, status="active", today=turn.today
    )
    required = numbers.required_monthly if numbers.required_monthly is not None else numbers.remaining
    name = _goal_name(turn, slots, kind)
    saved = Decimal(0).quantize(PAISE)
    facts = [
        *facts,
        fact(
            "target_date",
            "Target date (the end of the target month)",
            target_date.isoformat(),
            source=CALCULATION,
            source_ref=f"{SERVICE_REF}:goal_draft, last day of {slots['target']['value']}",
            observed_at=turn.now,
        ),
        fact(
            "current_savings",
            "Saved so far (none mentioned yet)",
            saved,
            source=CALCULATION,
            source_ref=f"{SERVICE_REF}:goal_draft",
            observed_at=turn.now,
        ),
        fact(
            "months_left",
            "Whole months left",
            numbers.months_left,
            source=CALCULATION,
            source_ref=f"{GOALS_ENGINE}:months_left",
            observed_at=turn.now,
        ),
        fact(
            "required_monthly",
            required_label(),
            required,
            source=CALCULATION,
            source_ref=f"{GOALS_ENGINE}:required_monthly",
            observed_at=turn.now,
        ),
    ]
    target = turn.replies.month_year(year, month, turn.language)
    item = _goal_word(turn, slots, kind)
    parts = [_say(turn, "goal_ready", amount=format_inr(amount), item=item, target=target)]
    if numbers.months_left:
        parts.append(_say(turn, "goal_draft_monthly", monthly=format_inr(required), target=target))
    else:
        parts.append(_say(turn, "goal_draft_this_month", monthly=format_inr(required)))
    card = {
        "type": "goal_draft",
        "data": {
            "name": name,
            "type": kind,
            "target_amount": str(amount),
            "target_date": target_date.isoformat(),
            "current_savings": str(saved),
            "required_monthly": str(required),
        },
    }
    params = {"name": name, "type": kind, "target_amount": str(amount), "target_date": target_date.isoformat()}
    return Reply(" ".join(parts), facts, [_open(turn, "goals", params)], card, meta={"missing": []})


def _goal(turn: Turn) -> Reply:
    asks_nothing_new = not parse_amounts(turn.text) and not parse_target_month(turn.text, turn.today, bare_year=True)
    if asks_nothing_new and asks_about_goals(turn.text):
        return _goals_summary(turn)
    slots = _collect(turn, Intent.GOAL)
    turn.conversation.slots = slots
    facts = _slot_facts(Intent.GOAL, slots)
    kind = str(slots.get("goal_type") or goal_type_of(slots.get("item")))
    label = _goal_word(turn, slots, kind)
    if "amount" not in slots:
        missing = ["amount"] + ([] if "target" in slots else ["target"])
        return Reply(_say(turn, "goal_ask_amount", item=label), facts, meta={"missing": missing})
    cap = goal_rules().max_amount
    if Decimal(slots["amount"]["value"]) > cap:
        del slots["amount"]
        limit = fact(
            "goal_cap", "Largest goal", cap, source=GOALS_RULES_SOURCE, source_ref="max_amount", observed_at=turn.now
        )
        text = _say(turn, "goal_too_big", cap=format_inr(cap), item=label)
        return Reply(text, [*_slot_facts(Intent.GOAL, slots), limit], meta={"missing": ["amount"]})
    amount = format_inr(Decimal(slots["amount"]["value"]))
    if "target" not in slots:
        return Reply(_say(turn, "goal_ask_date", amount=amount, item=label), facts, meta={"missing": ["target"]})
    return _goal_draft(turn, slots, facts, kind)


# --- general questions: LLM with a number guard ---------------------------------------------------------------


def _investment_advice(turn: Turn, rejected: list[str] | None = None) -> Reply:
    """Education about asset classes and a what-if, never a product (C0, config/coach/policy.yaml)."""
    label = turn.replies.label("investment_what_if", turn.language)
    meta: dict[str, Any] = {"answered_by": "template", "policy": POLICY_SOURCE}
    if rejected:
        meta["rejected"] = rejected
    return Reply(
        _say(turn, "investment_advice"),
        actions=[_open(turn, "goals", label=label)],
        meta=meta,
        disclosure=coach_disclosure(),
    )


_CARD_SUBSCRIPTION_KEYS: Final = (
    "id",
    "merchant",
    "category",
    "amount",
    "cadence",
    "cadence_confirmed",
    "status",
    "new",
    "next_expected",
    "yearly_cost",
    "price_change",
    "check_in",
    "duplicate_of",
)


def _subscriptions(turn: Turn) -> Reply:
    """'My subscriptions', 'what am I paying for every month': the register (core/signals/subscriptions.py) from the
    accounts and uploads the user consented to, with the totals as facts."""
    register, has_data = subscriptions.load_register(turn.session, turn.user, turn.now)
    view = subscriptions.register_view(register, has_data)
    actions = [_open(turn, "subscriptions")]
    card_data = {
        "as_of": view["as_of"],
        "totals": view["totals"],
        "subscriptions": [{key: item[key] for key in _CARD_SUBSCRIPTION_KEYS} for item in view["subscriptions"]],
        "duplicates": view["duplicates"],
    }
    card = {"type": "subscriptions", "data": card_data}
    meta: dict[str, Any] = {"has_data": has_data, "count": len(register.subscriptions)}
    if not register.subscriptions:
        return Reply(_say(turn, "subscriptions_none"), actions=actions, card=card, meta=meta)
    facts = list(view["facts"])
    parts = [
        _say(
            turn,
            "subscriptions_summary",
            count=str(len(register.counted)),
            monthly=format_inr(register.monthly_total),
            yearly=format_inr(register.yearly_total),
        )
    ]
    attention = [
        sub
        for sub in register.subscriptions
        if sub.status in ("price_changed", "missed", "stopped") or sub.check_in or sub.new or sub.duplicate_of
    ]
    if attention:
        parts.append(_say(turn, "subscriptions_attention", count=str(len(attention))))
        facts.append(
            fact(
                "attention_count",
                "Subscriptions that need a look",
                len(attention),
                source=subscriptions.ENGINE,
                source_ref="price changed, missed, stopped, new, duplicate or a check-in due",
                observed_at=turn.now,
            )
        )
    return Reply(" ".join(parts), facts, actions, card, meta)


def _scenario_change(turn: Turn, scenario: dict[str, Any]) -> str:
    """The modelled change in the user's language; numbers only from the scenario the user wrote."""
    start = ""
    if month := scenario.get("from_month"):
        year, number = (int(part) for part in str(month).split("-"))
        start = _say(turn, "scenario_from", month=turn.replies.month_year(year, number, turn.language))
    pct = scenario.get("pct")
    direction = "up" if Decimal(str(pct or scenario.get("delta") or 0)) > 0 else "down"
    value = f"{abs(Decimal(str(pct))).normalize():f}%" if pct is not None else ""
    if pct is None and scenario.get("delta") is not None:
        value = format_inr(abs(Decimal(str(scenario["delta"]))))
    if scenario["type"] == "category_change":
        category = category_label(str(scenario["category"]))[turn.language]
        return _say(turn, f"scenario_category_{direction}", category=category, value=value, start=start)
    if scenario.get("amount") is not None:
        amount = format_inr(Decimal(str(scenario["amount"])))
        if scenario["type"] == "income_change":
            return _say(turn, "scenario_income_new", value=amount, start=start)
        item = category_label(str(scenario["category"]))[turn.language]
        return _say(turn, "scenario_fixed_new", item=item, value=amount, start=start)
    if scenario["type"] == "income_change":
        return _say(turn, f"scenario_income_{direction}", value=value, start=start)
    item = category_label(str(scenario["category"]))[turn.language]
    return _say(turn, f"scenario_fixed_{direction}", item=item, value=value, start=start)


def _scenario(turn: Turn) -> Reply:
    """'What if I cut dining out by 30%?', 'what if my rent goes up by 5000?', 'what if I get a 10% raise?': the
    change read deterministically, modelled by core/decision/scenarios.py against the profile, budget plan and goals,
    with a `scenario` card and the planner one tap away. Modelling, never advice."""
    draft = parse_scenario(turn.text, turn.today)
    if draft.scenario is None:
        return Reply(_say(turn, "scenario_ask"), actions=[_open(turn, "plan")], meta={"missing": list(draft.missing)})
    where = f"conversation_messages/{turn.message.id}"
    observed = turn.message.created_at.isoformat()
    facts = [
        fact(
            f"said_{m['field']}",
            {"pct": "Change you mentioned (%)", "amount": "Amount you mentioned", "from_month": "From"}[m["field"]],
            m["value"],
            source=USER_SOURCE,
            source_ref=f"{where}: {m['raw']!r}" + (f"#chars={m['start']}-{m['end']}" if m["start"] is not None else ""),
            observed_at=observed,
        )
        for m in draft.mentions
    ]
    try:
        view = plan.simulate_view(turn.session, turn.user, turn.now, [draft.scenario])
    except plan.PlanUnavailable as error:
        if error.status == 403:
            reply = _consent_reply(turn, "scenario_consent", str(error.body.get("needs_consent")))
            reply.facts = facts
            return reply
        return Reply(_say(turn, "cashflow_no_data"), facts, [_open(turn, "plan")], meta={"needs": error.body["needs"]})
    except ScenarioError as error:
        return Reply(_say(turn, "scenario_unknown"), facts, [_open(turn, "plan")], meta={"error": str(error)})
    facts += view["facts"]
    summary = view["summary"]
    year, number = (int(part) for part in summary["change_month"].split("-"))
    free = summary["free_cash_change_month"]
    parts = [
        _scenario_change(turn, view["scenarios"][0]),
        _say(
            turn,
            "scenario_free_cash",
            month=turn.replies.month_year(year, number, turn.language),
            before=format_inr(Decimal(free["baseline"])),
            after=format_inr(Decimal(free["scenario"])),
        ),
    ]
    moved = [g for g in view["goals"] if g["delta_months"]]
    for goal in moved[:CARD_GOALS]:
        months = abs(int(goal["delta_months"]))
        completion = goal["scenario"]["expected_completion"]
        parts.append(
            _say(
                turn,
                "scenario_goal_earlier" if goal["delta_months"] < 0 else "scenario_goal_later",
                goal=goal["name"],
                months=str(months),
                unit=turn.replies.label("month_one" if months == 1 else "month_many", turn.language),
                date=turn.replies.day(date.fromisoformat(completion), turn.language) if completion else "-",
            )
        )
    if not view["goals"]:
        parts.append(_say(turn, "scenario_no_goals"))
    elif not moved:
        parts.append(_say(turn, "scenario_goal_same"))
    parts.append(_say(turn, "scenario_modelling"))
    card = {"type": "scenario", "data": plan.card_data(view)}
    action = _open(turn, "plan", {"scenarios": view["scenarios"]})
    meta = {"scenario": draft.scenario["type"], "label": view["label"], "goals_moved": len(moved)}
    return Reply(" ".join(parts), facts, [action], card, meta, disclosure=view["disclosure"])


def _general(turn: Turn) -> Reply:
    problems: list[str] = []
    answer = ""
    answered_by = "template"
    if named := find_securities(turn.text):
        # The question names a security ("is INF... a good fund?"): no LLM call, the answer is education.
        return _investment_advice(turn, [f"question {problem}" for problem in named])
    if turn.llm is None:
        problems.append("no LLM")
    else:
        try:
            with llm_scope(f"assistant:{turn.conversation.id}", [turn.user.name, turn.user.phone]):
                answer = turn.llm.draft(
                    GENERAL_TASK, [], {"question": turn.text, "language": LANGUAGE_NAMES[turn.language]}
                )
            answered_by = str(getattr(turn.llm, "last_provider", None) or turn.llm.name)
            if answered_by == "mock":
                problems.append("no real LLM is configured")
            else:
                if securities := find_securities(answer):
                    return _investment_advice(turn, securities)
                problems += check_general_answer(answer, user_text=turn.text)
        except LLMError as error:
            problems.append(str(error))
    if problems:
        meta = {"answered_by": "template", "rejected": problems}
        return Reply(_say(turn, "general_fallback"), actions=_quick_replies(turn), meta=meta)
    return Reply(answer.strip(), meta={"answered_by": answered_by})


HANDLERS: Final[dict[Intent, Callable[[Turn], Reply]]] = {
    Intent.HOSPITAL: _hospital,
    Intent.SCAM: _scam,
    Intent.REFUND: _refund,
    Intent.APPEAL: _appeal,
    Intent.CASHLESS: _cashless,
    Intent.EMI: _emi,
    Intent.CASHFLOW: _cashflow,
    Intent.READINESS: _readiness,
    Intent.AFFORD: _afford,
    Intent.LOAN: _loan,
    Intent.WHAT_IF: _what_if,
    Intent.NET_WORTH: _net_worth,
    Intent.CREDIT: _credit,
    Intent.INVESTMENT_ADVICE: _investment_advice,
    Intent.SUBSCRIPTIONS: _subscriptions,
    Intent.SCENARIO: _scenario,
    Intent.GOAL: _goal,
    Intent.PROTECTION: _protection,
    Intent.SPECIALIST: _specialist,
    Intent.GREETING: _greeting,
    Intent.GENERAL: _general,
}


# --- conversations --------------------------------------------------------------------------------------------


def title_from(text: str) -> str:
    return " ".join(text.split())[:TITLE_MAX].rstrip()


def route(previous: Intent | None, slots: dict[str, Any], found: IntentMatch, text: str, today: date) -> Intent:
    """A follow-up keeps filling an afford or goal question unless it brings a stronger intent of its own."""
    if previous is None or previous not in SLOT_INTENTS:
        return found.intent
    follow_up = found.intent in (Intent.GENERAL, previous) or (found.intent in SLOT_INTENTS and not found.strong)
    if follow_up and (not slots_complete(previous, slots) or gives_slot(text, today)):
        return previous
    return found.intent


def get_conversation(session: Session, user: User, conversation_id: uuid.UUID) -> Conversation:
    conversation = session.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise AssistantError("Conversation not found.", 404)
    return conversation


def list_conversations(session: Session, user: User) -> list[Conversation]:
    return list(
        session.execute(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
        ).scalars()
    )


def messages_of(session: Session, conversation: Conversation) -> list[ConversationMessage]:
    return list(
        session.execute(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation.id)
            .order_by(ConversationMessage.seq)
        ).scalars()
    )


def last_message(session: Session, conversation: Conversation) -> ConversationMessage | None:
    return session.execute(
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.seq.desc())
        .limit(1)
    ).scalar_one_or_none()


def rename(session: Session, user: User, conversation_id: uuid.UUID, title: str) -> Conversation:
    conversation = get_conversation(session, user, conversation_id)
    clean = title_from(title)
    if not clean:
        raise AssistantError("Give the conversation a title.", 422)
    conversation.title = clean
    session.flush()
    return conversation


def delete(session: Session, user: User, conversation_id: uuid.UUID) -> None:
    session.delete(get_conversation(session, user, conversation_id))
    session.flush()


def _add_message(
    session: Session,
    conversation: Conversation,
    role: str,
    text: str,
    intent: Intent,
    payload: dict[str, Any],
    now: datetime,
) -> ConversationMessage:
    seq = session.execute(
        select(func.coalesce(func.max(ConversationMessage.seq), 0)).where(
            ConversationMessage.conversation_id == conversation.id
        )
    ).scalar_one()
    message = ConversationMessage(
        id=uuid.uuid4(),
        conversation_id=conversation.id,
        seq=int(seq) + 1,
        role=role,
        text=text,
        intent=intent.value,
        payload=payload,
        created_at=now,
        updated_at=now,
    )
    session.add(message)
    session.flush()
    return message


def handle_message(
    session: Session,
    user: User,
    text: str,
    conversation_id: uuid.UUID | None = None,
    language: str | None = None,
    *,
    llm: LLMProvider | None = None,
    helpline: str | None = None,
) -> tuple[Conversation, ConversationMessage, ConversationMessage]:
    """Saves the user's message and Saathi's reply. `language` is the profile language (default: the user's)."""
    clean = text.strip()
    if not clean:
        raise AssistantError("Type a message.", 422)
    if len(clean) > MAX_TEXT:
        raise AssistantError(f"Messages can be up to {MAX_TEXT} characters.", 422)
    now = utcnow()
    if conversation_id is None:
        conversation = Conversation(
            id=uuid.uuid4(), user_id=user.id, title=title_from(clean), intent=Intent.GENERAL.value, slots={}
        )
        session.add(conversation)
        session.flush()
        previous = None
    else:
        conversation = get_conversation(session, user, conversation_id)
        previous = Intent(conversation.intent)
    found = match(clean)
    today = now.astimezone(IST).date()
    intent = route(previous, dict(conversation.slots or {}), found, clean, today)
    user_message = _add_message(session, conversation, "user", clean, intent, {}, now)
    turn = Turn(
        session=session,
        user=user,
        conversation=conversation,
        previous=previous,
        message=user_message,
        text=clean,
        found=found,
        language=reply_language(clean, language or user.language),
        now=now,
        replies=load_replies(),
        llm=llm,
        helpline=get_settings().helpline if helpline is None else helpline,
    )
    reply = HANDLERS[intent](turn)
    reply.meta.setdefault("language", turn.language)
    reply_message = _add_message(session, conversation, "saathi", reply.text, intent, reply.payload(), now)
    if intent not in SLOT_INTENTS:
        conversation.slots = {}
    conversation.intent = intent.value
    conversation.updated_at = now
    session.flush()
    return conversation, user_message, reply_message


# --- views ----------------------------------------------------------------------------------------------------


def message_view(message: ConversationMessage) -> dict[str, Any]:
    payload = message.payload or {}
    view = {
        "id": message.id,
        "role": message.role,
        "text": message.text,
        "intent": message.intent,
        "created_at": message.created_at,
        "facts": list(payload.get("facts") or []),
        "actions": list(payload.get("actions") or []),
        "card": payload.get("card"),
    }
    if payload.get("disclosure"):
        view["disclosure"] = payload["disclosure"]
    return view


def summary_view(session: Session, conversation: Conversation) -> dict[str, Any]:
    last = last_message(session, conversation)
    return {
        "id": conversation.id,
        "title": conversation.title,
        "intent": conversation.intent,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "last_message": last.text if last else None,
    }
