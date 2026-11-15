"""SpeechProvider (spec §6.9): voice SOS in English, Hindi, Hinglish and Marathi.

The app records audio, Saathi transcribes it, and the user confirms or edits the text before a case opens, so a
mis-heard word never starts a plan on its own.

`MockSpeechProvider` returns the fixture transcript whatever the audio says.
TODO(verify): the Sarvam AI adapter follows Sarvam's official speech-to-text docs when it is added.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from core.config import get_settings

LANGUAGES = ("en", "hi", "mr", "hinglish")


class SpeechError(Exception):
    pass


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    provider: str


class SpeechProvider(Protocol):
    name: str

    def transcribe(self, audio: bytes, *, mime_type: str, language_hint: str | None = None) -> Transcript: ...


class MockSpeechProvider:
    name = "mock"

    def __init__(self, fixture: Path | None = None) -> None:
        path = fixture or get_settings().fixtures_dir / "rahul" / "sos_transcript.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self._text = str(data["text"])
        self._language = str(data["language"])

    def transcribe(self, audio: bytes, *, mime_type: str, language_hint: str | None = None) -> Transcript:
        if not audio:
            raise SpeechError("The recording is empty.")
        return Transcript(self._text, self._language, self.name)


@lru_cache
def get_speech_provider() -> SpeechProvider:
    provider = get_settings().speech_provider
    if provider == "mock":
        return MockSpeechProvider()
    raise SpeechError(f"Speech provider {provider!r} is not built yet")
