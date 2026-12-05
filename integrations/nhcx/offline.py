"""Offline claims exchange (INTEGRATIONS_MODE=offline): an in-process stand-in for NHCX and a synthetic payer.

It is not NHCX. It speaks the same protocol so the real code paths run end to end: bundles are sealed with
RSA-OAEP-256/A256GCM to the payer's key and opened by the payer, which checks them against the NRCeS profiles and
answers from the synthetic policy fixtures (integrations/nhcx/payer.py); the answers are sealed to our key and POSTed
to our own /nhcx callbacks, like the sandbox's dummy payer (acknowledge on 20, decide on 21 or 23). Every fact it
produces is labelled "Offline exchange (synthetic payer)". For a separate exchange process with a registry, tokens
and signed callbacks, see the local claim exchange (gemini/claims_exchange, NHCX_TARGET=local).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx
from jwcrypto import jwk

from core.clock import utcnow
from integrations.nhcx import payer
from integrations.nhcx.client import Acknowledgement, NHCXError
from integrations.nhcx.exchange import Sent
from integrations.nhcx.jwe import open_message, seal
from integrations.nhcx.protocol import STATUS_QUEUED, Envelope, answer_envelope, protocol_error, receipt_timestamp

logger = logging.getLogger(__name__)

PROVIDER_CODE = "saathi-provider@hcx-offline"
PAYER_CODE = "synthetic-payer@hcx-offline"


@dataclass(frozen=True)
class OfflineDelivery:
    path: str
    body: dict[str, Any]


class OfflineExchange:
    name = "nhcx-offline"
    source_label = "Offline exchange (synthetic payer)"
    participant_code = PROVIDER_CODE
    payer_code = PAYER_CODE
    verifies_callbacks = False

    def __init__(
        self,
        *,
        callback_url: str | None = None,
        delay_seconds: float = 1.0,
        clock: Callable[[], datetime] = utcnow,
        post: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        self._provider_key = jwk.JWK.generate(kty="RSA", size=2048)
        self._payer_key = jwk.JWK.generate(kty="RSA", size=2048)
        self._callback_url = callback_url.rstrip("/") if callback_url else None
        self._delay = delay_seconds
        self._clock = clock
        self._post = post or _post
        self._outbox: list[OfflineDelivery] = []
        self._lock = threading.Lock()

    # --- ClaimsExchange ------------------------------------------------------------------------------------------

    def submit(self, path: str, bundle: dict[str, Any], envelope: Envelope) -> Sent:
        if path not in payer.ANSWER_PATHS:
            raise NHCXError(f"the offline exchange does not handle {path}")
        if envelope.recipient_code != PAYER_CODE:
            raise NHCXError(f"unknown recipient {envelope.recipient_code}", code="HCX-RECIPIENT")
        compact = seal(bundle, envelope.header(), jwk.JWK.from_pem(self._payer_key.export_to_pem()))
        header, received = open_message(compact, self._payer_key)
        now = self._clock()
        refusal = payer.check_request(path, received)
        if refusal is not None:
            self._deliver(
                payer.ANSWER_PATHS[path], protocol_error(header, PAYER_CODE, refusal.code, refusal.message, now), 0
            )
        else:
            for index, answer in enumerate(payer.respond(path, received, header.get("x-hcx-workflow_id"), now)):
                sealed = seal(
                    answer.bundle,
                    answer_envelope(header, PAYER_CODE, answer.status, answer.workflow_id, now).header(),
                    jwk.JWK.from_pem(self._provider_key.export_to_pem()),
                )
                self._deliver(payer.ANSWER_PATHS[path], {"type": "JWEPayload", "payload": sealed}, index)
        receipt = {
            "timestamp": receipt_timestamp(now),
            "api_call_id": envelope.api_call_id,
            "correlation_id": envelope.correlation_id,
            "result": {
                "sender_code": envelope.sender_code,
                "recipient_code": envelope.recipient_code,
                "entity_type": path.strip("/").split("/")[1],
                "protocol_status": STATUS_QUEUED,
            },
            "error": {"code": "", "message": ""},
        }
        return Sent(envelope, Acknowledgement(202, STATUS_QUEUED, receipt))

    def open(self, compact: str) -> tuple[dict[str, Any], dict[str, Any]]:
        return open_message(compact, self._provider_key)

    def verify_callback(self, headers: Mapping[str, str]) -> bool:
        return True

    # --- outbox --------------------------------------------------------------------------------------------------

    def drain(self) -> list[OfflineDelivery]:
        with self._lock:
            pending, self._outbox = self._outbox, []
        return pending

    def _deliver(self, path: str, body: dict[str, Any], index: int) -> None:
        if self._callback_url is None:
            with self._lock:
                self._outbox.append(OfflineDelivery(path, body))
            return
        timer = threading.Timer(self._delay * (index + 1), self._send, args=(self._callback_url + path, body))
        timer.daemon = True
        timer.start()

    def _send(self, url: str, body: dict[str, Any]) -> None:
        try:
            self._post(url, body)
        except Exception:  # a callback sender must never crash its thread
            logger.exception("offline NHCX delivery to %s failed", url)


def _post(url: str, body: dict[str, Any]) -> None:
    httpx.post(url, json=body, timeout=10.0).raise_for_status()
