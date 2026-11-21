"""Builds the credit bureau provider once per process. Only the mock exists, and production refuses it."""

from __future__ import annotations

import threading

from core.config import Settings, get_settings
from integrations.bureau.mock import MockBureauProvider
from integrations.bureau.provider import BureauProvider, BureauUnavailable

_provider: BureauProvider | None = None
_lock = threading.Lock()


def build_bureau_provider(settings: Settings) -> BureauProvider:
    if settings.is_production:
        # TODO(verify): a real adapter needs a licensed bureau partner (integrations/bureau/provider.py).
        raise BureauUnavailable("No credit bureau is connected yet; the mock is not allowed in production.")
    return MockBureauProvider()


def get_bureau_provider() -> BureauProvider:
    global _provider
    with _lock:
        if _provider is None:
            _provider = build_bureau_provider(get_settings())
        return _provider


def set_bureau_provider(provider: BureauProvider | None) -> None:
    """Install a provider (tests), or reset to building one from settings with None."""
    global _provider
    with _lock:
        _provider = provider
