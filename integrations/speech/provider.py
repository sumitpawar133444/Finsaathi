"""SpeechProvider and SpeechSynthesizer (spec §6.9, M15): voice in and read-aloud out, in Indian languages.

The app records audio, Saathi transcribes it, and the user confirms or edits the text before a case opens, so a
mis-heard word never starts a plan on its own. Read-aloud speaks text Saathi already showed the user.

`MockSpeechProvider` returns the fixture transcript whatever the audio says; `MockSpeechSynthesizer` returns a short
silent WAV. The Sarvam AI adapters are in `integrations/speech/sarvam.py`, built by `integrations/speech/factory.py`.
Providers that send audio or text off Saathi's servers set `external = True`; the API then requires the user's
consent on each request (services/saathi_api/routers/speech.py).
"""

from __future__ import annotations

import io
import json
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from core.config import get_settings

LANGUAGES = ("en", "hi", "mr", "hinglish")


class SpeechError(Exception):
    """A request the provider could not serve. The message is safe to show the user."""


class SpeechUnsupportedAudio(SpeechError):
    """The recording is empty, too long, or in a format the provider rejects."""


class SpeechRateLimited(SpeechError):
    def __init__(self, message: str = "Voice is busy right now. Please try again shortly.", retry_after: int = 5):
        super().__init__(message)
        self.retry_after = retry_after


class SpeechUnavailable(SpeechError):
    """The provider is down, timed out, out of credit or refused our key: not the user's fault."""

    def __init__(self, message: str = "Voice is not available right now. Please type instead.") -> None:
        super().__init__(message)


class SpeechAuthError(SpeechUnavailable):
    """The provider rejected the API key. Logged for operators; users see the generic unavailable message."""


class SpeechConfigError(SpeechError):
    """The speech settings are incomplete or not allowed here (for example the mock in production)."""


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    provider: str
    # BCP-47 code the provider detected (e.g. "hi-IN"), when it reports one.
    language_code: str | None = None


@dataclass(frozen=True)
class SpeechAudio:
    audio: bytes
    mime_type: str
    provider: str


class SpeechProvider(Protocol):
    name: str
    external: bool

    def transcribe(self, audio: bytes, *, mime_type: str, language_hint: str | None = None) -> Transcript: ...


class SpeechSynthesizer(Protocol):
    name: str
    external: bool
    max_chars: int

    def synthesize(self, text: str, *, language: str) -> SpeechAudio: ...


class MockSpeechProvider:
    name = "mock"
    external = False

    def __init__(self, fixture: Path | None = None) -> None:
        path = fixture or get_settings().fixtures_dir / "rahul" / "sos_transcript.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self._text = str(data["text"])
        self._language = str(data["language"])

    def transcribe(self, audio: bytes, *, mime_type: str, language_hint: str | None = None) -> Transcript:
        if not audio:
            raise SpeechUnsupportedAudio("The recording is empty.")
        return Transcript(self._text, self._language, self.name)


def silent_wav(seconds: float = 0.25, rate: int = 16000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\x00\x00" * int(seconds * rate))
    return buffer.getvalue()


class MockSpeechSynthesizer:
    name = "mock"
    external = False
    max_chars = 1500

    def synthesize(self, text: str, *, language: str) -> SpeechAudio:
        if not text.strip():
            raise SpeechError("There is nothing to read aloud.")
        return SpeechAudio(silent_wav(), "audio/wav", self.name)


def wav_seconds(audio: bytes) -> float | None:
    """Length of a WAV recording, or None for other formats (or a WAV header that can't be read)."""
    if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        return None
    try:
        with wave.open(io.BytesIO(audio), "rb") as clip:
            rate = clip.getframerate()
            return clip.getnframes() / rate if rate else None
    except (wave.Error, EOFError):
        return None
