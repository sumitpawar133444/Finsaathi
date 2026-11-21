"""Saathi-internal tools over data Saathi already holds (fetched under Account Aggregator consents).

They go through the gateway like partner tools, so consent and family scopes are enforced the same way, and they
read only data fetched under a consent given for one of the call's purposes (spec §11 purpose limitation). The
insights and what-if tools also read the user's statement uploads whose own consent lists that purpose (C1).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from pydantic import Field

from core.clock import IST
from core.decision.afford import Figure, figures_from_accounts
from core.gateway.tools import ToolCall, ToolInput, ToolOutput, ToolSpec
from core.signals.cashflow_forecast import expected_dates, is_emi_stream
from core.signals.context import load_finance

SERVER = "aa"
AFFORD_TOOL = "aa.fetch_afford_data"
# The consent purpose of the `affordability` template (config/rules/aa_consents.yaml).
AFFORD_PURPOSE = "affordability_check"
# M12: each tool serves only its own template's purpose (`insights`, `what_if`, `net_worth`).
INSIGHTS_TOOL = "aa.fetch_insights_data"
INSIGHTS_PURPOSE = "spending_insights"
WHAT_IF_TOOL = "aa.fetch_what_if_data"
WHAT_IF_PURPOSE = "cashflow_what_if"
NET_WORTH_TOOL = "aa.fetch_holdings"
NET_WORTH_PURPOSE = "net_worth"
NET_WORTH_FI_TYPES = ("DEPOSIT", "TERM_DEPOSIT", "MUTUAL_FUNDS", "EQUITIES")
_NON_INCOME = frozenset({"transfer", "refund", "interest"})


class CashInput(ToolInput):
    window_days: int = Field(ge=1, le=60)


class AffordDataInput(ToolInput):
    pass


class InsightsInput(ToolInput):
    month: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


class WhatIfInput(ToolInput):
    salary_delay_days: int = Field(default=0, ge=0, le=60)
    skip: tuple[str, ...] = Field(default=(), max_length=30)


class NetWorthInput(ToolInput):
    pass


def cash_position(call: ToolCall, args: CashInput) -> ToolOutput:
    """Liquid balance and the recurring debits expected in the next `window_days` days, with evidence."""
    finance = load_finance(call.session, call.subject.id, call.purposes)
    today = call.now.astimezone(IST).date()
    end = today + timedelta(days=args.window_days - 1)
    obligations = []
    for stream in finance.streams:
        if stream.type != "DEBIT":
            continue
        for when in expected_dates(stream, today, end, delay_days=0):
            obligations.append(
                {
                    "category": stream.category,
                    "amount": str(stream.amount),
                    "date": when.isoformat(),
                    **stream.evidence.as_dict(),
                }
            )
    obligations.sort(key=lambda item: (item["date"], item["category"] or ""))
    data = {
        "liquid_balance": str(sum((account.balance for account in finance.accounts), Decimal(0))),
        "accounts": [
            {
                "masked_number": a.masked_number,
                "balance": str(a.balance),
                "as_of": a.as_of.isoformat(),
                **a.evidence.as_dict(),
            }
            for a in finance.accounts
        ],
        "obligations": obligations,
        "obligations_total": str(sum((Decimal(item["amount"]) for item in obligations), Decimal(0))),
        "window": f"{today.isoformat()}..{end.isoformat()}",
        "monthly_inflow": str(
            sum(
                (s.amount for s in finance.streams if s.type == "CREDIT" and (s.category or "") not in _NON_INCOME),
                Decimal(0),
            )
        ),
        "existing_emis": str(sum((s.amount for s in finance.streams if is_emi_stream(s)), Decimal(0))),
    }
    return ToolOutput(data, f"cash-position:{call.subject.id}:{today.isoformat()}")


def _figure(figure: Figure) -> dict[str, Any]:
    return {
        "value": str(figure.value),
        "source": figure.source,
        "source_ref": figure.source_ref,
        "observed_at": figure.observed_at.isoformat(),
    }


def afford_figures(call: ToolCall, args: AffordDataInput) -> ToolOutput:
    """Income, spending, EMIs and savings for "Can I afford it?" (core/decision/afford.py), each with its evidence;
    `figures` is null when the consented data has no transactions in the averaging window."""
    today = call.now.astimezone(IST).date()
    figures = figures_from_accounts(load_finance(call.session, call.subject.id, call.purposes), today)
    data: dict[str, Any] = {"figures": None, "window": None}
    if figures is not None:
        data["figures"] = {
            key: _figure(getattr(figures, key))
            for key in ("monthly_income", "monthly_expenses", "existing_emis", "savings")
        }
        data["window"] = [day.isoformat() for day in figures.window]
    return ToolOutput(data, f"afford-figures:{call.subject.id}:{today.isoformat()}")


def insights_data(call: ToolCall, args: InsightsInput) -> ToolOutput:
    """Spending insights, tips and the health score (core/insights/views.py), from the insights consent's data."""
    from core.insights.views import build_insights

    view = build_insights(call.session, call.subject, call.purposes, args.month, call.now)
    return ToolOutput(view, f"insights:{call.subject.id}:{view['month']}")


