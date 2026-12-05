"""16 kHz mono PCM16 in pure Python: read, resample, find where speech ends, mix noise at a given SNR, frame.

The gateway takes 16 kHz, 16-bit little-endian mono frames (G1), so every recording and noise bed is brought to that.
SNR is measured over the speech itself (its voiced frames), so "10 dB" means the same thing for a soft and a loud
speaker.
"""

from __future__ import annotations

import math
import random
import sys
import wave
from array import array
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

RATE = 16_000
_MAX = 32767


@dataclass(frozen=True)
class Clip:
    samples: array[int]  # array("h"), 16 kHz mono
    rate: int = RATE

    @property
    def ms(self) -> int:
        return len(self.samples) * 1000 // self.rate


def _le(samples: array[int]) -> bytes:
    if sys.byteorder == "big":
        samples = array("h", samples)
        samples.byteswap()
    return samples.tobytes()


def read_wav(path: Path) -> Clip:
    """A 16-bit PCM WAV as 16 kHz mono (channels averaged, linear resampling)."""
    with wave.open(str(path), "rb") as handle:
        if handle.getsampwidth() != 2:
            raise ValueError(f"{path.name}: only 16-bit PCM WAV is supported")
        channels, rate = handle.getnchannels(), handle.getframerate()
        raw = array("h", handle.readframes(handle.getnframes()))
    if sys.byteorder == "big":
        raw.byteswap()
    if channels > 1:
        raw = array("h", (sum(raw[i : i + channels]) // channels for i in range(0, len(raw), channels)))
    return Clip(resample(raw, rate, RATE))


def write_wav(path: Path, clip: Clip) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(clip.rate)
        handle.writeframes(_le(clip.samples))


def resample(samples: array[int], source: int, target: int = RATE) -> array[int]:
    if source == target or not samples:
        return array("h", samples)
    count = max(1, round(len(samples) * target / source))
    step = (len(samples) - 1) / max(1, count - 1)
    out = array("h", bytes(2 * count))
    for i in range(count):
        position = i * step
        left = int(position)
        right = min(left + 1, len(samples) - 1)
        frac = position - left
        out[i] = int(samples[left] + (samples[right] - samples[left]) * frac)
    return out


def rms(samples: array[int]) -> float:
    return math.sqrt(sum(s * s for s in samples) / len(samples)) if samples else 0.0


def speech_bounds(clip: Clip, floor_dbfs: float = -45.0, frame_ms: int = 20) -> tuple[int, int]:
    """Where speech starts and ends, in samples: frames within 30 dB of the loudest frame and above the floor."""
    size = clip.rate * frame_ms // 1000
    levels = [rms(clip.samples[i : i + size]) for i in range(0, len(clip.samples), size)]
    if not levels or max(levels) == 0:
        return 0, 0
    threshold = max(max(levels) * 10 ** (-30 / 20), _MAX * 10 ** (floor_dbfs / 20))
    voiced = [i for i, level in enumerate(levels) if level >= threshold]
    if not voiced:
        return 0, 0
    return voiced[0] * size, min(len(clip.samples), (voiced[-1] + 1) * size)


def speech_rms(clip: Clip, floor_dbfs: float = -45.0) -> float:
    start, end = speech_bounds(clip, floor_dbfs)
    return rms(clip.samples[start:end])


def noise_stream(bed: Clip | None, gain: float, offset: int = 0) -> Iterator[int]:
    """The noise bed looped forever from `offset`, scaled by `gain`; silence with no bed."""
    if bed is None or not bed.samples:
        while True:
            yield 0
    position = offset % len(bed.samples)
    while True:
        yield int(bed.samples[position] * gain)
        position = (position + 1) % len(bed.samples)


def noise_gain(speech: Clip, bed: Clip | None, snr_db: float | None, floor_dbfs: float = -45.0) -> float:
    """The factor that puts the bed `snr_db` below the speech (over the speech's voiced part)."""
    if bed is None or snr_db is None:
        return 0.0
    noise_level = rms(bed.samples)
    if noise_level == 0:
        return 0.0
    return speech_rms(speech, floor_dbfs) / (noise_level * 10 ** (snr_db / 20))


def mixed(speech: Clip, noise: Iterator[int]) -> array[int]:
    out = array("h", bytes(2 * len(speech.samples)))
    for i, sample in enumerate(speech.samples):
        out[i] = max(-_MAX - 1, min(_MAX, sample + next(noise)))
    return out


def background(noise: Iterator[int], ms: int) -> array[int]:
    return array("h", (max(-_MAX - 1, min(_MAX, next(noise))) for _ in range(RATE * ms // 1000)))


def frames(samples: array[int], frame_ms: int) -> list[bytes]:
    size = RATE * frame_ms // 1000
    data = _le(samples)
    step = size * 2
    return [data[i : i + step] for i in range(0, len(data), step)]


def measured_snr(speech: Clip, noise: array[int], floor_dbfs: float = -45.0) -> float:
    return 20 * math.log10(speech_rms(speech, floor_dbfs) / rms(noise)) if rms(noise) else math.inf


def white_noise(ms: int, seed: int = 7, level: int = 3000) -> Clip:
    """White noise (tests)."""
    rng = random.Random(seed)
    return Clip(array("h", (int(rng.gauss(0, level)) for _ in range(RATE * ms // 1000))))
