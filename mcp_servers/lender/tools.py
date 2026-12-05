"""Mock lender (spec §8). Offers are synthetic sample terms, not a real lender's. The borrower is always the
caller (subject "actor"): a family member borrows in their own name, never the owner's."""

from __future__ import annotations

import secrets
from decimal import Decimal
from typing import Literal

from pydantic import Field

from core.gateway.tools import IntentTerms, ToolCall, ToolInput, ToolOutput, ToolSpec

SERVER = "lender"
PARTNER = "Demo Finance (synthetic)"

OFFERS = [
    {
        "offer_id": "SYN-GAP-3M",
        "kind": "exact_gap",
        "product": "Exact-gap plan",
        "annual_rate_pct": "14",
        "months": 3,
        "fee_pct": "1",
        "min_amount": "5000",
        "max_amount": "100000",
        "disbursal_days": 0,
        "disburse_to": "hospital",
    },
    {
        "offer_id": "SYN-PL-12M",
        "kind": "personal",
        "product": "Personal loan",
        "annual_rate_pct": "16",
        "months": 12,
        "fee_pct": "2",
        "min_amount": "50000",
        "max_amount": "500000",
        "disbursal_days": 1,
        "disburse_to": "customer",
    },
]


class OffersInput(ToolInput):
    amounts: list[Decimal] = Field(min_length=1, max_length=5)


class PlanInput(ToolInput):
    offer_id: str = Field(min_length=3, max_length=40)
    amount: Decimal = Field(gt=0, le=Decimal("10000000"))
    disburse_to: Literal["hospital", "customer"]


def get_offers(call: ToolCall, args: OffersInput) -> ToolOutput:
    fitting = [
        {**offer, "for_amount": str(amount)}
        for amount in args.amounts
        for offer in OFFERS
        if Decimal(offer["min_amount"]) <= amount <= Decimal(offer["max_amount"])  # type: ignore[arg-type]
    ]
    return ToolOutput(
        {"partner": PARTNER, "offers": fitting, "notice": "Sample terms (synthetic)."},
        "OFFERS-" + "-".join(str(a) for a in args.amounts),
    )


def create_plan(call: ToolCall, args: PlanInput) -> ToolOutput:
    reference = f"SYN-LOAN-{secrets.token_hex(4).upper()}"
    return ToolOutput(
        {
            "reference": reference,
            "status": "submitted",
            "offer_id": args.offer_id,
            "amount": str(args.amount),
            "disburse_to": args.disburse_to,
        },
        reference,
    )


TOOLS = [
    ToolSpec("lender.get_offers", SERVER, "read", "actor", OffersInput, get_offers, "Loan offers for amounts."),
    ToolSpec(
        "lender.create_plan",
        SERVER,
        "write",
        "actor",
        PlanInput,
        create_plan,
        "Open the approved loan in the caller's name.",
        intent=lambda a: IntentTerms("accept_loan", a.amount, a.disburse_to, a.offer_id),
    ),
]
