"""Who is calling /staff (G6): frontline staff using FinSaathi from the Gemini Enterprise web app.

Gemini Enterprise runs our OAuth client (the authorization resource on the registered agent) when a staff member
first uses FinSaathi, and hands the agent their Google access token; the agent sends it here as a bearer token. We
ask Google whose it is (the tokeninfo endpoint, token in the POST body so it never sits in a URL) and require that it
was issued to STAFF_OAUTH_CLIENT_ID, carries the scopes in config/rules/staff.yaml with a verified email, and that
the email is in SAATHI_STAFF. Answers are cached by token hash until the token expires.
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass
from typing import Annotated, Protocol

import httpx
from fastapi import Depends, Header, HTTPException

from core.config import get_settings
from core.security.rate_limit import RateLimited, limiter, limits
from core.staff.service import StaffMember, member_for, rules

TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"


@dataclass(frozen=True)
class GoogleIdentity:
    email: str
    email_verified: bool
    client_id: str
    scopes: frozenset[str]
    expires_in: int


class TokenVerifier(Protocol):
    def identify(self, token: str) -> GoogleIdentity | None: ...


class GoogleTokenInfo:
    """Google's tokeninfo endpoint, with a small cache so each staff turn does not cost a round trip."""

    def __init__(self, http: httpx.Client | None = None, max_cached: int = 512) -> None:
        self._http = http or httpx.Client(timeout=httpx.Timeout(5.0))
        self._cache: dict[str, tuple[GoogleIdentity, float]] = {}
        self._max_cached = max_cached
        self._lock = threading.Lock()

    def identify(self, token: str) -> GoogleIdentity | None:
        key = hashlib.sha256(token.encode()).hexdigest()
        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(key)
        if cached is not None and cached[1] > now:
            return cached[0]
        try:
            response = self._http.post(TOKENINFO_URL, data={"access_token": token})
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        body = response.json()
        try:
            identity = GoogleIdentity(
                email=str(body.get("email") or ""),
                email_verified=str(body.get("email_verified")).lower() == "true",
                client_id=str(body.get("azp") or body.get("aud") or ""),
                scopes=frozenset(str(body.get("scope") or "").split()),
                expires_in=int(body.get("expires_in") or 0),
            )
        except (TypeError, ValueError):
            return None
        if identity.expires_in <= 0:
            return None
        with self._lock:
            if len(self._cache) >= self._max_cached:
                self._cache = {k: v for k, v in self._cache.items() if v[1] > now}
            if len(self._cache) < self._max_cached:
                self._cache[key] = (identity, now + identity.expires_in)
        return identity


_verifier: TokenVerifier | None = None


def get_staff_verifier() -> TokenVerifier:
    global _verifier
    if _verifier is None:
        _verifier = GoogleTokenInfo()
    return _verifier


def set_staff_verifier(verifier: TokenVerifier | None) -> None:
    global _verifier
    _verifier = verifier


def _refused(status: int, message: str) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return HTTPException(status_code=status, detail=message, headers=headers)


def current_staff(
    verifier: Annotated[TokenVerifier, Depends(get_staff_verifier)],
    authorization: Annotated[str | None, Header()] = None,
) -> StaffMember:
    if not authorization or not authorization.lower().startswith("bearer ") or not authorization[7:].strip():
        raise _refused(401, "Send Authorization: Bearer <Google access token from Gemini Enterprise>.")
    settings = get_settings()
    if not settings.staff_oauth_client_id:
        raise _refused(503, "Staff access is not set up on this server (STAFF_OAUTH_CLIENT_ID).")
    identity = verifier.identify(authorization[7:].strip())
    if identity is None:
        raise _refused(401, "The Google access token is not valid or has expired.")
    if identity.client_id != settings.staff_oauth_client_id:
        raise _refused(401, "The Google access token was not issued to FinSaathi.")
    missing = [scope for scope in rules()["required_scopes"] if scope not in identity.scopes]
    if missing or not identity.email or not identity.email_verified:
        raise _refused(403, "The Google sign-in did not share a verified email address with FinSaathi.")
    member = member_for(identity.email, settings.staff_members)
    if member is None:
        raise _refused(403, "This Google account is not on FinSaathi's staff list.")
    if settings.rate_limits_enabled:
        try:
            limiter.hit(f"staff:{member.email}", limits()["staff_per_member"])
        except RateLimited as error:
            raise HTTPException(
                status_code=429, detail=str(error), headers={"Retry-After": str(error.retry_after)}
            ) from None
    return member


StaffDep = Annotated[StaffMember, Depends(current_staff)]
