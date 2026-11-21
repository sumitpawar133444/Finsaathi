"""Family Circle (spec §6.3): invites, owner OTP acceptance, scopes with expiry, revocation.

Flow: a member (Rahul) asks to join the owner's (Baba's) circle -> a code goes to the owner's own phone -> the owner
accepts by entering it, or reads it out to the member on a call (assisted mode) -> scopes are stored with an expiry.
Revoking a member or a scope takes effect on the very next check: `scopes_for` reads the database every time.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.family.scopes import DEFAULT_ON_SCOPES, GRANTABLE_SCOPES, NEVER_GRANTABLE_SCOPES
from core.gateway.audit import append_audit
from core.identity import otp
from core.rules import load_rule_file
from core.security.lookups import phone_lookup
from db.models import FamilyCircle, FamilyMember, FamilyScope, User

INVITE_PURPOSE = "family_invite"


class FamilyError(Exception):
    """A request that cannot be honoured; `status` is the HTTP status to answer with."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class FamilyRules:
    invite_validity: timedelta
    scope_validity: timedelta


@lru_cache
def family_rules() -> FamilyRules:
    data = load_rule_file("family")
    return FamilyRules(
        invite_validity=timedelta(hours=int(data["invite_validity_hours"])),
        scope_validity=timedelta(days=int(data["scope_validity_days"])),
    )


def check_scopes(scopes: Iterable[str]) -> list[str]:
    wanted = list(dict.fromkeys(scopes))
    if any(scope in NEVER_GRANTABLE_SCOPES for scope in wanted):
        raise FamilyError("Moving the owner's money can never be delegated.", status=422)
    unknown = [scope for scope in wanted if scope not in GRANTABLE_SCOPES]
    if unknown:
        raise FamilyError(f"Unknown scopes: {', '.join(unknown)}.", status=422)
    return wanted


def _circle_for(session: Session, owner: User) -> FamilyCircle:
    circle = session.execute(select(FamilyCircle).where(FamilyCircle.owner_user_id == owner.id)).scalar_one_or_none()
    if circle is None:
        circle = FamilyCircle(id=uuid.uuid4(), owner_user_id=owner.id)
        session.add(circle)
        session.flush()
    return circle


def owner_of(session: Session, member: FamilyMember) -> User:
    circle = session.get(FamilyCircle, member.circle_id)
    owner = session.get(User, circle.owner_user_id) if circle else None
    if owner is None:
        raise FamilyError("Family Circle not found.", status=404)
    return owner


def request_to_join(
    session: Session,
    member: User,
    *,
    owner_phone: str,
    relation: str,
    owner_alias: str | None = None,
    scopes: Iterable[str] | None = None,
) -> tuple[FamilyMember, list[str]]:
    """The member asks to join the owner's circle. A code goes to the owner's phone."""
    wanted = check_scopes(scopes if scopes is not None else DEFAULT_ON_SCOPES)
    owner = session.execute(select(User).where(User.phone_lookup == phone_lookup(owner_phone))).scalar_one_or_none()
    if owner is None:
        raise FamilyError("That number is not on Saathi yet. Ask them to sign up first.", status=404)
    if owner.id == member.id:
        raise FamilyError("You cannot join your own Family Circle.", status=422)
    circle = _circle_for(session, owner)
    row = session.execute(
        select(FamilyMember).where(FamilyMember.circle_id == circle.id, FamilyMember.member_user_id == member.id)
    ).scalar_one_or_none()
    if row is not None and row.status == "active":
        raise FamilyError("You are already in this Family Circle.", status=409)
    if row is None:
        row = FamilyMember(
            id=uuid.uuid4(),
            circle_id=circle.id,
            member_user_id=member.id,
            relation=relation,
            owner_alias=owner_alias,
            status="invited",
        )
        session.add(row)
    else:  # a revoked or lapsed member asking again
        row.status, row.relation, row.owner_alias = "invited", relation, owner_alias
        session.execute(delete(FamilyScope).where(FamilyScope.member_id == row.id))
    row.updated_at = utcnow()
    session.flush()
    otp.issue(session, owner, purpose=INVITE_PURPOSE, subject_id=row.id)
    append_audit(
        session,
        action="family.invite_sent",
        actor_user_id=member.id,
        on_behalf_of_user_id=owner.id,
        payload={"member": row.id, "relation": relation, "requested_scopes": wanted},
    )
    return row, wanted


