"""Voice (spec §6.9, M15): transcribe a recording for the user to confirm, and read Saathi's text aloud.

Consent: when the provider sends data off Saathi's servers (Sarvam AI), every request must carry
`consent_to_process_voice=true`. The apps ask once, explaining that the audio or text goes to Sarvam AI for
processing and is not stored, remember the answer on the device and send it with each request; Settings withdraws
it. Nothing is stored here either: the audio or text goes to the provider and the result comes straight back. Each
call is audited with who, purpose, provider and size, never the content.

Read-aloud is for text the user can already see (Saathi's replies, the plan summary, their own words). The rule that
keeps it from being a general text-to-speech service: a character cap, a per-user rate limit
(config/rules/rate_limits.yaml), and identifiers Saathi never needs to say aloud (emails, UPI handles, Aadhaar- and
PAN-like numbers, long account numbers, tokens) are dropped before the text leaves.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from core.config import get_settings
from core.gateway.audit import append_audit
from core.security.pii import PATTERNS
from core.security.rate_limit import limiter, limits
from db.models import User
from integrations.speech.factory import get_speech_provider, get_speech_synthesizer
from integrations.speech.provider import (
    SpeechError,
    SpeechProvider,
    SpeechRateLimited,
    SpeechSynthesizer,
    SpeechUnavailable,
    wav_seconds,
)
from saathi_api.auth import current_user
from saathi_api.deps import get_session
from saathi_api.routers.me import Language

log = logging.getLogger(__name__)

router = APIRouter(prefix="/speech", tags=["speech"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]

MAX_AUDIO_BYTES = 5 * 1024 * 1024
# The longest text the API takes; the synthesizer may allow less (its `max_chars`).
MAX_SPEAK_CHARS = 1500
AUDIO_TYPES = (
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/aac",
    "audio/wav",
    "audio/x-wav",
    "audio/webm",
    "audio/ogg",
)
NOT_SPOKEN = ("TOKEN", "EMAIL", "UPI", "AADHAAR", "PAN", "NUMBER")
CONSENT_MESSAGE = "Allow Saathi to send this to Sarvam AI for voice processing first."


class TranscriptOut(BaseModel):
    text: str
    language: str
    provider: str
    # BCP-47 code the provider detected (e.g. "hi-IN"); null for the mock or when it could not tell.
    language_code: str | None = None


class SpeakIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_SPEAK_CHARS)
    language: Language
    consent_to_process_voice: bool = False


def _unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail={"code": "voice_unavailable", "message": str(SpeechUnavailable())})


def speech_provider() -> SpeechProvider:
    try:
        return get_speech_provider()
    except SpeechError as error:
        log.error("speech provider not configured", extra={"reason": str(error)})
        raise _unavailable() from None


def speech_synthesizer() -> SpeechSynthesizer:
    try:
        return get_speech_synthesizer()
    except SpeechError as error:
        log.error("speech synthesizer not configured", extra={"reason": str(error)})
        raise _unavailable() from None


def _require_consent(external: bool, consent: bool) -> None:
    if external and not consent:
        raise HTTPException(status_code=403, detail={"code": "voice_consent_required", "message": CONSENT_MESSAGE})


def _limit(user: User, name: str) -> None:
    if get_settings().rate_limits_enabled:
        limiter.hit(f"{name}:{user.id}", limits()[name])


def _failure(error: SpeechError, code: str) -> HTTPException:
    if isinstance(error, SpeechRateLimited):
        return HTTPException(
            status_code=429,
            detail={"code": "voice_busy", "message": str(error), "retry_after": error.retry_after},
            headers={"Retry-After": str(error.retry_after)},
        )
    if isinstance(error, SpeechUnavailable):
        return _unavailable()
    return HTTPException(status_code=422, detail={"code": code, "message": str(error)})


def _audit(session: Session, user: User, action: str, provider: str, payload: dict[str, Any]) -> None:
    append_audit(session, action=action, actor_user_id=user.id, tool=f"speech.{provider}", payload=payload)


def speakable(text: str) -> str:
    for kind in NOT_SPOKEN:
        text = PATTERNS[kind].sub(" ", text)
    return " ".join(text.split())


@router.post("/transcribe")
def transcribe(
    session: SessionDep,
    user: UserDep,
    speech: Annotated[SpeechProvider, Depends(speech_provider)],
    audio: Annotated[UploadFile, File(description="Up to 5 MB and 30 seconds: m4a/aac, wav, webm or ogg")],
    language_hint: Annotated[Language | None, Form()] = None,
    consent_to_process_voice: Annotated[bool, Form()] = False,
) -> TranscriptOut:
    mime = (audio.content_type or "").split(";")[0].strip().lower()
    if mime not in AUDIO_TYPES:
        raise HTTPException(status_code=415, detail="Send the recording as m4a, aac, wav, webm or ogg.")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="The recording is too long. Keep it under 30 seconds.")
    _require_consent(speech.external, consent_to_process_voice)
    _limit(user, "speech_transcribe_per_user")
    hint = language_hint or user.language
    facts: dict[str, Any] = {
        "purpose": "voice_input",
        "provider": speech.name,
        "consent": "per_request" if speech.external else "not_needed",
        "bytes": len(data),
        "seconds": wav_seconds(data),
        "mime_type": mime,
    }
    try:
        result = speech.transcribe(data, mime_type=mime, language_hint=hint)
    except SpeechError as error:
        _audit(session, user, "speech.transcribe", speech.name, {**facts, "outcome": type(error).__name__})
        session.commit()
        raise _failure(error, "voice_unsupported_audio") from None
    _audit(session, user, "speech.transcribe", speech.name, {**facts, "outcome": "ok"})
    return TranscriptOut(
        text=result.text, language=result.language, provider=result.provider, language_code=result.language_code
    )


@router.post(
    "/speak",
    response_class=Response,
    responses={200: {"content": {"audio/wav": {}, "audio/mpeg": {}}, "description": "The spoken text"}},
)
def speak(
    body: SpeakIn,
    session: SessionDep,
    user: UserDep,
    synthesizer: Annotated[SpeechSynthesizer, Depends(speech_synthesizer)],
) -> Response:
    _require_consent(synthesizer.external, body.consent_to_process_voice)
    text = speakable(body.text)
    if not text:
        raise HTTPException(status_code=422, detail={"code": "voice_nothing_to_say", "message": "Nothing to read."})
    if len(text) > synthesizer.max_chars:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "voice_text_too_long",
                "message": f"Read-aloud takes up to {synthesizer.max_chars} characters.",
            },
        )
    _limit(user, "speech_speak_per_user")
    facts: dict[str, Any] = {
        "purpose": "read_aloud",
        "provider": synthesizer.name,
        "consent": "per_request" if synthesizer.external else "not_needed",
        "chars": len(text),
        "language": body.language,
    }
    try:
        result = synthesizer.synthesize(text, language=body.language)
    except SpeechError as error:
        _audit(session, user, "speech.speak", synthesizer.name, {**facts, "outcome": type(error).__name__})
        session.commit()
        raise _failure(error, "voice_cannot_speak") from None
    _audit(session, user, "speech.speak", synthesizer.name, {**facts, "bytes": len(result.audio), "outcome": "ok"})
    return Response(
        content=result.audio,
        media_type=result.mime_type,
        headers={"Cache-Control": "no-store", "X-Speech-Provider": result.provider},
    )
