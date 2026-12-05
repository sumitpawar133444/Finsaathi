"""The claims exchange as the rest of Saathi sees it: seal and send a bundle, open what comes back.

`INTEGRATIONS_MODE=sandbox` talks to the NHCX sandbox when its credentials are set; without them NHCX is simply not
active and Money SOS keeps using the insurer tools. `INTEGRATIONS_MODE=offline` runs a local exchange with a
synthetic payer that speaks the same protocol (real JWE, real callbacks), labelled as such on every fact it produces.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from jwcrypto import jwk

from core.config import Settings, get_settings
from integrations.nhcx.client import Acknowledgement, NHCXClient, NHCXConfig, NHCXError
from integrations.nhcx.jwe import JWEError, open_message, private_key_from_pem, seal
from integrations.nhcx.protocol import Envelope

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Sent:
    envelope: Envelope
    acknowledgement: Acknowledgement


class ClaimsExchange(Protocol):
    name: str
    # Shown as the evidence source on every fact taken from this exchange.
    source_label: str
    participant_code: str
    payer_code: str

    @property
    def verifies_callbacks(self) -> bool: ...

    def submit(self, path: str, bundle: dict[str, Any], envelope: Envelope) -> Sent: ...

    def open(self, compact: str) -> tuple[dict[str, Any], dict[str, Any]]: ...

    def verify_callback(self, headers: Mapping[str, str]) -> bool: ...


SANDBOX_LABEL = "NHCX sandbox"
# What the demo and every fact say while NHCX sandbox access is pending (plan §4, G3 fallback).
LOCAL_LABEL = "Standards-compliant claim exchange (sandbox access pending)"


class SandboxExchange:
    """The NHCX wire protocol over HTTP: the NHCX sandbox, or the local claim exchange standing in for it."""

    def __init__(
        self,
        client: NHCXClient,
        private_key: jwk.JWK,
        participant_code: str,
        payer_code: str,
        *,
        name: str = "nhcx-sandbox",
        source_label: str = SANDBOX_LABEL,
    ) -> None:
        self._client = client
        self._private_key = private_key
        self.participant_code = participant_code
        self.payer_code = payer_code
        self.name = name
        self.source_label = source_label

    @property
    def verifies_callbacks(self) -> bool:
        return self._client.verifies_callbacks

    def submit(self, path: str, bundle: dict[str, Any], envelope: Envelope) -> Sent:
        for attempt in range(2):
            key = self._client.public_key(envelope.recipient_code, refresh=attempt > 0)
            compact = seal(bundle, envelope.header(), key)
            try:
                return Sent(envelope, self._client.send(path, compact))
            except NHCXError as error:
                # PAYR-1001: the recipient could not decrypt, the sign of a rotated key. Re-fetch once.
                if error.code != "PAYR-1001" or attempt:
                    raise
        raise AssertionError("unreachable")

    def open(self, compact: str) -> tuple[dict[str, Any], dict[str, Any]]:
        return open_message(compact, self._private_key)

    def verify_callback(self, headers: Mapping[str, str]) -> bool:
        return self._client.verify_callback(dict(headers))


def build_exchange(settings: Settings, *, http: httpx.Client | None = None) -> ClaimsExchange | None:
    """The configured exchange, or None when NHCX is not set up (sandbox mode without credentials)."""
    if settings.integrations_mode == "offline":
        if settings.is_production:
            raise NHCXError("the offline claims exchange is not allowed in production")
        from integrations.nhcx.offline import OfflineExchange

        base = settings.public_url.rstrip("/")
        return OfflineExchange(
            callback_url=f"{base}/nhcx" if settings.nhcx_offline_deliver else None,
            delay_seconds=settings.nhcx_offline_delay_seconds,
        )
    local = settings.nhcx_target == "local"
    if local and settings.is_production:
        raise NHCXError("NHCX_TARGET=local (the stand-in exchange) is not allowed in production")
    if settings.nhcx_missing:
        return None
    connection = settings.nhcx_connection()
    try:
        private_key = private_key_from_pem(connection.private_key())
        callback_key = connection.callback_key()
    except (JWEError, OSError) as error:
        hint = " (start the local claim exchange first: it writes the keys)" if local else ""
        raise NHCXError(f"NHCX keys: {error}{hint}") from None
    client = NHCXClient(
        NHCXConfig(
            gateway_url=connection.gateway_url,
            exchange_url=connection.exchange_url,
            participant_service_url=connection.participant_service_url,
            cm_id=settings.nhcx_cm_id,
            client_id=connection.client_id,
            client_secret=settings.abdm_client_secret.get_secret_value(),
            callback_public_key_pem=callback_key,
            callback_jwt_header=settings.nhcx_callback_jwt_header,
        ),
        http=http,
    )
    if not client.verifies_callbacks:
        # Our certificate is public, so anyone could seal a fake payer answer to it: unverified callers are tolerated
        # in the sandbox only, and every fact they produce is marked caller_verified=false.
        if settings.is_production:
            raise NHCXError("NHCX_CALLBACK_PUBLIC_KEY_PEM is required in production to verify NHCX callbacks")
        logger.warning(
            "NHCX_CALLBACK_PUBLIC_KEY_PEM is not set: NHCX callbacks are accepted without checking the caller"
        )
    return SandboxExchange(
        client,
        private_key,
        connection.participant_code,
        connection.payer_code,
        name="nhcx-local" if local else "nhcx-sandbox",
        source_label=LOCAL_LABEL if local else SANDBOX_LABEL,
    )


_exchange: ClaimsExchange | None = None
_built = False
_lock = threading.Lock()


def get_exchange() -> ClaimsExchange | None:
    global _exchange, _built
    with _lock:
        if not _built:
            _exchange = build_exchange(get_settings())
            _built = True
        return _exchange


def set_exchange(exchange: ClaimsExchange | None, *, reset: bool = False) -> None:
    """Install an exchange (tests). `reset=True` goes back to building one from settings."""
    global _exchange, _built
    with _lock:
        _exchange = exchange
        _built = not reset
