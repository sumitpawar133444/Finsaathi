"""Manual smoke test of the real Sarvam AI integration (M15). Run it by hand only; tests never call Sarvam.

    $env:PYTHONPATH='.;services'; .\\.venv\\Scripts\\python.exe scripts\\sarvam_smoke.py

Reads SARVAM_API_KEY (and the other SARVAM_* settings) from the environment or the git-ignored .env, synthesizes a
short Hindi sentence with text to speech, transcribes that audio back with speech to text, and prints only the HTTP
status codes, sizes and the transcript. The key is never printed. Each run is two paid Sarvam requests.
"""

from __future__ import annotations

import sys

import httpx

from core.config import get_settings
from integrations.speech.factory import sarvam_config
from integrations.speech.provider import SpeechError
from integrations.speech.sarvam import SarvamSpeechProvider, SarvamSynthesizer

SENTENCE = "नमस्ते, मैं साथी हूँ। आपका प्लान तैयार है।"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    settings = get_settings().model_copy(update={"speech_provider": "sarvam"})
    try:
        config = sarvam_config(settings)
    except SpeechError as error:
        print(f"Not configured: {error}")
        return 2

    def show(response: httpx.Response) -> None:
        print(f"{response.request.method} {response.request.url.path} -> {response.status_code}")

    with httpx.Client(
        timeout=httpx.Timeout(config.timeout_seconds, connect=5.0), event_hooks={"response": [show]}
    ) as http:
        try:
            spoken = SarvamSynthesizer(config, http=http).synthesize(SENTENCE, language="hi")
            print(f"Synthesized {len(spoken.audio)} bytes of {spoken.mime_type}")
            heard = SarvamSpeechProvider(config, http=http).transcribe(
                spoken.audio, mime_type=spoken.mime_type, language_hint="hi"
            )
        except SpeechError as error:
            print(f"Failed: {type(error).__name__}: {error}")
            return 1
    print(f"Sent:       {SENTENCE}")
    print(f"Transcript: {heard.text}")
    print(f"Language:   {heard.language_code} ({heard.language})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
