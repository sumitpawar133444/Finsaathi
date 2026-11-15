"""Who is calling.

Signed-in clients send `Authorization: Bearer <access token>` (from POST /auth/otp/verify). Outside production,
tests and dev tools may instead name a user id in the X-Saathi-User header (the dev seed returns the ids); in
production that header is ignored.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from core.config import get_settings
from core.identity.tokens import TokenError, read_access
from core.security.rate_limit import limiter, limits
from db.models import User
from saathi_api.deps import get_session

DEV_USER_HEADER = "X-Saathi-User"


def _unauthorised(message: str) -> HTTPException:
    return HTTPException(status_code=401, detail=message, headers={"WWW-Authenticate": "Bearer"})


def resolve_user(session: Session, authorization: str | None, dev_user: str | None) -> User:
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise _unauthorised("Send Authorization: Bearer <access token>.")
        try:
            user_id = read_access(token.strip())
        except TokenError as error:
            raise _unauthorised(str(error)) from None
    elif dev_user and not get_settings().is_production:
        try:
            user_id = uuid.UUID(dev_user)
        except ValueError:
            raise _unauthorised(f"Send your user id in {DEV_USER_HEADER}.") from None
    else:
        raise _unauthorised("Sign in first.")
    user = session.get(User, user_id)
    if user is None:
        raise _unauthorised("Unknown user.")
    if get_settings().rate_limits_enabled:
        limiter.hit(f"user:{user.id}", limits()["api_per_user"])
    return user


def current_user(
    session: Annotated[Session, Depends(get_session)],
    authorization: Annotated[str | None, Header()] = None,
    x_saathi_user: Annotated[str | None, Header(alias=DEV_USER_HEADER)] = None,
) -> User:
    return resolve_user(session, authorization, x_saathi_user)
