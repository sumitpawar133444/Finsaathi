"""Builds the speech provider and synthesizer from settings (SPEECH_PROVIDER=mock|sarvam), once per process."""

from __future__ import annotations

import threading

from core.config import Settings, get_settings
from integrations.speech.provider import (
    MockSpeechProvider,
    MockSpeechSynthesizer,
    SpeechConfigError,
    SpeechProvider,
    SpeechSynthesizer,
)
from integrations.speech.sarvam import SarvamConfig, SarvamSpeechProvider, SarvamSynthesizer

_provider: SpeechProvider | None = None
_synthesizer: SpeechSynthesizer | None = None
_lock = threading.Lock()


def check_speech_settings(settings: Settings) -> None:
    """Called when the API starts: a Sarvam setup without its key fails then, not on the first voice note."""
    if settings.speech_provider == "sarvam" and not settings.sarvam_api_key.get_secret_value().strip():
        raise SpeechConfigError("SPEECH_PROVIDER=sarvam needs SARVAM_API_KEY")


def sarvam_config(settings: Settings) -> SarvamConfig:
    check_speech_settings(settings)
    return SarvamConfig(
        api_key=settings.sarvam_api_key.get_secret_value().strip(),
        base_url=settings.sarvam_base_url,
        stt_model=settings.sarvam_stt_model,
        tts_model=settings.sarvam_tts_model.strip(),
        tts_speaker=settings.sarvam_tts_speaker.strip(),
        tts_codec=settings.sarvam_tts_codec,
        timeout_seconds=settings.sarvam_timeout_seconds,
        max_retries=settings.sarvam_max_retries,
    )


def _refuse_mock_in_production(settings: Settings) -> None:
    if settings.is_production:
        raise SpeechConfigError("SPEECH_PROVIDER=mock is not allowed in production")


def build_speech_provider(settings: Settings) -> SpeechProvider:
    if settings.speech_provider == "mock":
        _refuse_mock_in_production(settings)
        return MockSpeechProvider()
    return SarvamSpeechProvider(sarvam_config(settings))


def build_speech_synthesizer(settings: Settings) -> SpeechSynthesizer:
    if settings.speech_provider == "mock":
        _refuse_mock_in_production(settings)
        return MockSpeechSynthesizer()
    return SarvamSynthesizer(sarvam_config(settings))


def get_speech_provider() -> SpeechProvider:
    global _provider
    with _lock:
        if _provider is None:
            _provider = build_speech_provider(get_settings())
        return _provider


def get_speech_synthesizer() -> SpeechSynthesizer:
    global _synthesizer
    with _lock:
        if _synthesizer is None:
            _synthesizer = build_speech_synthesizer(get_settings())
        return _synthesizer


def set_speech_providers(provider: SpeechProvider | None = None, synthesizer: SpeechSynthesizer | None = None) -> None:
    """Install providers (tests), or reset to building them from settings with None."""
    global _provider, _synthesizer
    with _lock:
        _provider = provider
        _synthesizer = synthesizer
