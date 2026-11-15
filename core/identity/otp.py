"""One-time codes sent to a user's own phone (Family Circle acceptance now; sign-in and approvals later).

Only an HMAC of each code is stored, bound to its challenge id. Outside production the code is always 123456
(spec §9: "mock OTP 123456 in dev only") and nothing is sent; production needs a real `OtpSender` (SMS gateway),
which is not built yet, so issuing a code there fails loudly instead of pretending.
"""

from __future__ import annotations

import hmac
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from typing import Literal, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.config import get_settings
from core.rules import load_rule_file
from core.security.encryption import blind_index
from db.models import OtpChallenge, User

logger = logging.getLogger(__name__)

DEV_OTP = "123456"


OtpReason = Literal["wrong", "expired", "used_up", "missing", "unavailable"]


class OtpError(Exception):
    """Wrong, expired, used-up or unknown code. The message is safe to show the user; `reason` is for clients."""

    def __init__(self, message: str, *, reason: OtpReason, attempts_left: int | None = None) -> None:
        super().__init__(message)
        self.reason: OtpReason = reason
        self.attempts_left = attempts_left


class OtpSender(Protocol):
    def send(self, phone: str, code: str, purpose: str) -> None: ...


class DevOtpSender:
    """Sends nothing: in dev the code is the fixed DEV_OTP."""

    def send(self, phone: str, code: str, purpose: str) -> None:
        logger.info("dev OTP for %s (%s): not sent; use %s", purpose, phone[-4:].rjust(len(phone), "*"), DEV_OTP)


@dataclass(frozen=True)
class OtpRules:
    validity: timedelta
    max_attempts: int


@lru_cache
def otp_rules() -> OtpRules:
    data = load_rule_file("family")["otp"]
    return OtpRules(validity=timedelta(minutes=int(data["validity_minutes"])), max_attempts=int(data["max_attempts"]))


def _sender() -> OtpSender:
    if get_settings().is_production:
        # TODO: plug in the SMS gateway (provider not chosen yet) behind OtpSender.
        raise OtpError("One-time codes cannot be sent yet.", reason="unavailable")
    return DevOtpSender()


def _code() -> str:
    return DEV_OTP if not get_settings().is_production else f"{secrets.randbelow(1_000_000):06d}"


def _hash(challenge_id: uuid.UUID, code: str) -> str:
    return blind_index(code.strip(), context=f"otp:{challenge_id}")


def issue(
    session: Session,
    user: User,
    *,
    purpose: str,
    subject_id: uuid.UUID,
    sender: OtpSender | None = None,
    carry_attempts: bool = False,
) -> OtpChallenge:
    """Create a challenge for `user` and send the code to their phone. Earlier open challenges for the same
    purpose and subject stop working. With `carry_attempts`, wrong attempts on a still-valid earlier code carry over
    to the new one, so asking for another code does not reset the limit."""
    now = utcnow()
    carried = 0
    for old in session.execute(
        select(OtpChallenge).where(
            OtpChallenge.purpose == purpose, OtpChallenge.subject_id == subject_id, OtpChallenge.consumed_at.is_(None)
        )
    ).scalars():
        # An open challenge has never been answered correctly, so all of its attempts were wrong.
        if carry_attempts and old.expires_at > now:
            carried = max(carried, old.attempts)
        old.consumed_at = now
    challenge_id = uuid.uuid4()
    code = _code()
    challenge = OtpChallenge(
        id=challenge_id,
        user_id=user.id,
        purpose=purpose,
        subject_id=subject_id,
        code_hash=_hash(challenge_id, code),
        expires_at=now + otp_rules().validity,
        attempts=carried,
    )
    session.add(challenge)
    session.flush()
    (sender or _sender()).send(user.phone, code, purpose)
    return challenge


def verify(
    session: Session, *, purpose: str, subject_id: uuid.UUID, code: str, max_attempts: int | None = None
) -> OtpChallenge:
    """Check and consume the open challenge for this purpose and subject. `max_attempts` overrides the default limit.

    Commit the session even when this raises, so failed attempts count towards the limit.
    """
    limit = otp_rules().max_attempts if max_attempts is None else max_attempts
    challenge = session.execute(
        select(OtpChallenge)
        .where(
            OtpChallenge.purpose == purpose, OtpChallenge.subject_id == subject_id, OtpChallenge.consumed_at.is_(None)
        )
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    now = utcnow()
    if challenge is None:
        raise OtpError("No code is waiting for this request. Ask for a new one.", reason="missing")
    if challenge.expires_at <= now:
        challenge.consumed_at = now
        raise OtpError("This code has expired. Ask for a new one.", reason="expired")
    if challenge.attempts >= limit:
        challenge.consumed_at = now
        raise OtpError("Too many wrong attempts. Ask for a new code.", reason="used_up", attempts_left=0)
    challenge.attempts += 1
    if not hmac.compare_digest(challenge.code_hash, _hash(challenge.id, code)):
        raise OtpError("That code is not right.", reason="wrong", attempts_left=limit - challenge.attempts)
    challenge.consumed_at = now
    return challenge
