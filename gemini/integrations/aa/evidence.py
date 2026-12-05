"""Bank evidence for the agents: balances and bills due, from data fetched under an Account Aggregator consent.

Calls go through the 2.0 API's tool gateway (core/gateway), so the same rules hold as for every other tool: an
active consent given for Money SOS, the owner's `view_accounts` permission for a family member's accounts, and an
audit entry for every allow and deny. Every figure carries its source, source_ref and observed_at (AGENTS rule 2).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.gateway.gateway import CallContext, GatewayDenied, record_denial
from core.gateway.registry import default_gateway
from db.models import FamilyCircle, FamilyMember, User
from db.session import get_session_factory

OWN_TOOL = "aa.fetch_fi_data"
OWNER_TOOL = "aa.fetch_owner_fi_data"
# The playbook name the consent templates list in `used_by` (config/rules/aa_consents.yaml).
MONEY_SOS_PURPOSE = "money_sos"

_GUIDANCE = {
    "consent_required": (
        "No active bank consent covers this. Ask them to link their bank in the Saathi app (Consents); "
        "do not guess any balance."
    ),
    "family_scope": "They do not have permission to see this person's accounts. That person can grant it in Family.",
}


def _result(status: str, message: str, **data: Any) -> dict[str, Any]:
    return {"status": status, "retryable": False, "message": message, **data}


def _people(session: Session, actor_id: uuid.UUID) -> list[tuple[uuid.UUID, str]]:
    """The owners whose family circle the actor belongs to, with what the actor calls each of them."""
    rows = session.execute(
        select(FamilyCircle.owner_user_id, FamilyMember.owner_alias, User.name)
        .join(FamilyMember, FamilyMember.circle_id == FamilyCircle.id)
        .join(User, User.id == FamilyCircle.owner_user_id)
        .where(FamilyMember.member_user_id == actor_id, FamilyMember.status == "active")
    ).all()
    return [(owner_id, alias or (name or "").split(" ")[0]) for owner_id, alias, name in rows]


def bank_position(user_id: str, *, person: str | None = None, window_days: int = 14) -> dict[str, Any]:
    """The liquid balance, each account's balance and the bills due in the next `window_days` days.

    `person` is how the user calls a family member ("Baba"); None for the user's own accounts.
    """
    with get_session_factory()() as session:
        actor = session.get(User, uuid.UUID(user_id))
        if actor is None:
            return _result("not_signed_in", "The caller is not a known Saathi user.")
        owner_id: uuid.UUID | None = None
        if person:
            people = _people(session, actor.id)
            matches = [owner for owner, label in people if label.casefold() == person.strip().casefold()]
            if len(matches) != 1:
                return _result(
                    "unknown_person",
                    "Ask which family member they mean.",
                    people=[label for _, label in people],
                )
            owner_id = matches[0]
        context = CallContext(
            session=session,
            actor=actor,
            case=None,
            allowed_tools=frozenset({OWN_TOOL, OWNER_TOOL}),
            acting_for_user_id=owner_id,
            purposes=frozenset({MONEY_SOS_PURPOSE}),
        )
        try:
            result = default_gateway().invoke(
                OWNER_TOOL if owner_id else OWN_TOOL, {"window_days": window_days}, context
            )
        except GatewayDenied as denied:
            record_denial(session, denied)
            return _result(denied.code, _GUIDANCE.get(denied.code, str(denied)))
        session.commit()
        data = dict(result.data)
        # Spoken dates come from here: left to work out a weekday from 2026-12-05, a model said "Friday".
        data["obligations"] = [{**item, "due": _spoken_date(item["date"])} for item in data.get("obligations", [])]
        return _result(
            "ok",
            "Read these figures out exactly as given, with where they come from. Never add them up or change them. "
            "Say each bill's date as its `due` text; never work out a weekday yourself.",
            **data,
            evidence=result.evidence.as_dict(),
        )


def _spoken_date(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day:%A} {day.day} {day:%B %Y}"
