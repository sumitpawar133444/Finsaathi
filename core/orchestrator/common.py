"""Pieces every journey shares: who-is-who wording, timeline events, evidence-bearing facts, the up-front Family
Circle check, and approvals."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.family.service import membership, scopes_for
from core.gateway.audit import append_audit
from core.gateway.gateway import GatewayDenied
from core.gateway.tools import ToolEvidence
from core.orchestrator.playbooks import Playbook
from core.security.canonical import canonical_json
from core.security.encryption import blind_index
from db.models import Approval, Case, CaseFact, CaseOption, TimelineEvent, User


def owner_name(session: Session, viewer_id: uuid.UUID, owner: User) -> str:
    """How `viewer` refers to the owner: "Baba" (their alias), their first name, or "you"."""
    if viewer_id == owner.id:
        return "you"
    row = membership(session, viewer_id, owner.id)
    return row.owner_alias if row and row.owner_alias else owner.name.split()[0]


def add_timeline(session: Session, case: Case, kind: str, title: str, detail: str | None = None) -> None:
    session.add(TimelineEvent(case_id=case.id, type=kind, title=title, detail=detail, at=utcnow()))


def require_family_scopes(session: Session, actor: User, owner: User, playbook: Playbook) -> None:
    held = scopes_for(session, actor.id, owner.id)
    missing = [scope for scope in playbook.family_scopes_required if scope not in held]
    if missing:
        entry: dict[str, Any] = {
            "action": "gateway.deny",
            "actor_user_id": actor.id,
            "on_behalf_of_user_id": owner.id,
            "payload": {"code": "family_scope", "playbook": playbook.playbook, "missing": missing},
        }
        append_audit(session, **entry)
        raise GatewayDenied("family_scope", f"You need {', '.join(missing)} permission from the owner for this.", entry)


def record_fact(
    session: Session,
    case: Case,
    key: str,
    value: dict[str, Any],
    evidence: ToolEvidence,
    confidence: str = "1",
    *,
    supersedes: bool = False,
) -> CaseFact:
    """Add a fact. With `supersedes`, earlier facts under the same key stay as the record but point at this one
    (`superseded_by`), so "the current figure" never depends on timestamps, which tie under a frozen fixture clock."""
    earlier = (
        session.execute(select(CaseFact).where(CaseFact.case_id == case.id, CaseFact.key == key)).scalars().all()
        if supersedes
        else []
    )
    fact = CaseFact(
        id=uuid.uuid4(),
        case_id=case.id,
        key=key,
        value=value,
        source=evidence.source,
        source_ref=evidence.source_ref,
        observed_at=evidence.observed_at,
        confidence=Decimal(confidence),
    )
    session.add(fact)
    for old in earlier:
        if "superseded_by" not in old.value:
            old.value = {**old.value, "superseded_by": str(fact.id)}
    session.flush()
    return fact


def record_approval(
    session: Session, case: Case, option: CaseOption, actor: User, method: str, now: datetime | None = None
) -> Approval:
    at = now or utcnow()
    approval = Approval(
        id=uuid.uuid4(),
        case_id=case.id,
        option_id=option.id,
        approved_by_user_id=actor.id,
        method=method,
        approved_at=at,
        signature=blind_index(
            canonical_json({"case": case.id, "option": option.id, "by": actor.id, "method": method, "at": at}),
            context="approval",
        ),
    )
    session.add(approval)
    session.flush()
    return approval
