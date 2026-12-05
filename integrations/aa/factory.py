from __future__ import annotations

import hashlib
import threading

from core.config import Settings, get_settings
from integrations.aa.mock import MockAAProvider
from integrations.aa.provider import AAError, AAProvider
from integrations.aa.setu import SandboxAAProvider, SetuConfig

_provider: AAProvider | None = None
_lock = threading.Lock()


def build_provider(settings: Settings) -> AAProvider:
    base = settings.public_url.rstrip("/")
    if settings.aa_provider == "mock":
        if settings.is_production:
            raise AAError("AA_PROVIDER=mock is not allowed in production")
        secret = settings.mock_aa_webhook_secret.encode() or hashlib.sha256(b"saathi-dev-only-mock-aa").digest()
        return MockAAProvider(
            webhook_secret=secret,
            consent_screen_base_url=f"{base}/mock-aa",
            webhook_url=f"{base}/aa/webhooks" if settings.mock_aa_deliver_webhooks else None,
            delay_seconds=settings.mock_aa_webhook_delay_seconds,
            auto_approve_seconds=settings.mock_aa_auto_approve_seconds,
        )
    missing = [
        name
        for name, value in (
            ("SETU_CLIENT_ID", settings.setu_client_id),
            ("SETU_CLIENT_SECRET", settings.setu_client_secret),
            ("SETU_PRODUCT_INSTANCE_ID", settings.setu_product_instance_id),
            ("SETU_WEBHOOK_TOKEN", settings.setu_webhook_token),
        )
        if not value
    ]
    if missing:
        raise AAError(
            f"The Setu AA sandbox needs {', '.join(missing)} (from the Bridge). "
            "Outside production, INTEGRATIONS_MODE=offline uses the mock AA instead."
        )
    return SandboxAAProvider(
        SetuConfig(
            base_url=settings.setu_base_url,
            token_url=settings.setu_token_url,
            client_id=settings.setu_client_id,
            client_secret=settings.setu_client_secret,
            product_instance_id=settings.setu_product_instance_id,
            redirect_url=settings.aa_redirect_url,
            webhook_token=settings.setu_webhook_token,
            jws_public_key_pem=settings.setu_jws_public_key_pem or None,
        )
    )


def get_aa_provider() -> AAProvider:
    global _provider
    with _lock:
        if _provider is None:
            _provider = build_provider(get_settings())
        return _provider


def set_aa_provider(provider: AAProvider | None) -> None:
    """Install a provider (tests), or reset to building one from settings with None."""
    global _provider
    with _lock:
        _provider = provider
