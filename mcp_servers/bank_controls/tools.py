"""Mock bank card and UPI controls (spec §6.6 Scam SOS step 1: "call the partner API if one exists").

A bank either confirms a block with its own reference, or says it cannot do it. Which synthetic banks offer the API
is in the fixture (`later.bank_controls`): Demo Savings Bank confirms; Demo Salary Bank has no API. Saathi must only
say "blocked" when this returns status "blocked" with a reference.

TODO(verify): no real partner API is connected. A real adapter needs a bank's official card/UPI controls API and its
documented statuses; until then this mock defines the contract.
"""

from __future__ import annotations

import secrets
from typing import Any, Literal

from pydantic import Field

from core.fixtures.rahul_scenario import load_scenario
from core.gateway.tools import IntentTerms, ToolCall, ToolInput, ToolOutput, ToolSpec

SERVER = "bank_controls"


class BlockInput(ToolInput):
    fip_id: str = Field(min_length=3, max_length=80)
    masked_number: str = Field(min_length=4, max_length=40)
    channels: tuple[Literal["upi", "card"], ...] = Field(min_length=1, max_length=2)


def block_channels(call: ToolCall, args: BlockInput) -> ToolOutput:
    supported = set(load_scenario().later["bank_controls"].get(args.fip_id, []))
    results: list[dict[str, Any]] = []
    for channel in args.channels:
        if channel in supported:
            results.append(
                {"channel": channel, "status": "blocked", "reference": f"SYN-BLK-{secrets.token_hex(4).upper()}"}
            )
        else:
            results.append({"channel": channel, "status": "not_supported", "reference": None})
    refs = [r["reference"] for r in results if r["reference"]]
    return ToolOutput(
        {"fip_id": args.fip_id, "masked_number": args.masked_number, "results": results, "synthetic": True},
        ",".join(str(ref) for ref in refs) or f"no-api:{args.fip_id}",
    )


TOOLS = [
    ToolSpec(
        "bank.block_channels",
        SERVER,
        "write",
        "actor",
        BlockInput,
        block_channels,
        "Ask the caller's bank to block UPI and/or cards on one of their accounts.",
        intent=lambda a: IntentTerms("block_channels", None, a.fip_id, a.masked_number),
    ),
]
