"""Voice API (M15): read-aloud, per-request consent for external providers, audit, limits and error mapping."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.security.rate_limit import Limit
from db.models import AuditLog
from integrations.speech.factory import set_speech_providers
from integrations.speech.provider import (
    SpeechAudio,
    SpeechConfigError,
    SpeechError,
    SpeechRateLimited,
    SpeechUnavailable,
    Transcript,
)

M4A = ("note.m4a", b"\x00\x00\x00\x18ftypM4A synthetic", "audio/m4a")


@pytest.fixture
def rahul(client: TestClient) -> dict[str, str]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {"X-Saathi-User": users["rahul"]}


class ExternalSpeech:
    """Stands in for Sarvam: external, so the API must ask for consent before calling it."""

    name = "fake-external"
    external = True
    max_chars = 1500

    def __init__(self, fail: SpeechError | None = None) -> None:
        self.fail = fail
        self.heard: list[tuple[int, str, str | None]] = []
        self.said: list[tuple[str, str]] = []

    def transcribe(self, audio: bytes, *, mime_type: str, language_hint: str | None = None) -> Transcript:
        self.heard.append((len(audio), mime_type, language_hint))
        if self.fail:
            raise self.fail
        return Transcript("Baba ko hospital le gaye", "hinglish", self.name, "hi-IN")

    def synthesize(self, text: str, *, language: str) -> SpeechAudio:
        self.said.append((text, language))
        if self.fail:
            raise self.fail
        return SpeechAudio(b"ID3 synthetic mp3", "audio/mpeg", self.name)


@pytest.fixture
def external() -> Iterator[ExternalSpeech]:
    fake = ExternalSpeech()
    set_speech_providers(fake, fake)
    yield fake
    set_speech_providers()


def speech_audit(session: Session) -> list[tuple[str, str | None]]:
    rows = session.execute(select(AuditLog).where(AuditLog.action.like("speech.%")).order_by(AuditLog.seq)).scalars()
    return [(row.action, row.tool) for row in rows]


def test_read_aloud_returns_audio_and_is_audited(client: TestClient, rahul: dict[str, str], session: Session) -> None:
    response = client.post("/speech/speak", headers=rahul, json={"text": "Your plan is ready.", "language": "en"})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "audio/wav"
    assert response.headers["cache-control"] == "no-store"
    assert response.content[:4] == b"RIFF"
    assert speech_audit(session) == [("speech.speak", "speech.mock")]


def test_read_aloud_validates_its_input(client: TestClient, rahul: dict[str, str]) -> None:
    def speak(body: dict[str, object]) -> int:
        status: int = client.post("/speech/speak", headers=rahul, json=body).status_code
        return status

    assert speak({"text": "", "language": "en"}) == 422
    assert speak({"text": "a" * 1501, "language": "en"}) == 422
    assert speak({"text": "hello", "language": "fr"}) == 422
    assert speak({"text": "hello", "language": "en", "voice": "x"}) == 422
    assert speak({"text": "a@b.com", "language": "en"}) == 422
    assert client.post("/speech/speak", json={"text": "hello", "language": "en"}).status_code == 401


def test_external_voice_needs_consent_on_every_request(
    client: TestClient, rahul: dict[str, str], external: ExternalSpeech, session: Session
) -> None:
    refused = client.post("/speech/transcribe", headers=rahul, files={"audio": M4A})
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "voice_consent_required"
    refused = client.post("/speech/speak", headers=rahul, json={"text": "Your plan is ready.", "language": "hi"})
    assert refused.status_code == 403
    assert external.heard == [] and external.said == []

    heard = client.post(
        "/speech/transcribe",
        headers=rahul,
        files={"audio": M4A},
        data={"consent_to_process_voice": "true", "language_hint": "hi"},
    )
    assert heard.status_code == 200, heard.text
    assert heard.json() == {
        "text": "Baba ko hospital le gaye",
        "language": "hinglish",
        "provider": "fake-external",
        "language_code": "hi-IN",
    }
    spoken = client.post(
        "/speech/speak",
        headers=rahul,
        json={"text": "Your plan is ready.", "language": "hi", "consent_to_process_voice": True},
    )
    assert spoken.status_code == 200
    assert (spoken.headers["content-type"], spoken.content) == ("audio/mpeg", b"ID3 synthetic mp3")
    assert external.heard == [(len(M4A[1]), "audio/m4a", "hi")]
    assert external.said == [("Your plan is ready.", "hi")]
    assert speech_audit(session) == [
        ("speech.transcribe", "speech.fake-external"),
        ("speech.speak", "speech.fake-external"),
    ]


def test_the_hint_defaults_to_the_users_language(
    client: TestClient, rahul: dict[str, str], external: ExternalSpeech
) -> None:
    client.post("/speech/transcribe", headers=rahul, files={"audio": M4A}, data={"consent_to_process_voice": "1"})
    me = client.get("/me", headers=rahul).json()
    assert external.heard[0][2] == me["language"]


def test_identifiers_are_not_sent_to_be_read_aloud(
    client: TestClient, rahul: dict[str, str], external: ExternalSpeech
) -> None:
    text = "Write to help@example.com or pay riya@okbank, PAN ABCDE1234F. Your gap is ₹14,200."
    response = client.post(
        "/speech/speak", headers=rahul, json={"text": text, "language": "en", "consent_to_process_voice": True}
    )
    assert response.status_code == 200
    ((said, _),) = external.said
    assert said == "Write to or pay , PAN . Your gap is ₹14,200."


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (SpeechRateLimited(retry_after=7), 429, "voice_busy"),
        (SpeechUnavailable(), 503, "voice_unavailable"),
        (SpeechError("Saathi couldn't read this message aloud."), 422, "voice_cannot_speak"),
    ],
)
def test_provider_failures_are_mapped_and_still_audited(
    client: TestClient, rahul: dict[str, str], session: Session, failure: SpeechError, status: int, code: str
) -> None:
    set_speech_providers(ExternalSpeech(failure), ExternalSpeech(failure))
    response = client.post(
        "/speech/speak", headers=rahul, json={"text": "hello", "language": "en", "consent_to_process_voice": True}
    )
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    if status == 429:
        assert response.headers["retry-after"] == "7"
    assert speech_audit(session) == [("speech.speak", "speech.fake-external")]


def test_voice_is_rate_limited_per_user(
    client: TestClient, rahul: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    tight = {"api_per_user": Limit(600, 60), "speech_speak_per_user": Limit(2, 600)}
    monkeypatch.setattr("saathi_api.routers.speech.limits", lambda: tight)
    statuses = [
        client.post("/speech/speak", headers=rahul, json={"text": "hello", "language": "en"}).status_code
        for _ in range(3)
    ]
    assert statuses == [200, 200, 429]


def test_a_misconfigured_provider_is_unavailable_not_a_crash(
    client: TestClient, rahul: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> None:
        raise SpeechConfigError("SPEECH_PROVIDER=mock is not allowed in production")

    monkeypatch.setattr("saathi_api.routers.speech.get_speech_provider", broken)
    monkeypatch.setattr("saathi_api.routers.speech.get_speech_synthesizer", broken)
    transcribe = client.post("/speech/transcribe", headers=rahul, files={"audio": M4A})
    speak = client.post("/speech/speak", headers=rahul, json={"text": "hello", "language": "en"})
    assert (transcribe.status_code, speak.status_code) == (503, 503)
    assert "production" not in transcribe.text
