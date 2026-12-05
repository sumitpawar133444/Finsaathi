"""A synthetic smoke set, so the pipeline can run before volunteers record: the scripted lines spoken by Gemini
text-to-speech voices (as speakers "tts-<voice>", marked synthetic), and synthetic noise beds. Reports from it say
"synthetic smoke run" and are never published as the benchmark.
"""

from __future__ import annotations

import io
import math
import random
import re
import wave
from array import array
from pathlib import Path
from typing import Any

import yaml

from voice_bench import audio
from voice_bench.dataset import Item

# gemini-3.8-flash-tts speaks any style instruction aloud (tried "Say this ...:", "[speaking fast] ..." and a system
# instruction, which it refuses), so lines go in as plain text. "fast" is approximated by speeding the audio up;
# "emotional" cannot be acted by TTS and is plain speech here: real volunteers bring that.
FAST_FACTOR = 1.3
CHATTER = [
    ("en", "Did you get the reports from the lab yet? The doctor said we should wait near the counter."),
    ("hi", "भैया, कैंटीन किधर है? हम सुबह से यहाँ बैठे हैं और अभी तक नंबर नहीं आया।"),
    ("mr", "आज खूप गर्दी आहे, डॉक्टर अजून आलेले नाहीत, आपण थोडा वेळ थांबूया."),
    ("hinglish", "Haan bhai, main parking mein hoon, bas paanch minute mein upar aata hoon."),
    ("en", "Please take a token from the machine and sit in the waiting area until your number is called."),
    ("hi", "दवाई की पर्ची कहाँ जमा करनी है? मुझे फार्मेसी का रास्ता बता दीजिए।"),
]


def _wav_bytes(data: bytes, mime: str) -> bytes:
    """Gemini TTS answers WAV (express key) or raw L16 PCM with the rate in the MIME type (Vertex)."""
    if mime.startswith("audio/wav") or data[:4] == b"RIFF":
        return data
    rate = int(m.group(1)) if (m := re.search(r"rate=(\d+)", mime)) else 24000
    out = io.BytesIO()
    with wave.open(out, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(data)
    return out.getvalue()


class Speaker:
    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def say(self, text: str, voice: str) -> bytes:
        from google.genai import types

        response = self.client.models.generate_content(
            model=self.model,
            contents=text,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))
                ),
            ),
        )
        part = response.candidates[0].content.parts[0]
        return _wav_bytes(part.inline_data.data, part.inline_data.mime_type or "")


def synthesize_lines(speaker: Speaker, items: list[Item], voices: list[str], data: Path, force: bool = False) -> int:
    made = 0
    for voice in voices:
        folder = data / "recordings" / f"tts-{voice.lower()}"
        folder.mkdir(parents=True, exist_ok=True)
        for item in items:
            path = folder / f"{item.id}.wav"
            if force or not path.exists():
                path.write_bytes(speaker.say(item.text, voice))
                if item.style == "fast":
                    _speed_up(path, FAST_FACTOR)
                made += 1
            if item.barge_in:
                barge = folder / f"{item.id}.barge.wav"
                if force or not barge.exists():
                    barge.write_bytes(speaker.say(item.barge_in, voice))
                    made += 1
    _register_speakers(data, [f"tts-{v.lower()}" for v in voices])
    return made


def _speed_up(path: Path, factor: float) -> None:
    clip = audio.read_wav(path)
    audio.write_wav(path, audio.Clip(audio.resample(clip.samples, round(audio.RATE * factor), audio.RATE)))


def _register_speakers(data: Path, ids: list[str]) -> None:
    path = data / "speakers.yaml"
    current = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    speakers = list((current or {}).get("speakers", []))
    known = {s["id"] for s in speakers}
    for speaker_id in ids:
        if speaker_id not in known:
            speakers.append({"id": speaker_id, "consent": True, "synthetic": True, "note": "Gemini TTS voice"})
    path.write_text(yaml.safe_dump({"speakers": speakers}, allow_unicode=True, sort_keys=False), encoding="utf-8")


