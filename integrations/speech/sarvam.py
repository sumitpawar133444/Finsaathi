"""Sarvam AI speech adapters (M15): speech to text (Saaras) and text to speech (Bulbul) over Sarvam's REST API.

Built from Sarvam's official API reference, read on 2026-11-15:
  - Speech to text:   https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe
  - Text to speech:   https://docs.sarvam.ai/api-reference-docs/text-to-speech/convert
  - Errors, retries:  https://docs.sarvam.ai/api/getting-started/errors-troubleshooting

Both calls authenticate with the `api-subscription-key` header (Sarvam answers a bad key with 403, not 401).
Speech to text is multipart (`file`, `model`, `language_code`) and returns `transcript` and `language_code`; text to
speech is JSON (`text`, `language_code`, optional `model`, `speaker`, `output_audio_codec`) and returns base64
`audios`. Retries follow the errors page: only 429 (except an exhausted seat budget), 500, 502 and 503, plus a
connection that never reached Sarvam; never 400, 402, 403 or 422, and never a read timeout (Sarvam may already have
done, and billed, the work).

Neither the audio, the text, the transcript nor the key is ever logged: failures log the status, Sarvam's error
code and its request id only.
"""

from __future__ import annotations

import base64
import binascii
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from integrations.speech.provider import (
    SpeechAudio,
    SpeechAuthError,
    SpeechError,
    SpeechRateLimited,
    SpeechUnavailable,
    SpeechUnsupportedAudio,
    Transcript,
    wav_seconds,
)

log = logging.getLogger(__name__)

AUTH_HEADER = "api-subscription-key"
STT_PATH = "/speech-to-text"
TTS_PATH = "/text-to-speech"

# Speech to text `language_code` values. "unknown" asks Sarvam to detect the language.
STT_LANGUAGE_CODES = frozenset(
    {
        *("unknown", "hi-IN", "bn-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN", "en-IN"),
        *("gu-IN", "as-IN", "ur-IN", "ne-IN", "kok-IN", "ks-IN", "sd-IN", "sa-IN", "sat-IN", "mni-IN", "brx-IN"),
        *("mai-IN", "doi-IN"),
    }
)
# Text to speech `language_code` values.
TTS_LANGUAGE_CODES = frozenset(
    {"bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN"}
)

# The app's language as a recognition hint. English screens are also used by Hinglish speakers, so "en" (and
# "hinglish") let Sarvam detect the language rather than forcing English recognition on mixed speech.
STT_HINT = {"en": "unknown", "hinglish": "unknown", "hi": "hi-IN", "mr": "mr-IN"}
TTS_LANGUAGE = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN", "hinglish": "hi-IN"}
APP_LANGUAGE = {"en-IN": "en", "hi-IN": "hi", "mr-IN": "mr"}

FILENAMES = {
    "audio/mp4": "voice.m4a",
    "audio/m4a": "voice.m4a",
    "audio/x-m4a": "voice.m4a",
    "audio/aac": "voice.aac",
    "audio/wav": "voice.wav",
    "audio/x-wav": "voice.wav",
    "audio/webm": "voice.webm",
    "audio/ogg": "voice.ogg",
    "audio/mpeg": "voice.mp3",
}
CODEC_MIME = {"wav": "audio/wav", "mp3": "audio/mpeg"}

RETRY_STATUSES = frozenset({429, 500, 502, 503})
# A 429 that waiting does not clear.
NO_RETRY_CODES = frozenset({"seat_budget_exhausted_error"})
# Longest Retry-After we wait out inside one request; beyond it the user is told to try again.
MAX_RETRY_WAIT_SECONDS = 4.0
MAX_TRANSCRIPT_CHARS = 2000


