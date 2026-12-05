"""Mock Paytm payments (spec §8). Exposed to playbooks as `paytm.*`.

`paytm.create_link` takes money from the caller. `paytm.debit_owner_account` takes money from the person a case
is about; it needs `move_owner_money`, which is never grantable, so only the owner themself can ever use it.
`paytm.fetch_order_list` reports the caller's recent payments, including the fixture's failed ₹20,000 hospital
payment and, from 1:12 AM on 26 Dec, the fixture's scam payments, once the fixture clock reaches them.
"""

from __future__ import annotations

import secrets
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import Field

from core.clock import IST
from core.fixtures.rahul_scenario import load_scenario
from core.gateway.tools import IntentTerms, ToolCall, ToolInput, ToolOutput, ToolSpec
from mcp_servers.fixture import person_key

SERVER = "payments"

# txn_ref -> {"status": ..., "reversed_on": ...}: what Paytm would later report (test and demo hook).
_STATUS: dict[str, dict[str, Any]] = {}


class LinkInput(ToolInput):
    amount: Decimal = Field(gt=0, le=Decimal("10000000"))
    payee: Literal["hospital"]
    purpose: str = Field(min_length=3, max_length=120)


class OrdersInput(ToolInput):
    since: date


class NoInput(ToolInput):
    pass


class DisputeInput(ToolInput):
    txn_ref: str = Field(min_length=6, max_length=80)
    amount: Decimal = Field(gt=0, le=Decimal("10000000"))
    txn_date: date
    compensation_claimed: Decimal = Field(ge=0, le=Decimal("1000000"))
    reason: Literal["debited_not_confirmed", "debited_not_credited"]


def create_link(call: ToolCall, args: LinkInput) -> ToolOutput:
    reference = f"SYN-PLINK-{secrets.token_hex(4).upper()}"
    return ToolOutput(
        {
            "reference": reference,
            "link": f"https://paytm.me/saathi-demo/{reference.lower()}",
            "amount": str(args.amount),
            "status": "created",
            "synthetic": True,
        },
        reference,
    )


def debit_owner_account(call: ToolCall, args: LinkInput) -> ToolOutput:
    reference = f"SYN-DEBIT-{secrets.token_hex(4).upper()}"
    return ToolOutput({"reference": reference, "amount": str(args.amount), "status": "submitted"}, reference)


def _account_owner(account_key: str) -> tuple[str | None, str | None]:
    account = next((a for a in load_scenario().accounts if a.key == account_key), None)
    return (account.user, account.masked_number) if account else (None, None)


def fetch_order_list(call: ToolCall, args: OrdersInput) -> ToolOutput:
    scenario = load_scenario()
    failed = scenario.later["failed_payment"]
    key = person_key(call.subject.phone)
    owner_of_account, _ = _account_owner(failed["account"])
    today = call.now.astimezone(IST).date()
    when = date.fromisoformat(failed["txn_date"])
    orders = []
    if key and key == owner_of_account and args.since <= when <= today:
        state = _STATUS.get(failed["txn_ref"], {"status": failed["status"]})
        orders.append(
            {
                "txn_ref": failed["txn_ref"],
                "amount": failed["amount"],
                "txn_date": failed["txn_date"],
                "mode": "UPI",
                "payee": failed["payee"],
                "payee_type": "merchant",
                **state,
            }
        )
    scam = scenario.later["scam"]
    scam_owner, masked = _account_owner(scam["account"])
    for payment in scam["payments"] if key and key == scam_owner else []:
        at = datetime.fromisoformat(payment["txn_at"])
        if args.since <= at.astimezone(IST).date() and at <= call.now:
            orders.append(
                {
                    "txn_ref": payment["txn_ref"],
                    "amount": payment["amount"],
                    "txn_date": at.astimezone(IST).date().isoformat(),
                    "txn_at": payment["txn_at"],
                    "mode": "UPI",
                    "payee": payment["payee"],
                    "payee_type": payment["payee_type"],
                    "from_account": masked,
                    "status": payment["status"],
                }
            )
    return ToolOutput({"orders": orders, "synthetic": True}, f"orders:{args.since.isoformat()}..{today.isoformat()}")


def fetch_collect_requests(call: ToolCall, _: NoInput) -> ToolOutput:
    """Pending UPI collect requests addressed to the caller.

    TODO(verify): this is not in the Paytm Payments MCP tool list (create_link, fetch_link, fetch_transaction,
    fetch_order_list, fetch_refund_list). It stays mock-only until a partner source for pending collect requests is
    confirmed in official documentation.
    """
    scam = load_scenario().later["scam"]
    owner, _masked = _account_owner(scam["account"])
    requests = [
        request
        for request in scam["collect_requests"]
        if person_key(call.subject.phone) == owner and datetime.fromisoformat(request["at"]) <= call.now
    ]
    return ToolOutput({"requests": requests, "synthetic": True}, f"collect:{call.now.astimezone(IST).date()}")


def raise_dispute(call: ToolCall, args: DisputeInput) -> ToolOutput:
    reference = f"SYN-DSP-{secrets.token_hex(4).upper()}"
    return ToolOutput(
        {
            "reference": reference,
            "status": "submitted",
            "txn_ref": args.txn_ref,
            "compensation_claimed": str(args.compensation_claimed),
        },
        reference,
    )


def set_order_status(txn_ref: str, status: str, reversed_on: date | None = None) -> None:
    """Test and demo hook: Paytm later reports the payment as reversed (or anything else)."""
    _STATUS[txn_ref] = {"status": status, **({"reversed_on": reversed_on.isoformat()} if reversed_on else {})}


def reset() -> None:
    _STATUS.clear()


TOOLS = [
    ToolSpec(
        "paytm.create_link",
        SERVER,
        "write",
        "actor",
        LinkInput,
        create_link,
        "A payment link for the caller to pay their share straight to the payee.",
        intent=lambda a: IntentTerms("send_payment_link", a.amount, a.payee),
    ),
    ToolSpec(
        "paytm.debit_owner_account",
        SERVER,
        "write",
        "owner",
        LinkInput,
        debit_owner_account,
        "Pay from the case owner's own account.",
        family_scope="move_owner_money",
        intent=lambda a: IntentTerms("pay_from_owner_account", a.amount, a.payee),
    ),
    ToolSpec(
        "paytm.fetch_order_list",
        SERVER,
        "read",
        "actor",
        OrdersInput,
        fetch_order_list,
        "The caller's recent payments and their status.",
    ),
    ToolSpec(
        "paytm.fetch_collect_requests",
        SERVER,
        "read",
        "actor",
        NoInput,
        fetch_collect_requests,
        "Pending UPI collect requests addressed to the caller (mock only, see TODO(verify)).",
    ),
    ToolSpec(
        "paytm.raise_dispute",
        SERVER,
        "write",
        "actor",
        DisputeInput,
        raise_dispute,
        "Raise a dispute for a failed payment, with the RBI compensation owed.",
        intent=lambda a: IntentTerms("raise_dispute", a.amount, "your payment provider", a.txn_ref),
    ),
]
