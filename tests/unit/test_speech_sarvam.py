"""Sarvam AI speech adapters against a fake transport: request shape per Sarvam's docs, errors, retries, redaction.

No test here reaches the network; every request goes to an httpx.MockTransport.
"""

from __future__ import annotations

import base64
import json
import logging
from collections.abc import Callable, Mapping

import httpx
import pytest

from core.config import Settings
from integrations.speech.factory import (
    build_speech_provider,
    build_speech_synthesizer,
    check_speech_settings,
)
from integrations.speech.provider import (
    MockSpeechProvider,
    MockSpeechSynthesizer,
    SpeechAuthError,
    SpeechConfigError,
    SpeechError,
    SpeechRateLimited,
    SpeechUnavailable,
    SpeechUnsupportedAudio,
    silent_wav,
    wav_seconds,
)
from integrations.speech.sarvam import SarvamConfig, SarvamSpeechProvider, SarvamSynthesizer

KEY = "test-only-sarvam-key"
M4A = b"\x00\x00\x00\x18ftypM4A synthetic voice note"
Handler = Callable[[httpx.Request], httpx.Response]


class Recorder:
    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


def stt(recorder: Recorder, **config: object) -> tuple[SarvamSpeechProvider, list[float]]:
    sleeps: list[float] = []
    provider = SarvamSpeechProvider(
        SarvamConfig(api_key=KEY, **config),  # type: ignore[arg-type]
        http=httpx.Client(transport=httpx.MockTransport(recorder)),
        sleep=sleeps.append,
    )
    return provider, sleeps


def tts(recorder: Recorder, **config: object) -> SarvamSynthesizer:
    return SarvamSynthesizer(
        SarvamConfig(api_key=KEY, **config),  # type: ignore[arg-type]
        http=httpx.Client(transport=httpx.MockTransport(recorder)),
        sleep=lambda _: None,
    )


def ok(body: Mapping[str, object]) -> httpx.Response:
    return httpx.Response(200, json=body)


