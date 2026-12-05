"""Mock insurer (spec §8), same tool names as the production contract. Synthetic data only."""

from __future__ import annotations

import secrets
from decimal import Decimal

from pydantic import Field

from core.gateway.tools import IntentTerms, ToolCall, ToolInput, ToolOutput, ToolSpec
from mcp_servers.fixture import hospital_case_for, policy_of

SERVER = "insurer"


class NoInput(ToolInput):
    pass


class CoverageInput(ToolInput):
    estimate: Decimal = Field(gt=0, le=Decimal("10000000"))


class CashlessInput(ToolInput):
    hospital: str = Field(min_length=2, max_length=160)
    amount: Decimal = Field(gt=0, le=Decimal("10000000"))
    preauth_ref: str = Field(min_length=3, max_length=80)


def get_policy(call: ToolCall, _: NoInput) -> ToolOutput:
    policy = policy_of(call.subject.phone)
    if policy is None:
        return ToolOutput({"found": False}, "no-policy")
    return ToolOutput(
        {
            "found": True,
            "insurer": policy.insurer,
            "policy_number_masked": policy.policy_number_masked,
            "sum_insured": str(policy.sum_insured),
            "room_rent_cap_type": policy.room_rent_cap_type,
            "room_rent_cap_value": str(policy.room_rent_cap_value) if policy.room_rent_cap_value else None,
            "copay_pct": str(policy.copay_pct),
            "renewal_date": policy.renewal_date.isoformat() if policy.renewal_date else None,
            "clauses": [{"ref": c.clause_ref, "text": c.text} for c in policy.clauses],
        },
        f"POLICY-{policy.policy_number_masked}",
    )


def get_coverage(call: ToolCall, args: CoverageInput) -> ToolOutput:
    """The insurer's cashless pre-authorisation decision for the current admission."""
    case = hospital_case_for(call.subject.phone)
    policy = policy_of(call.subject.phone)
    if case is None or policy is None:
        return ToolOutput({"preauth_status": "not_found", "approved_amount": "0"}, "no-preauth")
    approved = min(Decimal(case["cashless_approved"]), args.estimate)
    return ToolOutput(
        {
            "preauth_status": "approved",
            "approved_amount": str(approved),
            "hospital": case["hospital"],
            "preauth_ref": "SYN-PREAUTH-2026-0001",
            "note": "Insurer's cashless pre-authorisation (synthetic).",
        },
        "SYN-PREAUTH-2026-0001",
    )


def submit_cashless_request(call: ToolCall, args: CashlessInput) -> ToolOutput:
    reference = f"SYN-CASHLESS-{secrets.token_hex(4).upper()}"
    return ToolOutput({"reference": reference, "status": "submitted", "amount": str(args.amount)}, reference)


TOOLS = [
    ToolSpec(
        "insurer.get_policy",
        SERVER,
        "read",
        "owner",
        NoInput,
        get_policy,
        "The owner's health policy: sum insured, limits and clauses.",
        family_scope="view_policy",
    ),
    ToolSpec(
        "insurer.get_coverage",
        SERVER,
        "read",
        "owner",
        CoverageInput,
        get_coverage,
        "The insurer's cashless pre-authorisation for the current admission.",
        family_scope="view_policy",
    ),
    ToolSpec(
        "insurer.submit_cashless_request",
        SERVER,
        "write",
        "owner",
        CashlessInput,
        submit_cashless_request,
        "Submit the cashless request to the insurer.",
        family_scope="raise_claim",
        intent=lambda a: IntentTerms("file_claim", a.amount, a.hospital, a.preauth_ref),
    ),
]
