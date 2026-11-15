"""Saathi-internal tools over data Saathi already holds (fetched under Account Aggregator consents).

They go through the gateway like partner tools, so consent and family scopes are enforced the same way.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from pydantic import Field

from core.clock import IST
from core.gateway.tools import ToolCall, ToolInput, ToolOutput, ToolSpec
from core.signals.cashflow_forecast import expected_dates, is_emi_stream
from core.signals.context import load_finance

SERVER = "aa"
_NON_INCOME = frozenset({"transfer", "refund", "interest"})


class CashInput(ToolInput):
    window_days: int = Field(ge=1, le=60)


def cash_position(call: ToolCall, args: CashInput) -> ToolOutput:
    """Liquid balance and the recurring debits expected in the next `window_days` days, with evidence."""
    finance = load_finance(call.session, call.subject.id)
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
]
