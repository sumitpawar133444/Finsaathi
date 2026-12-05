"""Per-session Live API settings: voice activity detection, barge-in, transcription and voice."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, TypeVar

from google.adk.agents.run_config import RunConfig
from google.genai import types

from gemini.settings import GeminiSettings, Sensitivity

INPUT_MIME_TYPE = "audio/pcm;rate=16000"
INPUT_SAMPLE_RATE = 16_000
# The Live API's documented output; the gateway announces any other rate it actually receives.
OUTPUT_SAMPLE_RATE = 24_000

VadMode = Literal["auto", "manual"]
T = TypeVar("T")

# Words the transcriber should expect (Live API custom_vocabulary). Synthetic and generic only.
VOCABULARY = [
    "Aai",
    "Baba",
    "Aaji",
    "Ajoba",
    "Mummy",
    "Papa",
    "Didi",
    "Bhaiya",
    "Sasubai",
    "Saasu",
    "Sasur",
    "lakh",
    "crore",
    "cashless",
    "pre-authorisation",
    "pre-auth",
    "TPA",
    "Ayushman Bharat",
    "PM-JAY",
    "Paytm",
    "UPI",
    "Saathi",
]

_START = {"low": types.StartSensitivity.START_SENSITIVITY_LOW, "high": types.StartSensitivity.START_SENSITIVITY_HIGH}
_END = {"low": types.EndSensitivity.END_SENSITIVITY_LOW, "high": types.EndSensitivity.END_SENSITIVITY_HIGH}


class OptionsError(ValueError):
    """A connection asked for settings the gateway does not accept. The message is safe to show."""


@dataclass(frozen=True)
class VoiceOptions:
    vad: VadMode
    start_sensitivity: Sensitivity
    end_sensitivity: Sensitivity
    prefix_padding_ms: int | None
    silence_ms: int | None


_VAD_MODES: dict[str, VadMode] = {"auto": "auto", "manual": "manual"}
_SENSITIVITIES: dict[str, Sensitivity] = {"default": "default", "low": "low", "high": "high"}


def _choice(query: Mapping[str, str], name: str, allowed: dict[str, T], default: str) -> T:
    value = query.get(name, default)
    if value not in allowed:
        raise OptionsError(f"{name} must be one of {', '.join(allowed)}")
    return allowed[value]


def options_from(settings: GeminiSettings, query: Mapping[str, str]) -> VoiceOptions:
    """Server defaults, overridden by the connection's query (`vad`, `vad_start`, `vad_end`) when it asks.

    `vad=manual` is push-to-talk: the client sends activity_start/activity_end itself.
    """
    return VoiceOptions(
        vad=_choice(query, "vad", _VAD_MODES, "auto"),
        start_sensitivity=_choice(query, "vad_start", _SENSITIVITIES, settings.voice_vad_start_sensitivity),
        end_sensitivity=_choice(query, "vad_end", _SENSITIVITIES, settings.voice_vad_end_sensitivity),
        prefix_padding_ms=settings.voice_vad_prefix_padding_ms,
        silence_ms=settings.voice_vad_silence_ms,
    )


def build_run_config(settings: GeminiSettings, options: VoiceOptions) -> RunConfig:
    activity_detection = types.AutomaticActivityDetection(
        disabled=options.vad == "manual",
        start_of_speech_sensitivity=_START.get(options.start_sensitivity),
        end_of_speech_sensitivity=_END.get(options.end_sensitivity),
        prefix_padding_ms=options.prefix_padding_ms,
        silence_duration_ms=options.silence_ms,
    )
    speech_config = None
    if settings.voice_name:
        speech_config = types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=settings.voice_name)
            )
        )
    # No language_code: gemini-3.8-live switches language mid-session; the system instruction limits it to
    # English, Hindi, Marathi and Hinglish. No enable_affective_dialog or proactivity: 3.8 Live rejects them and has
    # both on by default.
    return RunConfig(
        response_modalities=["AUDIO"],
        speech_config=speech_config,
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=activity_detection,
            # Barge-in: the user's speech cancels the reply in progress.
            activity_handling=types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS,
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(custom_vocabulary=VOCABULARY),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig() if settings.voice_session_resumption else None,
    )
