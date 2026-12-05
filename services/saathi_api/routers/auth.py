"""Phone OTP sign-in (spec §9 Auth). Outside production the code is always 123456 and nothing is sent.

The website sends `X-Saathi-Client: web`. It then never sees a refresh token: the API keeps it in an HttpOnly,
SameSite=Strict cookie and reads that cookie only on requests that also carry the header. A cross-site form
cannot add the header, and a cross-site script cannot send it without a CORS preflight the API never grants.
"""

from __future__ import annotations

import contextlib
import logging
import math
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.demo.phones import is_synthetic
from core.gateway.audit import append_audit
from core.identity import otp, sign_in, tokens
from core.security.lookups import normalise_phone, phone_lookup
from core.security.rate_limit import limiter, limits
from db.models import User
from saathi_api.deps import get_session
from saathi_api.routers.me import Language, me_view

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

SessionDep = Annotated[Session, Depends(get_session)]
SIGN_IN = sign_in.PURPOSE
CLIENT_HEADER = "X-Saathi-Client"
REFRESH_COOKIE = "saathi_refresh"
# Not a secret: "1" while a web session exists, readable by the page, so the website only asks to refresh when there
# is something to refresh (otherwise every anonymous visit would make a request that fails with 401).
SESSION_HINT_COOKIE = "saathi_session"


def _indian_mobile(value: str) -> str:
    phone = normalise_phone(value)
    if not (phone.startswith("+91") and len(phone) == 13):
        raise ValueError("Enter a 10-digit Indian mobile number.")
    return phone


IndianMobile = Annotated[str, AfterValidator(_indian_mobile), Field(description="+91 followed by 10 digits")]


class OtpRequestIn(BaseModel):
    phone: IndianMobile
    language: Language | None = Field(default=None, description="Saved for new users")


class OtpRequestOut(BaseModel):
    sent_to: str
    expires_at: datetime
    resend_after_seconds: int = Field(description="Offer 'Resend code' after this long")


class OtpVerifyIn(BaseModel):
    phone: IndianMobile
    code: str = Field(min_length=4, max_length=10)
    device: str | None = Field(default=None, max_length=80, description='e.g. "Android · Redmi 9"')


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=200)


def _masked(phone: str) -> str:
    return f"{phone[:3]} ••••• {phone[-4:]}"


def _tokens_out(user: User, pair: tokens.TokenPair) -> dict[str, Any]:
    return {
        "access_token": pair.access_token,
        "refresh_token": pair.refresh_token,
        "token_type": "bearer",
        "expires_in": pair.expires_in,
        "user": me_view(user),
        "needs_profile": not user.name or not user.city,
    }


def _is_web(request: Request) -> bool:
    return request.headers.get(CLIENT_HEADER) == "web"


def _issue(request: Request, response: Response, user: User, pair: tokens.TokenPair) -> dict[str, Any]:
    body = _tokens_out(user, pair)
    if _is_web(request):
        settings = get_settings()
        for name, value, httponly in ((REFRESH_COOKIE, pair.refresh_token, True), (SESSION_HINT_COOKIE, "1", False)):
            response.set_cookie(
                name,
                value,
                max_age=settings.refresh_token_days * 86400,
                httponly=httponly,
                secure=settings.is_production,
                samesite="strict",
                path="/",
            )
        body["refresh_token"] = None
    return body


def _refresh_token(request: Request, body: RefreshIn | None) -> str | None:
    if body is not None:
        return body.refresh_token
    return request.cookies.get(REFRESH_COOKIE) if _is_web(request) else None


def _forget(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/", httponly=True, samesite="strict")
    response.delete_cookie(SESSION_HINT_COOKIE, path="/", samesite="strict")


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _limit(key: str, name: str) -> None:
    settings = get_settings()
    if settings.rate_limits_enabled and settings.sign_in_limits_enabled:
        limiter.hit(key, limits()[name])


def _lockout_on() -> bool:
    return get_settings().sign_in_limits_enabled


def _failure(status: int, code: str, message: str, **extra: int) -> HTTPException:
    """Sign-in errors carry a `code` (otp_wrong, otp_locked, otp_expired, otp_missing, otp_unavailable) so clients
    can show their own words; `retry_after` also goes in the Retry-After header."""
    headers = {"Retry-After": str(extra["retry_after"])} if "retry_after" in extra else None
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra}, headers=headers)


def _locked(seconds: int) -> HTTPException:
    minutes = math.ceil(seconds / 60)
    message = f"Too many attempts. Try again in {minutes} minute{'' if minutes == 1 else 's'}."
    return _failure(429, "otp_locked", message, retry_after=seconds)


