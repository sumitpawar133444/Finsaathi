"""Voice SOS (spec §6.9): transcribe a recording; the app shows the text for the user to confirm before POST /cases."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from db.models import User
from integrations.speech.provider import SpeechError, SpeechProvider, get_speech_provider
from saathi_api.auth import current_user
from saathi_api.routers.me import Language

router = APIRouter(prefix="/speech", tags=["speech"])

MAX_AUDIO_BYTES = 5 * 1024 * 1024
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


class TranscriptOut(BaseModel):
    text: str
    language: str
    provider: str


@router.post("/transcribe")
def transcribe(
    user: Annotated[User, Depends(current_user)],
    speech: Annotated[SpeechProvider, Depends(get_speech_provider)],
    audio: Annotated[UploadFile, File(description="Up to 5 MB: m4a/aac, wav, webm or ogg")],
    language_hint: Annotated[Language | None, Form()] = None,
) -> TranscriptOut:
    mime = (audio.content_type or "").split(";")[0].strip().lower()
    if mime not in AUDIO_TYPES:
        raise HTTPException(status_code=415, detail="Send the recording as m4a, aac, wav, webm or ogg.")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="The recording is too long. Keep it under a minute.")
    try:
        result = speech.transcribe(data, mime_type=mime, language_hint=language_hint or user.language)
    except SpeechError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return TranscriptOut(text=result.text, language=result.language, provider=result.provider)
