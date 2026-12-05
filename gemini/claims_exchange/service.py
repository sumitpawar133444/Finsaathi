"""The local claim exchange: the parts of NHCX the provider client uses, with a synthetic payer behind it.

Same wire protocol as the NHCX sandbox (docs.abdm.gov.in/docs/nhcx/v1), so Saathi's NHCX client runs unchanged
against it: an ABDM-style session token, the participant registry's /fetch/certs, /v1/coverageeligibility/check and
/v1/preauth/submit answering 202, and answers delivered to the provider's callbacks with a signed JWT. The exchange
routes on the protected header and never decrypts; the payer participant opens the JWE with its own key, checks the
bundle against the NRCeS profiles and NHCX rules, and answers from the synthetic policy fixtures.

It is not NHCX and says so: it is the "standards-compliant claim exchange (sandbox access pending)".
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt

from integrations.nhcx import payer
from integrations.nhcx.exchange import LOCAL_LABEL
from integrations.nhcx.jwe import (
    ALG,
    ENC,
    JWEError,
    open_message,
    private_key_from_pem,
    public_key_from_pem,
    read_header,
    seal,
)
from integrations.nhcx.protocol import (
    STATUS_INITIATED,
    STATUS_QUEUED,
    answer_envelope,
    protocol_error,
    receipt_timestamp,
)

logger = logging.getLogger(__name__)

LABEL = LOCAL_LABEL
ISSUER = "local-claims-exchange"
TOKEN_LIFETIME = timedelta(seconds=1200)
CANNOT_DECRYPT = "PAYR-1001"
REQUIRED_HEADERS = (
    "x-hcx-sender_code",
    "x-hcx-recipient_code",
    "x-hcx-api_call_id",
    "x-hcx-correlation_id",
    "x-hcx-timestamp",
    "x-hcx-status",
)


class ExchangeError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass
class Participant:
    code: str
    role: str
    certificate: str
    callback_url: str | None = None


@dataclass(frozen=True)
class Delivery:
    url: str
    headers: dict[str, str]
    body: dict[str, Any]


@dataclass
class LocalExchange:
    participants: dict[str, Participant]
    credentials: dict[str, tuple[str, str]]
    payer_code: str
    payer_key_pem: str
    signing_key_pem: str
    cm_id: str = "sbx"
    decision_delay_seconds: float = 1.0
    fhir_validator_url: str = ""
    clock: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    # None keeps deliveries in `outbox` (tests); otherwise each is POSTed on a timer thread.
    post: Callable[[Delivery], None] | None = None
    outbox: list[Delivery] = field(default_factory=list)
    log: list[dict[str, Any]] = field(default_factory=list)
    _tokens: dict[str, tuple[str, datetime]] = field(default_factory=dict)
    _seen: set[str] = field(default_factory=set)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    # --- session and registry ------------------------------------------------------------------------------------

    def session(self, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        lowered = {k.lower(): v for k, v in headers.items()}
        for name in ("request-id", "timestamp", "x-cm-id"):
            if not lowered.get(name):
                raise ExchangeError(400, "LOCAL-HEADER-MISSING", f"{name.upper()} header missing")
        if lowered["x-cm-id"] != self.cm_id:
            raise ExchangeError(400, "LOCAL-CM-ID", f"X-CM-ID must be {self.cm_id}")
        if body.get("grantType") != "client_credentials":
            raise ExchangeError(400, "LOCAL-GRANT-TYPE", "grantType must be client_credentials")
        known = self.credentials.get(str(body.get("clientId", "")))
        if known is None or not secrets.compare_digest(known[0], str(body.get("clientSecret", ""))):
            raise ExchangeError(401, "Unauthorized", "unknown client or wrong secret")
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._tokens[token] = (known[1], self.clock() + TOKEN_LIFETIME)
        return {"accessToken": token, "expiresIn": int(TOKEN_LIFETIME.total_seconds()), "tokenType": "bearer"}

    def caller(self, bearer: str | None) -> str:
        """The participant code behind a `bearer_auth: Bearer <token>` header."""
        token = (bearer or "").removeprefix("Bearer ").strip()
        with self._lock:
            found = self._tokens.get(token)
        if found is None or found[1] <= self.clock():
            raise ExchangeError(401, "Unauthorized", "missing, unknown or expired session token")
        return found[0]

    def certificate(self, participant_code: str) -> dict[str, str]:
        found = self.participants.get(participant_code)
        if found is None:
            raise ExchangeError(404, "LOCAL-UNKNOWN-PARTICIPANT", f"no participant {participant_code}")
        return {"_contentType": "string", "_body": found.certificate}

    # --- exchange ------------------------------------------------------------------------------------------------

    def submit(self, path: str, caller: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = body.get("payload")
        if not isinstance(payload, str):
            raise ExchangeError(400, "LOCAL-INVALID-PAYLOAD", 'the body must be {"payload": "<compact JWE>"}')
        try:
            header = read_header(payload)
        except JWEError as error:
            raise ExchangeError(400, "LOCAL-INVALID-JWE", str(error)) from None
        if header.get("alg") != ALG or header.get("enc") != ENC:
            raise ExchangeError(400, "LOCAL-INVALID-JWE", f"use {ALG} and {ENC}")
        missing = [name for name in REQUIRED_HEADERS if not header.get(name)]
        if missing:
            raise ExchangeError(400, "LOCAL-HEADER-MISSING", f"protected header lacks {', '.join(missing)}")
        if header["x-hcx-sender_code"] != caller:
            raise ExchangeError(403, "LOCAL-SENDER-MISMATCH", "x-hcx-sender_code is not the authenticated participant")
        recipient = self.participants.get(str(header["x-hcx-recipient_code"]))
        if recipient is None or recipient.role != "payer":
            raise ExchangeError(400, "LOCAL-UNKNOWN-RECIPIENT", f"{header['x-hcx-recipient_code']} is not a payer here")
        if header["x-hcx-status"] != STATUS_INITIATED:
            raise ExchangeError(400, "LOCAL-STATUS", f"a request carries x-hcx-status {STATUS_INITIATED}")
        api_call_id = str(header["x-hcx-api_call_id"])
        with self._lock:
            if api_call_id in self._seen:
                raise ExchangeError(400, "LOCAL-DUPLICATE-API-CALL-ID", "x-hcx-api_call_id was already used")
            self._seen.add(api_call_id)
        self._record("received", path, header)
        if self.post is None:
            self._adjudicate(path, payload, header)
        else:
            timer = threading.Timer(self.decision_delay_seconds, self._adjudicate, args=(path, payload, header))
            timer.daemon = True
            timer.start()
        return {
            "timestamp": receipt_timestamp(self.clock()),
            "api_call_id": api_call_id,
            "correlation_id": header["x-hcx-correlation_id"],
            "result": {
                "sender_code": caller,
                "recipient_code": recipient.code,
                "entity_type": path.strip("/").split("/")[1],
                "protocol_status": STATUS_QUEUED,
            },
            "error": {"code": "", "message": ""},
        }

    # --- the payer participant -----------------------------------------------------------------------------------

    def _adjudicate(self, path: str, payload: str, routed: dict[str, Any]) -> None:
        answer_path = payer.ANSWER_PATHS[path]
        now = self.clock()
        try:
            header, bundle = open_message(payload, private_key_from_pem(self.payer_key_pem))
        except JWEError as error:
            self._dispatch(
                answer_path, protocol_error(routed, self.payer_code, CANNOT_DECRYPT, str(error), now), routed
            )
            return
        refusal = payer.check_request(path, bundle) or self._external_validation(bundle)
        if refusal is not None:
            self._dispatch(
                answer_path, protocol_error(header, self.payer_code, refusal.code, refusal.message, now), header
            )
            return
        provider = self.participants[str(header["x-hcx-sender_code"])]
        provider_key = public_key_from_pem(provider.certificate)
        for answer in payer.respond(path, bundle, header.get("x-hcx-workflow_id"), now):
            envelope = answer_envelope(header, self.payer_code, answer.status, answer.workflow_id, now)
            self._dispatch(
                answer_path,
                {"type": "JWEPayload", "payload": seal(answer.bundle, envelope.header(), provider_key)},
                envelope.header(),
            )

    def _external_validation(self, bundle: dict[str, Any]) -> payer.Refusal | None:
        """A full FHIR validator, when one is configured (HAPI FHIR with the ndhm.in package loaded)."""
        if not self.fhir_validator_url:
            return None
        # TODO(verify): HAPI's $validate on a server with the ndhm.in package installed as an implementation guide.
        wire = json.loads(json.dumps(bundle, default=float))
        try:
            response = httpx.post(
                self.fhir_validator_url.rstrip("/") + "/Bundle/$validate",
                json=wire,
                headers={"Content-Type": "application/fhir+json"},
                timeout=60.0,
            )
            outcome = response.json()
        except (httpx.HTTPError, ValueError) as error:
            return payer.Refusal("LOCAL-FHIR-VALIDATOR", f"validator unreachable: {type(error).__name__}")
        errors = [
            str(issue.get("diagnostics") or issue.get("details", {}).get("text") or issue.get("code"))
            for issue in outcome.get("issue", [])
            if issue.get("severity") in ("error", "fatal")
        ]
        return payer.Refusal("LOCAL-FHIR-VALIDATOR", "; ".join(errors[:5])) if errors else None

    # --- delivery ------------------------------------------------------------------------------------------------

    def _dispatch(self, answer_path: str, body: dict[str, Any], header: dict[str, Any]) -> None:
        recipient = self.participants.get(str(header.get("x-hcx-recipient_code") or ""))
        if recipient is None or not recipient.callback_url:
            logger.warning("no callback URL for %s; answer dropped", header.get("x-hcx-recipient_code"))
            return
        now = self.clock()
        token = jwt.encode(
            {
                "iss": ISSUER,
                "sub": recipient.code,
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(minutes=5)).timestamp()),
                "jti": str(uuid.uuid4()),
            },
            self.signing_key_pem,
            algorithm="RS256",
        )
        delivery = Delivery(
            recipient.callback_url.rstrip("/") + answer_path,
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json.loads(json.dumps(body, default=float)),
        )
        self._record("delivered", answer_path, header)
        if self.post is None:
            with self._lock:
                self.outbox.append(delivery)
            return
        try:
            self.post(delivery)
        except Exception:  # a delivery failure must not kill the payer thread
            logger.exception("delivery to %s failed", delivery.url)

    def drain(self) -> list[Delivery]:
        with self._lock:
            pending, self.outbox = self.outbox, []
        return pending

    def _record(self, event: str, path: str, header: dict[str, Any]) -> None:
        entry = {
            "event": event,
            "path": path,
            "at": self.clock().isoformat(),
            **{k.removeprefix("x-hcx-"): header.get(k) for k in (*REQUIRED_HEADERS, "x-hcx-workflow_id")},
        }
        with self._lock:
            self.log.append(entry)
        logger.info("claims exchange %s %s", event, json.dumps(entry))


def http_post(delivery: Delivery) -> None:
    httpx.post(delivery.url, json=delivery.body, headers=delivery.headers, timeout=15.0).raise_for_status()
