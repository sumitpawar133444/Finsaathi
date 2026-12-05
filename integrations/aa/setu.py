"""SandboxAAProvider for Setu's Account Aggregator gateway (FIU APIs, v2).

Checked against Setu's public docs on 2026-12-01:
  - Consent flow:    https://docs.setu.co/data/account-aggregator/api-integration/consent-flow
  - Consent object:  https://docs.setu.co/data/account-aggregator/consent-object
  - Data flow:       https://docs.setu.co/data/account-aggregator/api-integration/data-apis
  - Notifications:   https://docs.setu.co/data/account-aggregator/api-integration/notifications
  - Token:           the API reference's getToken operation (POST /users/login); its page renders client-side, so
                     the request shape is taken from the client generated from Setu's OpenAPI spec
                     (github.com/anmolm96/setu-aa-sdk, src/resources/users.ts).
Base URLs, paths, the consent body, the context keys, session data and both notification payloads match those pages.
What they leave open is marked TODO(verify). Not yet run against the live sandbox (needs Bridge credentials):
scripts/setu_sandbox_check.py does that end to end.

Setu decrypts FI data itself when asked for `format: json`, so no Rahasya/ECDH key exchange is needed here.
"""

from __future__ import annotations

import base64
import binascii
import hmac
import json
import math
import threading
from collections.abc import Mapping
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import BaseModel, ConfigDict

from core.clock import IST, utcnow
from integrations.aa.provider import (
    AAError,
    ConsentHandle,
    ConsentRequest,
    ConsentState,
    ConsentStatus,
    FIAccountData,
    FIData,
    FITransaction,
    SessionRef,
    SessionState,
    WebhookEvent,
    WebhookRejected,
)

# Header our webhook route copies the `token` query parameter into. Setu posts notifications to the URL configured
# on the Bridge, so we register that URL with ?token=<SETU_WEBHOOK_TOKEN> and reject anything without it.
WEBHOOK_TOKEN_HEADER = "x-saathi-webhook-token"
# TODO(verify): v2 notifications may not carry a detached JWS; only the (outdated) v1 docs describe x-jws-signature.
JWS_HEADER = "x-jws-signature"

_CONSENT_STATES: frozenset[str] = frozenset(
    {"INITIATED", "PENDING", "ACTIVE", "PAUSED", "REJECTED", "REVOKED", "EXPIRED"}
)
_SESSION_STATES: frozenset[str] = frozenset({"PENDING", "PARTIAL", "COMPLETED", "EXPIRED", "FAILED"})
_FETCHABLE_ACCOUNT_STATES = frozenset({"READY", "DELIVERED"})
_TOKEN_REFRESH_MARGIN = timedelta(seconds=60)
# TODO(verify): Setu does not document the token lifetime. Used only when the token is not a JWT with `exp`; a 401
# forces a fresh token either way.
_DEFAULT_TOKEN_LIFETIME = timedelta(minutes=4)


class SetuConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    # Sandbox fiu-sandbox.setu.co, production fiu.setu.co.
    base_url: str = "https://fiu-sandbox.setu.co"
    # Empty: <base_url>/users/login.
    token_url: str = ""
    client_id: str
    client_secret: str
    product_instance_id: str
    redirect_url: str
    webhook_token: str
    # PEM public key shared on the Bridge, if Setu signs v2 notifications (see JWS_HEADER).
    jws_public_key_pem: str | None = None
    timeout_seconds: float = 20.0