# --- synthetic noise beds ---------------------------------------------------------------------------------------

SECONDS = 30


def _pink(rng: random.Random, count: int, level: float) -> list[float]:
    """Pink-ish noise (Paul Kellet's filter): ventilation and room hum."""
    b0 = b1 = b2 = 0.0
    out = []
    for _ in range(count):
        white = rng.uniform(-1, 1)
        b0 = 0.99765 * b0 + white * 0.0990460
        b1 = 0.96300 * b1 + white * 0.2965164
        b2 = 0.57000 * b2 + white * 1.0526913
        out.append((b0 + b1 + b2 + white * 0.1848) * level)
    return out


def _brown(rng: random.Random, count: int, level: float) -> list[float]:
    """Brown noise: the low rumble of traffic."""
    value, out = 0.0, []
    for _ in range(count):
        value = 0.998 * value + rng.uniform(-1, 1)
        out.append(value * level / 12)
    return out


def _tone(signal: list[float], start: int, ms: int, freqs: tuple[float, ...], level: float) -> None:
    for i in range(min(len(signal) - start, audio.RATE * ms // 1000)):
        signal[start + i] += level * sum(math.sin(2 * math.pi * f * i / audio.RATE) for f in freqs) / len(freqs)


def _babble(clips: list[audio.Clip], count: int, rng: random.Random, level: float) -> list[float]:
    out = [0.0] * count
    for clip in clips:
        if not clip.samples:
            continue
        offset = rng.randrange(len(clip.samples))
        scale = level / max(1.0, audio.rms(clip.samples))
        for i in range(count):
            out[i] += clip.samples[(offset + i) % len(clip.samples)] * scale
    return out


def _clip(signal: list[float]) -> audio.Clip:
    return audio.Clip(array("h", (max(-32768, min(32767, int(v))) for v in signal)))


def synthesize_noise(speaker: Speaker | None, voices: list[str], data: Path, force: bool = False) -> list[str]:
    folder = data / "noise"
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261202)
    count = audio.RATE * SECONDS
    chatter: list[audio.Clip] = []
    if speaker is not None:
        for index, (_, line) in enumerate(CHATTER):
            raw = speaker.say(line, voices[index % len(voices)])
            path = folder / f".chatter-{index}.wav"
            path.write_bytes(raw)
            chatter.append(audio.read_wav(path))
            path.unlink()
    made = []
    beds: dict[str, list[float]] = {}
    traffic = _brown(rng, count, 2500)
    for start in range(audio.RATE * 3, count, audio.RATE * 7):
        _tone(traffic, start, 450, (400.0, 500.0), 2200)
    beds["traffic"] = traffic
    room = _babble(chatter, count, rng, 1800) if chatter else _pink(rng, count, 1800)
    beds["crowded_room"] = [a + b for a, b in zip(room, _pink(rng, count, 600), strict=True)]
    corridor = _babble(chatter[:3], count, rng, 900) if chatter else [0.0] * count
    corridor = [a + b for a, b in zip(corridor, _pink(rng, count, 900), strict=True)]
    for start in range(audio.RATE, count, audio.RATE * 3 // 2):
        _tone(corridor, start, 150, (1000.0,), 1500)
    beds["hospital_corridor"] = corridor
    for name, signal in beds.items():
        path = folder / f"{name}.wav"
        if force or not path.exists():
            audio.write_wav(path, _clip(signal))
            made.append(name)
    marks = folder / "noise.yaml"
    meta = yaml.safe_load(marks.read_text(encoding="utf-8")) if marks.exists() else {}
    meta = meta or {}
    for name in made:
        meta[name] = {"synthetic": True, "source": "voice_bench synthesize (generated; replace with a recording)"}
    marks.write_text(yaml.safe_dump(meta, sort_keys=True), encoding="utf-8")
    return made