@dataclass(frozen=True)
class SarvamConfig:
    api_key: str = field(repr=False)
    base_url: str = "https://api.sarvam.ai"
    stt_model: str = "saaras:v4"
    # Empty: Sarvam's default model and speaker (bulbul:v3 and shubh when this was written).
    tts_model: str = ""
    tts_speaker: str = ""
    # TODO(verify): the response field says "WAV format" even though output_audio_codec offers mp3; wav is the default.
    tts_codec: Literal["wav", "mp3"] = "wav"
    timeout_seconds: float = 20.0
    max_retries: int = 2
    # The REST endpoint is for clips under 30 seconds (longer ones need the Batch API).
    # TODO(verify): the docs do not say whether longer REST uploads are rejected or cut; we refuse WAVs over the cap.
    max_audio_seconds: float = 30.0
    # bulbul:v2 takes 1500 characters, v3 and v4-flash 2500: the lower cap works with every model.
    tts_max_chars: int = 1500


class _SarvamClient:
    def __init__(self, config: SarvamConfig, http: httpx.Client | None, sleep: Callable[[float], None]) -> None:
        if not config.api_key:
            raise ValueError("Sarvam needs an API key")
        self._config = config
        self._http = http or httpx.Client(timeout=httpx.Timeout(config.timeout_seconds, connect=5.0))
        self._sleep = sleep

    def post(self, path: str, operation: Literal["stt", "tts"], **request: Any) -> dict[str, Any]:
        url = self._config.base_url.rstrip("/") + path
        headers = {AUTH_HEADER: self._config.api_key}
        attempt = 0
        while True:
            started = time.monotonic()
            try:
                response = self._http.post(url, headers=headers, **request)
            except (httpx.ConnectError, httpx.ConnectTimeout) as error:
                # The request never reached Sarvam, so sending it again cannot do the work twice.
                if attempt < self._config.max_retries:
                    attempt += 1
                    self._sleep(_backoff(attempt))
                    continue
                log.warning("sarvam unreachable", extra={"operation": operation, "error_type": type(error).__name__})
                raise SpeechUnavailable() from None
            except httpx.TimeoutException as error:
                log.warning("sarvam timed out", extra={"operation": operation, "error_type": type(error).__name__})
                raise SpeechUnavailable() from None
            except httpx.HTTPError as error:
                log.warning("sarvam request failed", extra={"operation": operation, "error_type": type(error).__name__})
                raise SpeechUnavailable() from None
            elapsed_ms = round((time.monotonic() - started) * 1000)
            if response.is_success:
                try:
                    payload = response.json()
                except ValueError:
                    payload = None
                if not isinstance(payload, dict):
                    log.warning("sarvam sent an unreadable response", extra={"operation": operation})
                    raise SpeechUnavailable()
                log.info(
                    "sarvam ok",
                    extra={
                        "operation": operation,
                        "status": response.status_code,
                        "elapsed_ms": elapsed_ms,
                        "sarvam_request_id": payload.get("request_id"),
                        "attempts": attempt + 1,
                    },
                )
                return payload
            code, request_id = _error_details(response)
            log.warning(
                "sarvam error",
                extra={
                    "operation": operation,
                    "status": response.status_code,
                    "error_code": code,
                    "sarvam_request_id": request_id,
                    "elapsed_ms": elapsed_ms,
                    "attempt": attempt + 1,
                },
            )
            retry_after = _retry_after(response)
            if (
                response.status_code in RETRY_STATUSES
                and code not in NO_RETRY_CODES
                and attempt < self._config.max_retries
                and (retry_after is None or retry_after <= MAX_RETRY_WAIT_SECONDS)
            ):
                attempt += 1
                self._sleep(retry_after if retry_after is not None else _backoff(attempt))
                continue
            raise _mapped(response.status_code, code, operation, retry_after)


def _backoff(attempt: int) -> float:
    return float(min(0.5 * 2 ** (attempt - 1), MAX_RETRY_WAIT_SECONDS))


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return max(0.0, float(response.headers.get("retry-after", "")))
    except ValueError:
        return None


def _error_details(response: httpx.Response) -> tuple[str | None, str | None]:
    try:
        body = response.json()
    except ValueError:
        return None, None
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return None, None
    code, request_id = error.get("code"), error.get("request_id")
    return (code if isinstance(code, str) else None), (request_id if isinstance(request_id, str) else None)