class SandboxAAProvider:
    name = "setu"

    def __init__(self, config: SetuConfig, *, http: httpx.Client | None = None) -> None:
        if not config.webhook_token:
            raise AAError("SETU_WEBHOOK_TOKEN must be set so notifications can be authenticated")
        self._config = config
        self._http = http or httpx.Client(timeout=config.timeout_seconds)
        self._token: str | None = None
        self._token_expires_at = datetime.min.replace(tzinfo=UTC)
        self._token_lock = threading.Lock()
        self._public_key = _load_rsa_key(config.jws_public_key_pem) if config.jws_public_key_pem else None

    # --- AAProvider --------------------------------------------------------------------------------------------

    def create_consent(self, user_ref: str, request: ConsentRequest) -> ConsentHandle:
        # The purpose (ReBIT codes 101-105) goes in the documented `purposeCode` and `purposeDescription` context
        # keys. TODO(verify): whether a top-level `purpose` is also accepted; no example shows its shape.
        context = [
            {"key": "purposeCode", "value": request.purpose_code},
            {"key": "purposeDescription", "value": request.purpose_text},
        ]
        if request.fip_ids:
            # "Guided auto discovery": the consent-object page's `fipId` context key, comma-separated FIP ids.
            context.append({"key": "fipId", "value": ",".join(request.fip_ids)})
        body: dict[str, Any] = {
            "consentDuration": {"unit": "DAY", "value": str(_days(request.consent_validity_seconds))},
            "vua": _vua(user_ref),
            "dataRange": {"from": _instant(request.data_from), "to": _instant(request.data_to, end=True)},
            "consentMode": "STORE",
            "fetchType": request.fetch_type,
            "consentTypes": list(request.consent_types),
            "fiTypes": list(request.fi_types),
            # TODO(verify): the consent-object table lists frequency units HOURLY/DAILY/MONTHLY/YEARLY, while its
            # examples (and the ReBIT consent spec) use HOUR/DAY/MONTH, which is what we send.
            "frequency": _frequency(request.frequency_seconds),
            "dataLife": {"unit": "DAY", "value": _days(request.data_life_seconds)},
            "redirectUrl": request.redirect_url or self._config.redirect_url,
            "context": context,
        }
        if request.tags:
            # Tags must already exist on the product instance (consent-object page) or Setu rejects the request.
            body["additionalParams"] = {"tags": list(request.tags)}
        response = self._request("POST", "/v2/consents", json=body)
        consent_id = _required(response, "id")
        return ConsentHandle(
            handle=consent_id,
            consent_id=consent_id,
            status=_consent_state(response.get("status")),
            redirect_url=_required(response, "url"),
        )

    def get_consent_status(self, handle: str) -> ConsentStatus:
        response = self._request("GET", f"/v2/consents/{handle}")
        return ConsentStatus(
            handle=handle, consent_id=response.get("id", handle), status=_consent_state(response.get("status"))
        )

    def revoke_consent(self, consent_id: str) -> None:
        self._request("POST", f"/v2/consents/{consent_id}/revoke")

    def request_data(self, consent_id: str, date_from: date, date_to: date) -> SessionRef:
        response = self._request(
            "POST",
            "/v2/sessions",
            json={
                "consentId": consent_id,
                "dataRange": {"from": _instant(date_from), "to": _instant(date_to, end=True)},
                "format": "json",
            },
        )
        return SessionRef(
            session_id=_required(response, "id"), consent_id=consent_id, status=_session_state(response.get("status"))
        )

    def fetch_data(self, session: SessionRef) -> list[FIData]:
        response = self._request("GET", f"/v2/sessions/{session.session_id}")
        status = _session_state(response.get("status"))
        if status not in ("PARTIAL", "COMPLETED"):
            raise AAError(f"Data session {session.session_id} is {status}; nothing to fetch", code=status)
        return parse_session_data(response)

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        lowered = {key.lower(): value for key, value in headers.items()}
        if not hmac.compare_digest(lowered.get(WEBHOOK_TOKEN_HEADER, ""), self._config.webhook_token):
            raise WebhookRejected("missing or wrong webhook token")
        if self._public_key is not None:
            signature = lowered.get(JWS_HEADER)
            if not signature or not verify_detached_jws(signature, body, self._public_key):
                raise WebhookRejected("missing or invalid x-jws-signature")
        try:
            payload = json.loads(body)
        except ValueError as error:
            raise WebhookRejected("webhook body is not JSON") from error
        return parse_notification(payload)

    def authenticate(self) -> None:
        """Get a fresh access token: raises AAError if the Bridge credentials are wrong."""
        self._bearer(force=True)

    # --- HTTP --------------------------------------------------------------------------------------------------

    def _bearer(self, *, force: bool = False) -> str:
        with self._token_lock:
            if force or self._token is None or utcnow() >= self._token_expires_at - _TOKEN_REFRESH_MARGIN:
                # TODO(verify): the host. The generated client puts /users/login on the FIU base URL; Setu's other
                # products log in on a separate account service. SETU_TOKEN_URL overrides it.
                token_url = self._config.token_url or self._config.base_url.rstrip("/") + "/users/login"
                try:
                    response = self._send(
                        "POST",
                        token_url,
                        json={
                            "clientID": self._config.client_id,
                            "secret": self._config.client_secret,
                            "grant_type": "client_credentials",
                        },
                        headers={"client": "bridge"},
                    )
                except _Unauthorized:
                    raise AAError(
                        f"Setu refused the Bridge credentials at {token_url}. Check SETU_CLIENT_ID and "
                        "SETU_CLIENT_SECRET, or set SETU_TOKEN_URL if the login lives elsewhere.",
                        code="Unauthorized",
                    ) from None
                token = str(_required(response, "access_token"))
                self._token = token
                self._token_expires_at = _jwt_expiry(token) or utcnow() + _DEFAULT_TOKEN_LIFETIME
            return self._token

    def _request(self, method: str, path: str, *, json: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self._config.base_url.rstrip("/") + path
        for attempt in range(2):
            headers = {
                "Authorization": f"Bearer {self._bearer(force=attempt > 0)}",
                "x-product-instance-id": self._config.product_instance_id,
            }
            try:
                return self._send(method, url, json=json, headers=headers)
            except _Unauthorized:
                if attempt:
                    raise AAError("Setu rejected our credentials", code="Unauthorized") from None
        raise AssertionError("unreachable")

    def _send(
        self, method: str, url: str, *, json: dict[str, Any] | None = None, headers: dict[str, str] | None = None
    ) -> dict[str, Any]:
        try:
            response = self._http.request(method, url, json=json, headers=headers)
        except httpx.HTTPError as error:
            raise AAError(f"Setu unreachable: {type(error).__name__}", retryable=True) from error
        if response.status_code == 401:
            raise _Unauthorized
        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {}
        if response.status_code >= 400:
            nested = payload.get("error") if isinstance(payload, dict) else None
            problem: dict[str, Any] = (
                nested if isinstance(nested, dict) else payload if isinstance(payload, dict) else {}
            )
            raise AAError(
                str(problem.get("errorMsg") or problem.get("detail") or f"Setu returned {response.status_code}"),
                code=problem.get("errorCode") or problem.get("code"),
                retryable=response.status_code >= 500,
            )
        if not isinstance(payload, dict):
            raise AAError("Setu returned a non-object body")
        return payload


class _Unauthorized(Exception):
    pass


# --- Mapping Setu payloads ------------------------------------------------------------------------------------


def parse_notification(payload: Mapping[str, Any]) -> WebhookEvent:
    """CONSENT_STATUS_UPDATE and SESSION_STATUS_UPDATE per the notifications page; anything else is ignored."""
    consent_ref = payload.get("consentId")
    if not consent_ref:
        raise WebhookRejected("notification has no consentId")
    data = payload.get("data") or {}
    error = payload.get("error") or {}
    kind = payload.get("type")
    if kind == "CONSENT_STATUS_UPDATE":
        return WebhookEvent(
            kind="consent_status",
            consent_ref=consent_ref,
            status=data.get("status"),
            notification_id=payload.get("notificationId"),
            error_code=error.get("code"),
        )
    if kind == "SESSION_STATUS_UPDATE":
        return WebhookEvent(
            kind="session_status",
            consent_ref=consent_ref,
            status=data.get("status"),
            session_id=payload.get("dataSessionId"),
            notification_id=payload.get("notificationId"),
            error_code=error.get("code"),
        )
    # FI_DATA_READY / FI_DATA_FAILED come only with Auto-Fetch, which Saathi does not enable.
    return WebhookEvent(kind="ignored", consent_ref=consent_ref, status=data.get("status"))


def parse_session_data(response: Mapping[str, Any]) -> list[FIData]:
    """Map GET /v2/sessions/:id. Deposit accounts are normalised; other FI types are kept raw for now."""
    results: list[FIData] = []
    for fip in response.get("fips") or []:
        fip_id = str(fip.get("fipID") or fip.get("fipId") or "unknown-fip")
        for entry in fip.get("accounts") or []:
            # The data-flow page spells the per-account status `status` and `FIstatus`; notifications use `FIStatus`.
            state = entry.get("FIstatus") or entry.get("FIStatus") or entry.get("status")
            data = entry.get("data") or entry.get("decryptedFI")
            if state not in _FETCHABLE_ACCOUNT_STATES or not isinstance(data, dict):
                continue
            account = data.get("account") or {}
            fi_type = str(account.get("type", "")).upper()
            masked = str(entry.get("maskedAccNumber") or account.get("maskedAccNumber") or "")
            link_ref = entry.get("linkRefNumber") or account.get("linkedAccRef")
            parsed = _deposit(account, masked) if fi_type == "DEPOSIT" else None
            # TODO(verify): map INSURANCE_POLICIES and MUTUAL_FUNDS once their sandbox payloads have been seen.
            results.append(
                FIData(
                    fip_id=fip_id,
                    fip_name=fip_id,
                    fi_type=fi_type or "UNKNOWN",
                    link_ref=link_ref,
                    account=parsed,
                    raw=dict(data),
                )
            )
    return results


def _deposit(account: Mapping[str, Any], masked: str) -> FIAccountData:
    summary = account.get("summary") or {}
    transactions = (account.get("transactions") or {}).get("transaction") or []
    return FIAccountData(
        masked_number=masked,
        account_type=summary.get("type"),
        current_balance=_decimal(summary.get("currentBalance"), "summary.currentBalance"),
        balance_as_of=_timestamp(summary.get("balanceDateTime")) or utcnow(),
        transactions=tuple(_transaction(item) for item in transactions),
    )


def _transaction(item: Mapping[str, Any]) -> FITransaction:
    happened = _timestamp(item.get("transactionTimestamp")) or _timestamp(item.get("valueDate"))
    if happened is None:
        raise AAError(f"transaction {item.get('txnId')!r} has no timestamp")
    return FITransaction(
        txn_id=str(_required(item, "txnId")),
        txn_date=happened.astimezone(IST).date(),
        amount=_decimal(item.get("amount"), "transaction.amount"),
        type=_txn_type(item.get("type")),
        mode=str(item.get("mode") or "OTHERS").upper(),
        narration=str(item.get("narration") or ""),
        reference=item.get("reference"),
    )


# --- Detached JWS (RS256), as in Setu's request-signing guide -------------------------------------------------


def verify_detached_jws(signature: str, body: bytes, public_key: rsa.RSAPublicKey) -> bool:
    parts = signature.split(".")
    if len(parts) != 3 or parts[1] != "":
        return False
    try:
        header = json.loads(_b64url_decode(parts[0]))
        signed = f"{parts[0]}.{_b64url_encode(body)}".encode()
        if header.get("alg") != "RS256":
            return False
        public_key.verify(_b64url_decode(parts[2]), signed, padding.PKCS1v15(), hashes.SHA256())
    except (InvalidSignature, ValueError, binascii.Error):
        return False
    return True


def _load_rsa_key(pem: str) -> rsa.RSAPublicKey:
    key = serialization.load_pem_public_key(pem.encode())
    if not isinstance(key, rsa.RSAPublicKey):
        raise AAError("the Setu JWS public key must be RSA")
    return key


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# --- small helpers --------------------------------------------------------------------------------------------


def _jwt_expiry(token: str) -> datetime | None:
    """The `exp` of a JWT access token, read without verifying it (we only schedule a refresh); None otherwise."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        claims = json.loads(_b64url_decode(parts[1]))
        return datetime.fromtimestamp(int(claims["exp"]), UTC)
    except (ValueError, KeyError, TypeError, binascii.Error):
        return None


def _vua(user_ref: str) -> str:
    # The consent-object page: a bare mobile lets Setu pick the best AA; mobile@handle pins one. We send the bare
    # mobile.
    digits = "".join(ch for ch in user_ref if ch.isdigit())
    if user_ref.startswith("+91") and len(digits) == 12:
        return digits[2:]
    if len(digits) == 10:
        return digits
    raise AAError("Setu needs an Indian mobile number as the VUA")


def _instant(day: date, *, end: bool = False) -> str:
    moment = datetime.combine(day, time(23, 59, 59) if end else time(0), tzinfo=IST).astimezone(UTC)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _days(seconds: int) -> int:
    return max(1, math.ceil(seconds / 86_400))


def _frequency(seconds: int) -> dict[str, Any]:
    if seconds < 86_400:
        return {"unit": "HOUR", "value": max(1, seconds // 3600)}
    return {"unit": "DAY", "value": seconds // 86_400}


def _consent_state(value: Any) -> ConsentState:
    if value not in _CONSENT_STATES:
        raise AAError(f"unexpected consent status {value!r}")
    return value  # type: ignore[no-any-return]


def _session_state(value: Any) -> SessionState:
    if value not in _SESSION_STATES:
        raise AAError(f"unexpected session status {value!r}")
    return value  # type: ignore[no-any-return]


def _txn_type(value: Any) -> Any:
    if value not in ("CREDIT", "DEBIT"):
        raise AAError(f"unexpected transaction type {value!r}")
    return value


def _required(payload: Mapping[str, Any], key: str) -> Any:
    value = payload.get(key)
    if value in (None, ""):
        raise AAError(f"Setu response is missing {key!r}")
    return value


def _decimal(value: Any, what: str) -> Decimal:
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as error:
        raise AAError(f"{what} is not a number: {value!r}") from error


def _timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
