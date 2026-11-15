"""Sign-in lockout (design system §8): after `max_wrong_codes` wrong codes in a row a number is locked for
`lockout_minutes`. The lock is an audit entry, so it is permanent evidence and survives restarts; asking for a new
code neither resets the count (wrong attempts carry over) nor lifts the lock.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.gateway.audit import append_audit
from core.rules import load_rule_file
from db.models import AuditLog, OtpChallenge, User

PURPOSE = "sign_in"
LOCKED_ACTION = "auth.sign_in_locked"


@dataclass(frozen=True)
class SignInRules:
    max_wrong_codes: int
    lockout: timedelta
    resend_after_seconds: int


@lru_cache
def sign_in_rules() -> SignInRules:
    data = load_rule_file("auth")["sign_in"]
    return SignInRules(
        max_wrong_codes=int(data["max_wrong_codes"]),
        lockout=timedelta(minutes=int(data["lockout_minutes"])),
        resend_after_seconds=int(data["resend_after_seconds"]),
    )


def locked_for(session: Session, user: User) -> int:
    """Seconds until `user` may try signing in again; 0 when not locked."""
    since = utcnow() - sign_in_rules().lockout
    locked_at = session.execute(
        select(AuditLog.created_at)
        .where(AuditLog.action == LOCKED_ACTION, AuditLog.actor_user_id == user.id, AuditLog.created_at > since)
        .order_by(AuditLog.seq.desc())
        .limit(1)
    ).scalar_one_or_none()
    if locked_at is None:
        return 0
    return max(1, math.ceil((locked_at - since).total_seconds()))


def lock(session: Session, user: User) -> int:
    """Lock `user`'s sign-in, close their open code, and return the lockout in seconds."""
    now = utcnow()
    for challenge in session.execute(
        select(OtpChallenge).where(
            OtpChallenge.purpose == PURPOSE, OtpChallenge.subject_id == user.id, OtpChallenge.consumed_at.is_(None)
        )
    ).scalars():
        challenge.consumed_at = now
    seconds = int(sign_in_rules().lockout.total_seconds())
    append_audit(session, action=LOCKED_ACTION, actor_user_id=user.id, payload={"lockout_seconds": seconds})
    return seconds