@router.post("/otp/request", status_code=202)
def request_code(body: OtpRequestIn, session: SessionDep, request: Request) -> OtpRequestOut:
    """Send a sign-in code. A number seen for the first time gets an account with an empty profile. A locked
    number gets 429 `otp_locked` until the lockout ends."""
    _limit(f"otp-ip:{_client(request)}", "otp_request_per_ip")
    _limit(f"otp-phone:{phone_lookup(body.phone)}", "otp_request_per_phone")
    if get_settings().is_production and is_synthetic(body.phone):
        # The invalid +91 0 range holds fixture and demo people only; they sign in through /demo.
        raise HTTPException(status_code=422, detail="Enter a 10-digit Indian mobile number.")
    user = session.execute(select(User).where(User.phone_lookup == phone_lookup(body.phone))).scalar_one_or_none()
    if user is None:
        user = User(phone=body.phone, phone_lookup=phone_lookup(body.phone), name="", language=body.language or "en")
        session.add(user)
        session.flush()
    elif _lockout_on() and (wait := sign_in.locked_for(session, user)):
        raise _locked(wait)
    try:
        challenge = otp.issue(session, user, purpose=SIGN_IN, subject_id=user.id, carry_attempts=True)
    except otp.OtpError as error:
        raise _failure(503, "otp_unavailable", str(error)) from None
    return OtpRequestOut(
        sent_to=_masked(body.phone),
        expires_at=challenge.expires_at,
        resend_after_seconds=sign_in.sign_in_rules().resend_after_seconds,
    )


@router.post("/otp/verify")
def verify_code(body: OtpVerifyIn, session: SessionDep, request: Request, response: Response) -> dict[str, Any]:
    """Exchange the code for a session. A wrong code is 400 `otp_wrong` with `attempts_left`; the last allowed
    wrong code locks the number (429 `otp_locked`, Retry-After)."""
    _limit(f"verify-ip:{_client(request)}", "otp_verify_per_ip")
    user = session.execute(select(User).where(User.phone_lookup == phone_lookup(body.phone))).scalar_one_or_none()
    if user is None:
        raise _failure(400, "otp_missing", "No code is waiting for this number. Ask for a new one.")
    if _lockout_on() and (wait := sign_in.locked_for(session, user)):
        raise _locked(wait)
    try:
        otp.verify(
            session,
            purpose=SIGN_IN,
            subject_id=user.id,
            code=body.code,
            max_attempts=sign_in.sign_in_rules().max_wrong_codes,
        )
    except otp.OtpError as error:
        locks = error.reason == "used_up" or (error.reason == "wrong" and error.attempts_left == 0)
        if locks and _lockout_on():
            seconds = sign_in.lock(session, user)
            session.commit()
            raise _locked(seconds) from None
        session.commit()  # keep the failed attempt so the limit holds
        if error.reason == "wrong":
            message = "That code didn't match. Check the SMS and try again."
            raise _failure(400, "otp_wrong", message, attempts_left=error.attempts_left or 0) from None
        raise _failure(400, f"otp_{error.reason}", str(error)) from None
    try:
        pair = tokens.start_session(session, user, device=body.device)
    except tokens.TokenError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    append_audit(session, action="auth.sign_in", actor_user_id=user.id, payload={"session": pair.session_id})
    return _issue(request, response, user, pair)


@router.post("/refresh", response_model=None)
def refresh(
    session: SessionDep, request: Request, response: Response, body: RefreshIn | None = None
) -> dict[str, Any] | JSONResponse:
    token = _refresh_token(request, body)
    if token is None:
        return _signed_out(request, "Sign in first.")
    try:
        user, pair = tokens.refresh(session, token)
    except tokens.TokenError as error:
        session.commit()  # a reused token signs the user out everywhere; keep that
        logger.info("refresh refused: %s", error)
        return _signed_out(request, str(error))
    return _issue(request, response, user, pair)


def _signed_out(request: Request, detail: str) -> JSONResponse:
    """401, and on the website the session cookies are cleared (both of them, which an exception's single
    Set-Cookie header could not do)."""
    reply = JSONResponse({"detail": detail}, status_code=401)
    if _is_web(request):
        _forget(reply)
    return reply


@router.post("/logout", status_code=204)
def logout(session: SessionDep, request: Request, response: Response, body: RefreshIn | None = None) -> None:
    token = _refresh_token(request, body)
    # Signing out with a bad token still leaves the caller signed out.
    if token is not None:
        with contextlib.suppress(tokens.TokenError):
            tokens.end_session(session, token)
    if _is_web(request):
        _forget(response)
