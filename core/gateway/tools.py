"""Tool contracts for the gateway. Partners (mcp_servers/*) and Saathi-internal tools register `ToolSpec`s.

`subject` says whose data or money a tool touches:
- "owner": the person the case is about (Baba, when Rahul acts for him). A member needs `family_scope` over the owner.
- "actor": the caller's own (Rahul's bank data, Rahul's loan). No family scope is involved.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from db.models import Case, User


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


@dataclass(frozen=True)
class ToolCall:
    """What a tool handler sees: the subject (whose data), never more than it needs."""

    session: Session
    subject: User
    actor: User
    case: Case | None
    now: datetime
    request_id: str
    # The consent purposes this call may use (spec §11): consent-bound tools read only data fetched for them.
    purposes: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ToolOutput:
    data: dict[str, Any]
    # The partner's own reference for what it returned (document id, pre-auth id, offer id...).
    ref: str


Handler = Callable[[ToolCall, Any], ToolOutput]

ApprovalAction = Literal[
    "file_claim",
    "submit_preauth",
    "accept_loan",
    "send_payment_link",
    "pay_from_owner_account",
    "raise_dispute",
    "file_grievance",
    "block_channels",
]


@dataclass(frozen=True)
class IntentTerms:
    """What a write tool's arguments commit to, as an approval intent states it (plan §5 step 1)."""

    action: ApprovalAction
    amount: Decimal | None
    counterparty: str
    account_or_policy_ref: str | None = None


@dataclass(frozen=True)
class ToolSpec:
    name: str
    server: str
    kind: Literal["read", "write"]
    subject: Literal["owner", "actor"]
    input_model: type[ToolInput]
    handler: Handler
    description: str
    # Needed by a Family Circle member when subject is "owner". None only for subject "actor".
    family_scope: str | None = None
    # FI types the subject must have an ACTIVE Account Aggregator consent for.
    consent_fi_types: tuple[str, ...] = ()
    # When set, the only consent purposes the tool may be used for, whatever else the caller's context allows.
    consent_purposes: frozenset[str] = frozenset()
    # The tool can also work from the subject's own statement uploads (C1) when their statement_import consent lists
    # the purpose, without an AA consent. It never widens an AA consent.
    accepts_statement_imports: bool = False
    # Write tools only: the approval intent its arguments commit to. The gateway runs a write only with an approval
    # token for an intent with exactly these terms and arguments.
    intent: Callable[[Any], IntentTerms] | None = None

    def __post_init__(self) -> None:
        if self.subject == "owner" and self.family_scope is None:
            raise ValueError(f"{self.name}: tools on the owner's data must name the family scope they need")
        if self.kind == "write" and self.intent is None:
            raise ValueError(f"{self.name}: write tools must say what an approval of them commits to (intent)")

    @property
    def moves_owner_money(self) -> bool:
        """Money out of the case owner's own account: only the owner can approve it, on their own device."""
        return self.subject == "owner" and self.family_scope == "move_owner_money"


@dataclass(frozen=True)
class ToolEvidence:
    source: str
    source_ref: str
    observed_at: datetime

    def as_dict(self) -> dict[str, Any]:
        return {"source": self.source, "source_ref": self.source_ref, "observed_at": self.observed_at.isoformat()}


@dataclass(frozen=True)
class ToolResult:
    tool: str
    data: dict[str, Any]
    evidence: ToolEvidence
    action_id: uuid.UUID | None = None
    replayed: bool = False