def error(status: int, code: str, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(
        status, json={"error": {"message": "synthetic", "code": code, "request_id": "req-1"}}, headers=headers
    )


TRANSCRIPT = {"request_id": "req-ok", "transcript": "बाबा को अस्पताल ले गए", "language_code": "hi-IN"}


# --- speech to text ---------------------------------------------------------------------------------------------


def test_transcribe_sends_the_documented_multipart_request() -> None:
    recorder = Recorder(ok(TRANSCRIPT))
    provider, _ = stt(recorder)
    result = provider.transcribe(M4A, mime_type="audio/m4a", language_hint="hi")

    (request,) = recorder.requests
    assert (request.method, str(request.url)) == ("POST", "https://api.sarvam.ai/speech-to-text")
    assert request.headers["api-subscription-key"] == KEY
    assert request.headers["content-type"].startswith("multipart/form-data; boundary=")
    body = request.content
    assert b'name="file"; filename="voice.m4a"' in body
    assert b"Content-Type: audio/m4a" in body
    assert M4A in body
    assert b'name="model"\r\n\r\nsaaras:v4\r\n' in body
    assert b'name="language_code"\r\n\r\nhi-IN\r\n' in body
    assert (result.text, result.language, result.provider, result.language_code) == (
        "बाबा को अस्पताल ले गए",
        "hi",
        "sarvam",
        "hi-IN",
    )


@pytest.mark.parametrize(
    ("hint", "sent", "detected", "language"),
    [
        ("en", "unknown", "en-IN", "en"),
        ("hinglish", "unknown", "hi-IN", "hinglish"),
        (None, "unknown", "mr-IN", "mr"),
        ("mr", "mr-IN", "mr-IN", "mr"),
        ("en", "unknown", "ta-IN", "ta-IN"),
        ("ta-IN", "ta-IN", "ta-IN", "ta-IN"),
        ("klingon", "unknown", None, "klingon"),
    ],
)
def test_language_hints_and_detection(hint: str | None, sent: str, detected: str | None, language: str) -> None:
    recorder = Recorder(ok({"request_id": None, "transcript": "hello", "language_code": detected}))
    provider, _ = stt(recorder)
    result = provider.transcribe(M4A, mime_type="audio/webm", language_hint=hint)
    assert f'name="language_code"\r\n\r\n{sent}\r\n'.encode() in recorder.requests[0].content
    assert b'filename="voice.webm"' in recorder.requests[0].content
    assert (result.language, result.language_code) == (language, detected)


def test_a_bad_key_is_an_auth_error_and_is_not_retried() -> None:
    recorder = Recorder(error(403, "invalid_api_key_error"))
    provider, sleeps = stt(recorder)
    with pytest.raises(SpeechAuthError) as raised:
        provider.transcribe(M4A, mime_type="audio/m4a")
    assert len(recorder.requests) == 1 and sleeps == []
    assert isinstance(raised.value, SpeechUnavailable)
    assert KEY not in str(raised.value)


@pytest.mark.parametrize(("status", "code"), [(400, "invalid_request_error"), (422, "unprocessable_entity_error")])
def test_rejected_audio_is_unsupported_and_not_retried(status: int, code: str) -> None:
    recorder = Recorder(error(status, code))
    provider, _ = stt(recorder)
    with pytest.raises(SpeechUnsupportedAudio, match="under 30 seconds"):
        provider.transcribe(M4A, mime_type="audio/m4a")
    assert len(recorder.requests) == 1


def test_out_of_credit_and_exhausted_budget_are_unavailable_without_retries() -> None:
    for reply in (error(402, "insufficient_quota_error"), error(429, "seat_budget_exhausted_error")):
        recorder = Recorder(reply)
        provider, sleeps = stt(recorder)
        with pytest.raises(SpeechUnavailable):
            provider.transcribe(M4A, mime_type="audio/m4a")
        assert len(recorder.requests) == 1 and sleeps == []


def test_rate_limits_and_server_errors_are_retried_with_backoff() -> None:
    recorder = Recorder(error(429, "rate_limit_exceeded_error"), error(503, "model_overloaded"), ok(TRANSCRIPT))
    provider, sleeps = stt(recorder)
    assert provider.transcribe(M4A, mime_type="audio/m4a").text == TRANSCRIPT["transcript"]
    assert len(recorder.requests) == 3
    assert sleeps == [0.5, 1.0]


def test_a_rate_limit_that_persists_becomes_rate_limited() -> None:
    recorder = Recorder(error(429, "rate_limit_exceeded_error", {"Retry-After": "2"}))
    provider, sleeps = stt(recorder, max_retries=2)
    with pytest.raises(SpeechRateLimited) as raised:
        provider.transcribe(M4A, mime_type="audio/m4a")
    assert len(recorder.requests) == 3
    assert sleeps == [2.0, 2.0]
    assert raised.value.retry_after == 2


def test_a_long_retry_after_is_passed_to_the_user_instead_of_waited_out() -> None:
    recorder = Recorder(error(429, "model_rate_limit_exceeded_error", {"Retry-After": "30"}))
    provider, sleeps = stt(recorder)
    with pytest.raises(SpeechRateLimited) as raised:
        provider.transcribe(M4A, mime_type="audio/m4a")
    assert len(recorder.requests) == 1 and sleeps == []
    assert raised.value.retry_after == 30


def test_a_read_timeout_is_not_retried_but_an_unreached_server_is() -> None:
    timeout = Recorder(httpx.ReadTimeout("slow"))
    provider, _ = stt(timeout)
    with pytest.raises(SpeechUnavailable):
        provider.transcribe(M4A, mime_type="audio/m4a")
    assert len(timeout.requests) == 1

    unreachable = Recorder(httpx.ConnectError("refused"), ok(TRANSCRIPT))
    provider, sleeps = stt(unreachable)
    assert provider.transcribe(M4A, mime_type="audio/m4a").language == "hi"
    assert len(unreachable.requests) == 2 and sleeps == [0.5]


def test_long_or_empty_recordings_never_leave_saathi() -> None:
    recorder = Recorder(ok(TRANSCRIPT))
    provider, _ = stt(recorder)
    long_wav = silent_wav(seconds=31, rate=8000)
    assert wav_seconds(long_wav) == pytest.approx(31)
    with pytest.raises(SpeechUnsupportedAudio, match="under 30 seconds"):
        provider.transcribe(long_wav, mime_type="audio/wav")
    with pytest.raises(SpeechUnsupportedAudio, match="empty"):
        provider.transcribe(b"", mime_type="audio/wav")
    assert recorder.requests == []


def test_an_empty_or_missing_transcript() -> None:
    provider, _ = stt(Recorder(ok({"request_id": "r", "transcript": "  ", "language_code": None})))
    with pytest.raises(SpeechUnsupportedAudio, match="didn't catch"):
        provider.transcribe(M4A, mime_type="audio/m4a")
    provider, _ = stt(Recorder(ok({"request_id": "r"})))
    with pytest.raises(SpeechUnavailable):
        provider.transcribe(M4A, mime_type="audio/m4a")
    provider, _ = stt(Recorder(httpx.Response(200, text="<html>not json</html>")))
    with pytest.raises(SpeechUnavailable):
        provider.transcribe(M4A, mime_type="audio/m4a")


def test_logs_carry_status_and_request_id_but_never_the_key_audio_or_text(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    provider, _ = stt(Recorder(error(500, "internal_server_error"), ok(TRANSCRIPT)))
    provider.transcribe(M4A, mime_type="audio/m4a")
    records = [record for record in caplog.records if record.name == "integrations.speech.sarvam"]
    assert [record.getMessage() for record in records] == ["sarvam error", "sarvam ok"]
    assert (records[0].__dict__["status"], records[0].__dict__["sarvam_request_id"]) == (500, "req-1")
    everything = caplog.text + " ".join(str(vars(record)) for record in caplog.records)
    for secret in (KEY, "synthetic voice note", TRANSCRIPT["transcript"]):
        assert secret not in everything


def test_the_key_is_kept_out_of_reprs() -> None:
    assert KEY not in repr(SarvamConfig(api_key=KEY))
    assert KEY not in repr(Settings.model_validate({"SARVAM_API_KEY": KEY}))


# --- text to speech ---------------------------------------------------------------------------------------------

WAV = silent_wav(seconds=0.1)


def test_synthesize_sends_the_documented_json_and_decodes_the_audio() -> None:
    recorder = Recorder(ok({"request_id": "req-tts", "audios": [base64.b64encode(WAV).decode()]}))
    result = tts(recorder).synthesize("  आपका गैप ₹14,200 है।  ", language="hinglish")
    (request,) = recorder.requests
    assert (request.method, str(request.url)) == ("POST", "https://api.sarvam.ai/text-to-speech")
    assert request.headers["api-subscription-key"] == KEY
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == {
        "text": "आपका गैप ₹14,200 है।",
        "language_code": "hi-IN",
        "output_audio_codec": "wav",
    }
    assert (result.audio, result.mime_type, result.provider) == (WAV, "audio/wav", "sarvam")


def test_synthesize_sends_the_configured_model_speaker_and_codec() -> None:
    recorder = Recorder(ok({"request_id": None, "audios": [base64.b64encode(b"ID3 mp3").decode()]}))
    synth = tts(recorder, tts_model="bulbul:v3", tts_speaker="ritu", tts_codec="mp3", base_url="https://sarvam.test/")
    result = synth.synthesize("Your plan is ready.", language="en")
    assert str(recorder.requests[0].url) == "https://sarvam.test/text-to-speech"
    assert json.loads(recorder.requests[0].content) == {
        "text": "Your plan is ready.",
        "language_code": "en-IN",
        "output_audio_codec": "mp3",
        "model": "bulbul:v3",
        "speaker": "ritu",
    }
    assert result.mime_type == "audio/mpeg"


def test_synthesize_refuses_before_calling_sarvam() -> None:
    recorder = Recorder(ok({"audios": []}))
    synth = tts(recorder)
    with pytest.raises(SpeechError, match="nothing to read"):
        synth.synthesize("   ", language="en")
    with pytest.raises(SpeechError, match="1500 characters"):
        synth.synthesize("a" * 1501, language="en")
    with pytest.raises(SpeechError, match="isn't available in this language"):
        synth.synthesize("hello", language="ur-IN")
    assert recorder.requests == []


@pytest.mark.parametrize(
    "reply",
    [
        ok({"request_id": "r", "audios": []}),
        ok({"request_id": "r"}),
        ok({"request_id": "r", "audios": ["not base64 !!"]}),
        error(500, "internal_server_error"),
    ],
)
def test_synthesize_failures_are_unavailable(reply: httpx.Response) -> None:
    with pytest.raises(SpeechUnavailable):
        tts(Recorder(reply)).synthesize("hello", language="en")


def test_synthesize_maps_rejections_and_auth() -> None:
    with pytest.raises(SpeechError, match="couldn't read this message aloud") as raised:
        tts(Recorder(error(400, "invalid_request_error"))).synthesize("hello", language="en")
    assert not isinstance(raised.value, SpeechUnavailable)
    with pytest.raises(SpeechAuthError):
        tts(Recorder(error(403, "invalid_api_key_error"))).synthesize("hello", language="en")


# --- factory and settings ---------------------------------------------------------------------------------------


def settings(**values: str) -> Settings:
    return Settings.model_validate({"SPEECH_PROVIDER": "mock", "SARVAM_API_KEY": "", **values})


def test_mock_is_the_default_and_is_refused_in_production() -> None:
    assert isinstance(build_speech_provider(settings()), MockSpeechProvider)
    assert isinstance(build_speech_synthesizer(settings()), MockSpeechSynthesizer)
    with pytest.raises(SpeechConfigError, match="not allowed in production"):
        build_speech_provider(settings(SAATHI_ENV="production"))
    with pytest.raises(SpeechConfigError, match="not allowed in production"):
        build_speech_synthesizer(settings(SAATHI_ENV="production"))


def test_sarvam_needs_its_key() -> None:
    with pytest.raises(SpeechConfigError, match="needs SARVAM_API_KEY"):
        check_speech_settings(settings(SPEECH_PROVIDER="sarvam"))
    with pytest.raises(SpeechConfigError, match="needs SARVAM_API_KEY"):
        build_speech_provider(settings(SPEECH_PROVIDER="sarvam", SARVAM_API_KEY="   "))
    configured = settings(SPEECH_PROVIDER="sarvam", SARVAM_API_KEY=KEY, SAATHI_ENV="production")
    check_speech_settings(configured)
    assert isinstance(build_speech_provider(configured), SarvamSpeechProvider)
    assert isinstance(build_speech_synthesizer(configured), SarvamSynthesizer)


def test_the_api_refuses_to_start_with_sarvam_and_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from saathi_api import main

    monkeypatch.setattr(main, "get_settings", lambda: settings(SPEECH_PROVIDER="sarvam"))
    with pytest.raises(SpeechConfigError, match="needs SARVAM_API_KEY"):
        main.create_app()


def test_tests_never_see_the_developers_sarvam_setup() -> None:
    from core.config import get_settings

    loaded = get_settings()
    assert loaded.speech_provider == "mock"
    assert loaded.sarvam_api_key.get_secret_value() == ""
