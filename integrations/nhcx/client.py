"""HTTP client for the NHCX sandbox: ABDM session token, the participant registry's certificates, exchange calls.

Checked against docs.abdm.gov.in/docs/nhcx/v1 on 2026-12-01 ("Session token", "Fetching a recipient
certificate", "Building and sending a JWE", the /fetch/certs and /v1/preauth/submit API pages). Not yet run against the
live sandbox: that needs ABDM sandbox credentials and an NHCX participant code (see scripts/nhcx_sandbox_check.py).
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import jwt
from jwcrypto import jwk
from pydantic import BaseModel, ConfigDict

from core.clock import utcnow
from integrations.nhcx.jwe import public_key_from_pem
from integrations.nhcx.protocol import gateway_timestamp

SESSIONS_PATH = "/api/hiecm/gateway/v3/sessions"
CERTS_PATH = "/fetch/certs"
# Tokens live 20 minutes (expiresIn 1200); refresh at about 18, as the session-token page advises.
_TOKEN_REFRESH_MARGIN = timedelta(minutes=2)
_DEFAULT_TOKEN_LIFETIME = timedelta(seconds=1200)
_CERT_TTL = timedelta(hours=24)
_PEM = re.compile(r"-----BEGIN (?:CERTIFICATE|PUBLIC KEY)-----[\s\S]+?-----END (?:CERTIFICATE|PUBLIC KEY)-----")


class NHCXError(Exception):
    """A call to NHCX failed. `code` is NHCX's own (e.g. PAYR-1001) when it gave one."""

    def __init__(self, message: str, *, code: str | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class NHCXConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    gateway_url: str
    exchange_url: str
    participant_service_url: str
    cm_id: str
    client_id: str
    client_secret: str
    timeout_seconds: float = 20.0
    # Our callback's caller check: the PEM public key NHCX signs its RS256 JWT with, and the header it sits in.
    callback_public_key_pem: str = ""
    callback_jwt_header: str = "Authorization"


@dataclass(frozen=True)
class Acknowledgement:
    """NHCX's synchronous 202: the message is queued for the recipient, nothing more."""

    http_status: int
    protocol_status: str | None
    body: dict[str, Any]


class NHCXClient:
    def __init__(
        self,
        config: NHCXConfig,
        *,
        http: httpx.Client | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self._config = config
        self._http = http or httpx.Client(timeout=config.timeout_seconds)
        self._clock = clock
        self._token: str | None = None
        self._token_expires_at = datetime.min.replace(tzinfo=UTC)
        self._lock = threading.Lock()
        self._certs: dict[str, tuple[jwk.JWK, datetime]] = {}
        self._callback_key = (
            jwk.JWK.from_pem(config.callback_public_key_pem.strip().encode())
            if config.callback_public_key_pem.strip()
            else None
        )

    # --- session -------------------------------------------------------------------------------------------------

    def authenticate(self, *, force: bool = False) -> str:
        """An access token from the ABDM gateway, reused until about two minutes before it expires."""
        with self._lock:
            now = self._clock()
            if not force and self._token is not None and now < self._token_expires_at - _TOKEN_REFRESH_MARGIN:
                return self._token
            response = self._send(
                "POST",
                self._config.gateway_url.rstrip("/") + SESSIONS_PATH,
                json={
                    "clientId": self._config.client_id,
                    "clientSecret": self._config.client_secret,
                    "grantType": "client_credentials",
                },
                headers={
                    "REQUEST-ID": str(uuid.uuid4()),
                    "TIMESTAMP": gateway_timestamp(now),
                    "X-CM-ID": self._config.cm_id,
                },
                what="the ABDM session call",
            )
            token = response.get("accessToken") if isinstance(response, dict) else None
            if not isinstance(token, str) or not token:
                raise NHCXError("the ABDM session answer has no accessToken")
            try:
                lifetime = timedelta(seconds=int(response.get("expiresIn") or 0)) or _DEFAULT_TOKEN_LIFETIME
            except (TypeError, ValueError):
                lifetime = _DEFAULT_TOKEN_LIFETIME
            self._token = token
            self._token_expires_at = now + lifetime
            return token

    # --- registry ------------------------------------------------------------------------------------------------

    def public_key(self, participant_code: str, *, refresh: bool = False) -> jwk.JWK:
        """The participant's encryption key, cached 24 hours; `refresh` after a PAYR-1001 (they rotated)."""
        cached = self._certs.get(participant_code)
        if cached and not refresh and self._clock() < cached[1]:
            return cached[0]
        body = self._authorised(
            self._config.participant_service_url.rstrip("/") + CERTS_PATH,
            {"participantid": participant_code},
            what="the participant registry",
        )
        key = public_key_from_pem(_pem_in(body, participant_code))
        self._certs[participant_code] = (key, self._clock() + _CERT_TTL)
        return key

    # --- exchange ------------------------------------------------------------------------------------------------

    def send(self, path: str, compact_jwe: str) -> Acknowledgement:
        """POST {"payload": <JWE>} to an exchange endpoint (e.g. /v1/preauth/submit). NHCX answers 202."""
        body = self._authorised(self._config.exchange_url.rstrip("/") + path, {"payload": compact_jwe}, what="NHCX")
        payload: dict[str, Any] = body if isinstance(body, dict) else {}
        result = payload.get("result")
        status = result.get("protocol_status") if isinstance(result, dict) else None
        return Acknowledgement(http_status=202, protocol_status=status, body=payload)

    # --- callbacks -----------------------------------------------------------------------------------------------

    @property
    def verifies_callbacks(self) -> bool:
        return self._callback_key is not None

    def verify_callback(self, headers: dict[str, str]) -> bool:
        """True when the call carries a valid NHCX RS256 JWT, or when no key is configured to check it against.
        TODO(verify): NHCX says callbacks are signed with an RS256 JWT but publishes neither the key nor the header,
        nor which claims to require; we check signature and expiry only."""
        if self._callback_key is None:
            return True
        lowered = {key.lower(): value for key, value in headers.items()}
        raw = lowered.get(self._config.callback_jwt_header.lower(), "")
        token = raw.split(" ", 1)[1] if raw.lower().startswith("bearer ") else raw
        if not token:
            return False
        try:
            jwt.decode(
                token,
                self._callback_key.export_to_pem(),
                algorithms=["RS256"],
                options={"verify_aud": False, "require": ["exp"]},
            )
        except jwt.PyJWTError:
            return False
        return True

    # --- HTTP ----------------------------------------------------------------------------------------------------

    def _authorised(self, url: str, body: dict[str, Any], *, what: str) -> Any:
        for attempt in range(2):
            headers = {"bearer_auth": f"Bearer {self.authenticate(force=attempt > 0)}", "Accept": "application/json"}
            try:
                return self._send("POST", url, json=body, headers=headers, what=what)
            except _Unauthorized:
                if attempt:
                    raise NHCXError(f"{what} refused our session token twice", code="Unauthorized") from None
        raise AssertionError("unreachable")

    def _send(self, method: str, url: str, *, json: dict[str, Any], headers: dict[str, str], what: str) -> Any:
        try:
            response = self._http.request(method, url, json=json, headers=headers)
        except httpx.HTTPError as error:
            raise NHCXError(f"{what} unreachable: {type(error).__name__}", retryable=True) from error
        if response.status_code == 401:
            if what == "the ABDM session call":
                raise NHCXError(
                    "ABDM refused the sandbox credentials: check ABDM_CLIENT_ID and ABDM_CLIENT_SECRET",
                    code="Unauthorized",
                )
            raise _Unauthorized
        payload = _body(response)
        if response.status_code >= 400:
            nested = payload.get("error") if isinstance(payload, dict) else None
            problem: dict[str, Any] = (
                nested if isinstance(nested, dict) else payload if isinstance(payload, dict) else {}
            )
            raise NHCXError(
                str(problem.get("message") or problem.get("detail") or f"{what} returned {response.status_code}"),
                code=str(problem["code"]) if problem.get("code") else None,
                retryable=response.status_code >= 500 or response.status_code == 429,
            )
        return payload


class _Unauthorized(Exception):
    pass


def _body(response: httpx.Response) -> Any:
    if not response.content:
        return {}
    try:
        return json.loads(response.content, parse_float=Decimal)
    except ValueError:
        return response.text


def _pem_in(body: Any, participant_code: str) -> str:
    """The sandbox registry answers {"encryption_cert": <PEM with CRLF line breaks>, "participant_id", ...} (seen
    13 Dec 2026); the API page shows a {"_body": ...} wrapper instead. Other shapes: the first PEM block anywhere."""
    cert = body.get("encryption_cert") if isinstance(body, dict) else None
    text = cert if isinstance(cert, str) else body if isinstance(body, str) else json.dumps(body)
    match = _PEM.search(text.replace("\\r", "").replace("\\n", "\n").replace("\r", ""))
    if match is None:
        raise NHCXError(f"the registry returned no certificate for {participant_code}")
    return match.group(0)