def _mapped(status: int, code: str | None, operation: str, retry_after: float | None) -> SpeechError:
    if status in (401, 403):
        return SpeechAuthError()
    if status == 429 and code not in NO_RETRY_CODES:
        return SpeechRateLimited(retry_after=max(1, round(retry_after or 5)))
    if status in (400, 413, 415, 422):
        if operation == "stt":
            return SpeechUnsupportedAudio(
                "Saathi couldn't process this recording. Keep it under 30 seconds and try again."
            )
        return SpeechError("Saathi couldn't read this message aloud.")
    # 402 (out of credit), an exhausted seat budget, 5xx after retries, anything unexpected.
    return SpeechUnavailable()


def app_language(detected: str | None, hint: str | None) -> str:
    """Sarvam's detected BCP-47 code as the app's language (en, hi, mr, hinglish), or the code itself."""
    if hint == "hinglish" and detected in (None, "hi-IN", "en-IN"):
        return "hinglish"
    if detected in APP_LANGUAGE:
        return APP_LANGUAGE[detected]
    return detected or hint or "en"


class SarvamSpeechProvider:
    name = "sarvam"
    external = True

    def __init__(
        self,
        config: SarvamConfig,
        *,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config
        self._client = _SarvamClient(config, http, sleep)

    def transcribe(self, audio: bytes, *, mime_type: str, language_hint: str | None = None) -> Transcript:
        if not audio:
            raise SpeechUnsupportedAudio("The recording is empty.")
        seconds = wav_seconds(audio)
        if seconds is not None and seconds > self._config.max_audio_seconds:
            raise SpeechUnsupportedAudio(
                f"The recording is too long. Keep it under {int(self._config.max_audio_seconds)} seconds."
            )
        language_code = STT_HINT.get(language_hint or "", language_hint or "unknown")
        if language_code not in STT_LANGUAGE_CODES:
            language_code = "unknown"
        payload = self._client.post(
            STT_PATH,
            "stt",
            files={"file": (FILENAMES.get(mime_type, "voice.wav"), audio, mime_type)},
            data={"model": self._config.stt_model, "language_code": language_code},
        )
        transcript = payload.get("transcript")
        if not isinstance(transcript, str):
            log.warning("sarvam sent no transcript field", extra={"operation": "stt"})
            raise SpeechUnavailable()
        text = transcript.strip()[:MAX_TRANSCRIPT_CHARS]
        if not text:
            raise SpeechUnsupportedAudio("Saathi didn't catch any words. Try again a little closer to the phone.")
        detected = payload.get("language_code")
        detected = detected if isinstance(detected, str) and detected else None
        return Transcript(text, app_language(detected, language_hint), self.name, detected)


class SarvamSynthesizer:
    name = "sarvam"
    external = True

    def __init__(
        self,
        config: SarvamConfig,
        *,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._config = config
        self._client = _SarvamClient(config, http, sleep)
        self.max_chars = config.tts_max_chars

    def synthesize(self, text: str, *, language: str) -> SpeechAudio:
        text = text.strip()
        if not text:
            raise SpeechError("There is nothing to read aloud.")
        if len(text) > self.max_chars:
            raise SpeechError(f"Saathi can read up to {self.max_chars} characters at a time.")
        language_code = TTS_LANGUAGE.get(language, language)
        if language_code not in TTS_LANGUAGE_CODES:
            raise SpeechError("Read-aloud isn't available in this language yet.")
        body: dict[str, Any] = {
            "text": text,
            "language_code": language_code,
            "output_audio_codec": self._config.tts_codec,
        }
        if self._config.tts_model:
            body["model"] = self._config.tts_model
        if self._config.tts_speaker:
            body["speaker"] = self._config.tts_speaker
        payload = self._client.post(TTS_PATH, "tts", json=body)
        audios = payload.get("audios")
        if not isinstance(audios, list) or not audios or not isinstance(audios[0], str) or not audios[0]:
            log.warning("sarvam sent no audio", extra={"operation": "tts"})
            raise SpeechUnavailable()
        try:
            audio = base64.b64decode(audios[0], validate=True)
        except (binascii.Error, ValueError):
            log.warning("sarvam sent audio that is not base64", extra={"operation": "tts"})
            raise SpeechUnavailable() from None
        return SpeechAudio(audio, CODEC_MIME[self._config.tts_codec], self.name)