def accept_invite(
    session: Session, caller: User, member_id: uuid.UUID, code: str, scopes: Iterable[str] | None = None
) -> FamilyMember:
    """The owner accepts with the code sent to their phone, on their phone or read out to the member."""
    row = session.get(FamilyMember, member_id)
    if row is None:
        raise FamilyError("Invite not found.", status=404)
    owner = owner_of(session, row)
    if caller.id not in (owner.id, row.member_user_id):
        raise FamilyError("Invite not found.", status=404)
    if row.status != "invited":
        raise FamilyError(f"This invite is already {row.status}.", status=409)
    if row.updated_at + family_rules().invite_validity <= utcnow():
        raise FamilyError("This invite has expired. Send a new one.", status=410)
    granted = check_scopes(scopes if scopes is not None else DEFAULT_ON_SCOPES)
    otp.verify(session, purpose=INVITE_PURPOSE, subject_id=row.id, code=code)
    now = utcnow()
    row.status = "active"
    expires = now + family_rules().scope_validity
    for scope in granted:
        session.add(FamilyScope(member_id=row.id, scope=scope, granted_at=now, expires_at=expires))
    session.flush()
    append_audit(
        session,
        action="family.invite_accepted",
        actor_user_id=caller.id,
        on_behalf_of_user_id=owner.id,
        payload={"member": row.id, "scopes": granted, "assisted": caller.id != owner.id},
    )
    return row


def set_scopes(
    session: Session, owner: User, member_id: uuid.UUID, changes: dict[str, bool], expires_at: datetime | None = None
) -> FamilyMember:
    row = _owned_member(session, owner, member_id)
    check_scopes(changes)
    if row.status != "active":
        raise FamilyError(f"This member is {row.status}.", status=409)
    now = utcnow()
    for scope, on in changes.items():
        session.execute(delete(FamilyScope).where(FamilyScope.member_id == row.id, FamilyScope.scope == scope))
        if on:
            session.add(
                FamilyScope(
                    member_id=row.id,
                    scope=scope,
                    granted_at=now,
                    expires_at=expires_at or now + family_rules().scope_validity,
                )
            )
    session.flush()
    append_audit(
        session,
        action="family.scopes_changed",
        actor_user_id=owner.id,
        payload={"member": row.id, "changes": changes, "expires_at": expires_at},
    )
    return row


def remove_member(session: Session, caller: User, member_id: uuid.UUID) -> FamilyMember:
    """The owner removes a member, or a member leaves. Effective immediately."""
    row = session.get(FamilyMember, member_id)
    if row is None:
        raise FamilyError("Member not found.", status=404)
    owner = owner_of(session, row)
    if caller.id not in (owner.id, row.member_user_id):
        raise FamilyError("Member not found.", status=404)
    row.status = "revoked"
    session.execute(delete(FamilyScope).where(FamilyScope.member_id == row.id))
    session.flush()
    append_audit(
        session,
        action="family.member_removed",
        actor_user_id=caller.id,
        on_behalf_of_user_id=owner.id,
        payload={"member": row.id},
    )
    return row


def _owned_member(session: Session, owner: User, member_id: uuid.UUID) -> FamilyMember:
    row = session.get(FamilyMember, member_id)
    if row is None or owner_of(session, row).id != owner.id:
        raise FamilyError("Only the owner can change a member's scopes.", status=403)
    return row


def membership(session: Session, member_user_id: uuid.UUID, owner_user_id: uuid.UUID) -> FamilyMember | None:
    return session.execute(
        select(FamilyMember)
        .join(FamilyCircle, FamilyCircle.id == FamilyMember.circle_id)
        .where(FamilyCircle.owner_user_id == owner_user_id, FamilyMember.member_user_id == member_user_id)
    ).scalar_one_or_none()


def scopes_for(
    session: Session, member_user_id: uuid.UUID, owner_user_id: uuid.UUID, now: datetime | None = None
) -> set[str]:
    """The unexpired scopes an active member holds over the owner. Empty if not an active member."""
    row = membership(session, member_user_id, owner_user_id)
    if row is None or row.status != "active":
        return set()
    moment = now or utcnow()
    return set(
        session.execute(
            select(FamilyScope.scope).where(
                FamilyScope.member_id == row.id, or_(FamilyScope.expires_at.is_(None), FamilyScope.expires_at > moment)
            )
        ).scalars()
    )


def describe_member(session: Session, row: FamilyMember) -> dict[str, Any]:
    member = session.get(User, row.member_user_id)
    scopes = session.execute(select(FamilyScope).where(FamilyScope.member_id == row.id)).scalars().all()
    return {
        "id": row.id,
        "user_id": row.member_user_id,
        "name": member.name if member else None,
        "relation": row.relation,
        "owner_alias": row.owner_alias,
        "status": row.status,
        "scopes": [{"scope": s.scope, "granted_at": s.granted_at, "expires_at": s.expires_at} for s in scopes],
    }


def actor_label(session: Session, actor_id: uuid.UUID, owner_id: uuid.UUID) -> str:
    """How the owner's timeline names a member: "Rahul (son)"."""
    actor = session.get(User, actor_id)
    first = actor.name.split()[0] if actor else "Someone"
    row = membership(session, actor_id, owner_id)
    return f"{first} ({row.relation})" if row else first
