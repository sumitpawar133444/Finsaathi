"""The NHCX envelope, timestamps, callbacks and receipts ("The JWE message format", "Receiving a callback")."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, Literal

IST = timezone(timedelta(hours=5, minutes=30))

STATUS_INITIATED = "request.initiated"
STATUS_PARTIAL = "response.partial"
STATUS_COMPLETE = "response.complete"
STATUS_ERROR = "response.error"
STATUS_QUEUED = "request.queued"

ELIGIBILITY_CHECK = "/v1/coverageeligibility/check"
PREAUTH_SUBMIT = "/v1/preauth/submit"
WORKFLOW_PREAUTH_NEW = "12"


def exchange_timestamp(now: datetime) -> str:
    """x-hcx-timestamp and Bundle.timestamp: IST as an offset, no milliseconds (2026-09-04T11:46:34+05:30).
    TODO(verify): the handbook says IST, the FAQ UTC with Z; every sample bundle uses +05:30, which we send."""
    return now.astimezone(IST).isoformat(timespec="seconds")


def gateway_timestamp(now: datetime) -> str:
    """The ABDM session call's TIMESTAMP header: UTC with milliseconds and a trailing Z."""
    return now.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def receipt_timestamp(now: datetime) -> str:
    """The receipt's own day-first form, DD/MM/YYYY HH:mm:ss:SSS, in IST like the published example."""
    local = now.astimezone(IST)
    return f"{local:%d/%m/%Y %H:%M:%S}:{local.microsecond // 1000:03d}"


@dataclass(frozen=True)
class Envelope:
    """The x-hcx- fields of one message we send."""

    sender_code: str
    recipient_code: str
    api_call_id: str
    request_id: str
    correlation_id: str
    timestamp: str
    status: str = STATUS_INITIATED
    workflow_id: str | None = None
    use_case: str | None = None
    ben_abha_id: str | None = None

    def header(self) -> dict[str, Any]:
        fields = {
            "x-hcx-sender_code": self.sender_code,
            "x-hcx-recipient_code": self.recipient_code,
            "x-hcx-api_call_id": self.api_call_id,
            "x-hcx-request_id": self.request_id,
            "x-hcx-correlation_id": self.correlation_id,
            "x-hcx-timestamp": self.timestamp,
            "x-hcx-status": self.status,
            "x-hcx-workflow_id": self.workflow_id,
            "x-hcx-use_case": self.use_case,
            "x-hcx-ben-abha-id": self.ben_abha_id,
        }
        return {key: value for key, value in fields.items() if value is not None}


def new_request(
    sender_code: str,
    recipient_code: str,
    now: datetime,
    *,
    workflow_id: str | None = None,
    use_case: str | None = None,
    ben_abha_id: str | None = None,
) -> Envelope:
    """A new conversation: on a request the correlation id is the message's own api_call_id (the correlation rule)."""
    api_call_id = str(uuid.uuid4())
    return Envelope(
        sender_code=sender_code,
        recipient_code=recipient_code,
        api_call_id=api_call_id,
        request_id=str(uuid.uuid4()),
        correlation_id=api_call_id,
        timestamp=exchange_timestamp(now),
        workflow_id=workflow_id,
        use_case=use_case,
        ben_abha_id=ben_abha_id,
    )


def answer_envelope(
    request: dict[str, Any], sender_code: str, status: str, workflow_id: str | None, now: datetime
) -> Envelope:
    """The envelope of a payer's answer to `request` (its protected header): same correlation, fresh api_call_id."""
    return Envelope(
        sender_code=sender_code,
        recipient_code=str(request["x-hcx-sender_code"]),
        api_call_id=str(uuid.uuid4()),
        request_id=str(request.get("x-hcx-request_id") or uuid.uuid4()),
        correlation_id=str(request["x-hcx-correlation_id"]),
        timestamp=exchange_timestamp(now),
        status=status,
        workflow_id=workflow_id,
        ben_abha_id=request.get("x-hcx-ben-abha-id"),
    )


def protocol_error(request: dict[str, Any], sender_code: str, code: str, message: str, now: datetime) -> dict[str, Any]:
    """A ProtocolResponse refusing `request`: the x-hcx- fields in the clear, status response.error."""
    envelope = answer_envelope(request, sender_code, STATUS_ERROR, request.get("x-hcx-workflow_id"), now)
    return {"type": "ProtocolResponse", **envelope.header(), "x-hcx-error_details": {"code": code, "message": message}}


CallbackKind = Literal["jwe", "protocol_response", "error_report"]


@dataclass(frozen=True)
class Callback:
    """One delivery to our callback. `header` holds the x-hcx- fields: from the protected header of a JWEPayload, in
    the clear for a ProtocolResponse, whatever identifiers an /v1/error report happens to carry."""

    kind: CallbackKind
    entity_type: str
    header: dict[str, Any]
    payload: str | None
    raw: dict[str, Any]

    def field(self, name: str) -> str | None:
        value = self.header.get(f"x-hcx-{name}")
        return str(value) if value not in (None, "") else None

    @property
    def api_call_id(self) -> str | None:
        return self.field("api_call_id")

    @property
    def correlation_id(self) -> str | None:
        return self.field("correlation_id")

    @property
    def status(self) -> str | None:
        return self.field("status")

    @property
    def workflow_id(self) -> str | None:
        return self.field("workflow_id")


def entity_type_for(path: str) -> str:
    """The receipt's entity_type: the second-to-last path segment, or the last where that is v1, without on_."""
    parts = [part for part in path.strip("/").split("/") if part]
    name = parts[-1] if len(parts) >= 2 and parts[-2] == "v1" else parts[-2] if len(parts) >= 2 else parts[-1]
    return name.removeprefix("on_")


def parse_callback(body: dict[str, Any], path: str, read_header: Any) -> Callback:
    """Classify a delivery. `read_header` reads a compact JWE's protected header without the key."""
    entity = entity_type_for(path)
    if path.rstrip("/").endswith("/v1/error"):
        return Callback("error_report", entity, _ids_in(body), None, body)
    if body.get("type") == "ProtocolResponse":
        return Callback("protocol_response", entity, _ids_in(body), None, body)
    payload = body.get("payload")
    if not isinstance(payload, str):
        raise ValueError("the body has neither a JWE payload nor a protocol response")
    return Callback("jwe", entity, read_header(payload), payload, body)


def _ids_in(body: dict[str, Any]) -> dict[str, Any]:
    found = {key: value for key, value in body.items() if key.startswith("x-hcx-")}
    # An /v1/error report's field names are unpublished; take any identifiers it happens to use.
    for plain in ("api_call_id", "correlation_id", "sender_code", "recipient_code", "status", "workflow_id"):
        for key in (plain, plain.replace("_id", "Id").replace("_code", "Code")):
            if key in body and f"x-hcx-{plain}" not in found:
                found[f"x-hcx-{plain}"] = body[key]
    return found


def receipt(callback: Callback, now: datetime) -> dict[str, Any]:
    """The 202 body every delivery gets, whatever it contained, within the 30-second limit."""
    return {
        "timestamp": receipt_timestamp(now),
        "api_call_id": callback.api_call_id or "",
        "correlation_id": callback.correlation_id or "",
        "result": {
            "sender_code": callback.field("sender_code") or "",
            "recipient_code": callback.field("recipient_code") or "",
            "entity_type": callback.entity_type,
            "protocol_status": STATUS_QUEUED,
        },
        "error": {"code": "", "message": ""},
    }
