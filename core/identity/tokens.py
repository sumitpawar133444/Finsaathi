"""Sign-in sessions (spec §9 Auth): short-lived access tokens (JWT, HS256) and rotating refresh tokens.

A refresh token is `<session id>.<random>`; only its HMAC is stored. Refreshing revokes the session and opens a new
one. Presenting a refresh token whose session was already rotated or revoked signs the user out everywhere, since
it means the token was copied.

Lifetimes use real time, not the fixture clock: a demo's time travel must not sign people out or extend sessions.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import update
from sqlalchemy.orm import Session

from core.config import get_settings
from core.security.encryption import blind_index
from db.models import AuthSession, User

ISSUER = "saathi"
ALGORITHM = "HS256"


class TokenError(Exception):
    """The token is missing, malformed, expired or revoked. The message is safe to show."""


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str
    expires_in: int
    session_id: uuid.UUID


def _now() -> datetime:
    return datetime.now(UTC)


def _secret() -> bytes:
    settings = get_settings()
    if settings.jwt_secret:
        return settings.jwt_secret.encode()
    if settings.is_production:
        raise TokenError("Sign-in is not configured.")
    return hashlib.sha256(b"saathi-dev-only-not-secret:jwt").digest()


def issue_access(user_id: uuid.UUID, session_id: uuid.UUID, now: datetime | None = None) -> tuple[str, int]:
    at = now or _now()
    lifetime = timedelta(minutes=get_settings().access_token_minutes)
    claims = {
        "iss": ISSUER,
        "sub": str(user_id),
        "sid": str(session_id),
        "typ": "access",
        "iat": int(at.timestamp()),
        "exp": int((at + lifetime).timestamp()),
    }
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM), int(lifetime.total_seconds())


def read_access(token: str) -> uuid.UUID:
    """The user id in a valid access token."""
    try:
        claims = jwt.decode(
            token, _secret(), algorithms=[ALGORITHM], issuer=ISSUER, options={"require": ["exp", "sub", "iss"]}
        )
    except jwt.ExpiredSignatureError:
        raise TokenError("Your session has expired. Refresh it or sign in again.") from None
    except jwt.InvalidTokenError:
        raise TokenError("That sign-in token is not valid.") from None
    if claims.get("typ") != "access":
        raise TokenError("That sign-in token is not valid.")
    try:
        return uuid.UUID(claims["sub"])
    except (ValueError, TypeError):
        raise TokenError("That sign-in token is not valid.") from None


def _refresh_hash(session_id: uuid.UUID, secret: str) -> str:
    return blind_index(secret, context=f"refresh:{session_id}")


def start_session(session: Session, user: User, *, device: str | None = None) -> TokenPair:
    now = _now()
    session_id = uuid.uuid4()
    secret = secrets.token_urlsafe(32)
    session.add(
        AuthSession(
            id=session_id,
            user_id=user.id,
            refresh_hash=_refresh_hash(session_id, secret),
            expires_at=now + timedelta(days=get_settings().refresh_token_days),
            device=device[:80] if device else None,
        )
    )
    session.flush()
    access, expires_in = issue_access(user.id, session_id, now)
    return TokenPair(access, f"{session_id}.{secret}", expires_in, session_id)


def _find(session: Session, refresh_token: str) -> tuple[AuthSession, bool]:
    """The session a refresh token names, and whether the token matches it."""
    raw_id, _, secret = refresh_token.partition(".")
    try:
        session_id = uuid.UUID(raw_id)
    except ValueError:
        raise TokenError("That refresh token is not valid.") from None
    row = session.get(AuthSession, session_id)
    if row is None or not secret:
        raise TokenError("That refresh token is not valid.")
    return row, hmac.compare_digest(row.refresh_hash, _refresh_hash(session_id, secret))


def revoke_all(session: Session, user_id: uuid.UUID) -> None:
    session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def refresh(session: Session, refresh_token: str) -> tuple[User, TokenPair]:
    """Rotate: revoke the presented session and open a new one. Commit even when this raises (reuse revokes all)."""
    row, matches = _find(session, refresh_token)
    if not matches:
        raise TokenError("That refresh token is not valid.")
    if row.revoked_at is not None:
        revoke_all(session, row.user_id)
        raise TokenError("This session was already used or ended. Sign in again.")
    if row.expires_at <= _now():
        raise TokenError("Your session has expired. Sign in again.")
    user = session.get(User, row.user_id)
    if user is None:
        raise TokenError("That refresh token is not valid.")
    row.revoked_at = _now()
    return user, start_session(session, user, device=row.device)


def end_session(session: Session, refresh_token: str) -> None:
    row, matches = _find(session, refresh_token)
    if matches and row.revoked_at is None:
        row.revoked_at = _now()
