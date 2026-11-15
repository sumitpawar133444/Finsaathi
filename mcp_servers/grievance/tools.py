"""Mock grievance server (spec §8, NEW): files insurer grievances and describes the escalation path.

Bima Bharosa and the Insurance Ombudsman are filed by the user on the official portals; this server only returns
those links (Saathi never files with a regulator on someone's behalf). Synthetic data only.
"""

from __future__ import annotations

import secrets
from decimal import Decimal
from typing import Any

from pydantic import Field

from core.gateway.tools import ToolCall, ToolInput, ToolOutput, ToolSpec
from core.rules import load_rule_file

SERVER = "grievance"

# reference -> status, for get_grievance_status (in-memory, like the other mocks)
_FILED: dict[str, dict[str, Any]] = {}


class GrievanceInput(ToolInput):
    claim_number: str = Field(min_length=3, max_length=60)
    insurer: str = Field(min_length=2, max_length=160)
    disputed_amount: Decimal = Field(gt=0, le=Decimal("10000000"))
    letter: str = Field(min_length=50, max_length=20000)


class StatusInput(ToolInput):
    reference: str = Field(min_length=3, max_length=60)


class StageInput(ToolInput):
    stage: str = Field(pattern=r"^(insurer|bima_bharosa|ombudsman)$")


def submit_insurer_grievance(call: ToolCall, args: GrievanceInput) -> ToolOutput:
    reference = f"SYN-GRV-{secrets.token_hex(4).upper()}"
    _FILED[reference] = {"status": "acknowledged", "claim_number": args.claim_number, "filed_at": call.now.isoformat()}
    return ToolOutput({"reference": reference, "status": "acknowledged", "forum": "insurer"}, reference)


def get_grievance_status(call: ToolCall, args: StatusInput) -> ToolOutput:
    filed = _FILED.get(args.reference)
    return ToolOutput({"reference": args.reference, "status": filed["status"] if filed else "unknown"}, args.reference)


def get_escalation_options(call: ToolCall, args: StageInput) -> ToolOutput:
    stage = load_rule_file("grievance")["stages"][args.stage]
    return ToolOutput(
        {
            "stage": args.stage,
            "title": stage["title"],
            "portal": stage.get("portal"),
            "helpline": stage.get("helpline"),
        },
        f"escalation:{args.stage}",
    )


def set_status(reference: str, status: str) -> None:
    """Test and demo hook: what the insurer would report later."""
    _FILED.setdefault(reference, {})["status"] = status


TOOLS = [
    ToolSpec(
        "grievance.submit_insurer_grievance",
        SERVER,
        "write",
        "owner",
        GrievanceInput,
        submit_insurer_grievance,
        "File the appeal with the insurer's Grievance Redressal Officer.",
        family_scope="raise_claim",
    ),
    ToolSpec(
        "grievance.get_grievance_status",
        SERVER,
        "read",
        "owner",
        StatusInput,
        get_grievance_status,
        "Status of a filed grievance.",
        family_scope="track_case",
    ),
    ToolSpec(
        "grievance.get_escalation_options",
        SERVER,
        "read",
        "actor",
        StageInput,
        get_escalation_options,
        "Where and how to escalate at a given stage.",
    ),
]