def what_if_data(call: ToolCall, args: WhatIfInput) -> ToolOutput:
    """The cash-flow projection under the user's what-if, with its fixes, from the what-if consent's data."""
    from core.insights.views import build_what_if

    view = build_what_if(call.session, call.subject, call.purposes, args.salary_delay_days, args.skip, call.now)
    return ToolOutput(view, f"what-if:{call.subject.id}:{view['as_of']}:{args.salary_delay_days}")


def holdings_data(call: ToolCall, args: NetWorthInput) -> ToolOutput:
    """Net worth from the net-worth consent's balances and holdings (liabilities from the credit report)."""
    from core.insights.net_worth import build_net_worth

    view = build_net_worth(call.session, call.subject, call.purposes, call.now)
    return ToolOutput(view, f"net-worth:{call.subject.id}:{view['as_of']}")


TOOLS = [
    ToolSpec(
        "aa.fetch_fi_data",
        SERVER,
        "read",
        "actor",
        CashInput,
        cash_position,
        "The caller's own balances and upcoming bills.",
        consent_fi_types=("DEPOSIT",),
    ),
    ToolSpec(
        "aa.fetch_owner_fi_data",
        SERVER,
        "read",
        "owner",
        CashInput,
        cash_position,
        "The owner's balances and upcoming bills.",
        family_scope="view_accounts",
        consent_fi_types=("DEPOSIT",),
    ),
    ToolSpec(
        AFFORD_TOOL,
        SERVER,
        "read",
        "actor",
        AffordDataInput,
        afford_figures,
        "The caller's own income, spending, EMIs and savings for an affordability check.",
        consent_fi_types=("DEPOSIT",),
        consent_purposes=frozenset({AFFORD_PURPOSE}),
    ),
    ToolSpec(
        INSIGHTS_TOOL,
        SERVER,
        "read",
        "actor",
        InsightsInput,
        insights_data,
        "The caller's own spending insights, tips and financial health score for a month.",
        consent_fi_types=("DEPOSIT",),
        consent_purposes=frozenset({INSIGHTS_PURPOSE}),
        accepts_statement_imports=True,
    ),
    ToolSpec(
        WHAT_IF_TOOL,
        SERVER,
        "read",
        "actor",
        WhatIfInput,
        what_if_data,
        "The caller's own 30-day cash flow if the salary is late or bills are skipped, and the cheapest fixes.",
        consent_fi_types=("DEPOSIT",),
        consent_purposes=frozenset({WHAT_IF_PURPOSE}),
        accepts_statement_imports=True,
    ),
    ToolSpec(
        NET_WORTH_TOOL,
        SERVER,
        "read",
        "actor",
        NetWorthInput,
        holdings_data,
        "The caller's own bank balances and investments, and their net worth.",
        consent_fi_types=NET_WORTH_FI_TYPES,
        consent_purposes=frozenset({NET_WORTH_PURPOSE}),
    ),
]
