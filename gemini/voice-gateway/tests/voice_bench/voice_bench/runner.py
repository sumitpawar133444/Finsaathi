"""Run every recording under every condition through the gateway, score it, and write the reports."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import yaml

from voice_bench import audio, client, scoring
from voice_bench.dataset import Condition, Recording, Settings
from voice_bench.report import Row


@dataclass(frozen=True)
class Target:
    url: str
    headers: dict[str, str]
    subprotocols: list[str] | None = None


def load_beds(data: Path, names: set[str]) -> tuple[dict[str, audio.Clip], set[str]]:
    """The noise beds, and which of them are synthetic (data/noise/noise.yaml marks generated beds)."""
    folder = data / "noise"
    beds: dict[str, audio.Clip] = {}
    for name in sorted(names):
        path = folder / f"{name}.wav"
        if not path.exists():
            raise FileNotFoundError(f"noise bed {path} is missing (see bench.yaml noise_beds)")
        beds[name] = audio.read_wav(path)
    marks = folder / "noise.yaml"
    meta = yaml.safe_load(marks.read_text(encoding="utf-8")) if marks.exists() else {}
    synthetic = {name for name, info in (meta or {}).items() if (info or {}).get("synthetic")}
    return beds, synthetic


def _seed(*parts: str) -> int:
    return int(hashlib.sha256("|".join(parts).encode()).hexdigest()[:8], 16)


def _tail(noise: Iterator[int], frame_ms: int) -> Iterator[bytes]:
    while True:
        yield audio.frames(audio.background(noise, frame_ms), frame_ms)[0]


def build_plan(
    recording: Recording, condition: Condition, beds: dict[str, audio.Clip], settings: Settings
) -> client.Plan:
    speech = audio.read_wav(recording.path)
    bed = beds.get(condition.noise) if condition.noise else None
    seed = _seed(recording.speaker.id, recording.item.id, condition.label)
    gain = audio.noise_gain(speech, bed, condition.snr_db, settings.speech_floor_dbfs)
    noise = audio.noise_stream(bed, gain, offset=seed)
    lead = audio.background(noise, settings.lead_in_ms)
    opening = lead + audio.mixed(speech, noise)
    start, end = audio.speech_bounds(speech, settings.speech_floor_dbfs)
    frame_s = settings.frame_ms / 1000
    plan = client.Plan(
        frame_s=frame_s,
        opening=audio.frames(opening, settings.frame_ms),
        speech_start_s=(len(lead) + start) / audio.RATE,
        speech_end_s=(len(lead) + end) / audio.RATE,
        background=_tail(noise, settings.frame_ms),
        barge_after_s=settings.barge_in_after_ms / 1000,
    )
    if recording.barge_path is not None:
        cut_in = audio.read_wav(recording.barge_path)
        barge_noise = audio.noise_stream(bed, gain, offset=seed + 7919)
        b_start, b_end = audio.speech_bounds(cut_in, settings.speech_floor_dbfs)
        plan.barge = audio.frames(audio.mixed(cut_in, barge_noise), settings.frame_ms)
        plan.barge_speech_start_s, plan.barge_speech_end_s = b_start / audio.RATE, b_end / audio.RATE
    return plan


def score(
    recording: Recording, condition: Condition, outcome: client.Outcome, settings: Settings, synthetic: bool
) -> Row:
    expect = recording.item.expect
    heard = scoring.details(outcome.heard, expect, settings, with_intent=True)
    replied = outcome.reply.strip() != ""
    said = scoring.details(outcome.reply, expect, settings, with_intent=False)
    correct, others = scoring.readback_correct(outcome.reply, expect, settings, recording.item.readback)
    return Row(
        run_id=f"{recording.speaker.id}/{recording.item.id}/{condition.label}",
        item_id=recording.item.id,
        speaker=recording.speaker.id,
        synthetic=synthetic,
        language=recording.item.language,
        style=recording.item.style,
        condition=condition.label,
        noise=condition.noise or "none",
        level=condition.level,
        snr_db=condition.snr_db,
        status=outcome.status,
        latency_ms=outcome.latency_ms,
        cut_in=outcome.cut_in,
        server_latency_ms=outcome.server_latency_ms,
        server_speech_end_source=outcome.server_speech_end_source,
        heard_amount=heard.amount,
        heard_relation=heard.relation,
        heard_hospital=heard.hospital,
        heard_intent=heard.intent,
        readback_amount=said.amount if replied else (False if expect.amount is not None else None),
        readback_relation=said.relation if replied else (False if expect.relation else None),
        readback_hospital=said.hospital if replied else (False if expect.hospital else None),
        readback_correct=correct if replied else False,
        readback_other=" ".join(others),
        barge_interrupted=outcome.barge_interrupted,
        barge_in_ms=outcome.barge_in_ms,
        second_latency_ms=outcome.second_latency_ms,
        heard=outcome.heard,
        reply=outcome.reply,
        error=outcome.error,
    )


async def run_all(
    target: Target,
    recordings: list[Recording],
    conditions: list[Condition],
    beds: dict[str, audio.Clip],
    synthetic_beds: set[str],
    settings: Settings,
    *,
    concurrency: int = 1,
    on_row: Callable[[Row], None] = lambda _: None,
) -> list[Row]:
    gate = asyncio.Semaphore(concurrency)
    rows: list[Row] = []

    async def one(recording: Recording, condition: Condition) -> None:
        async with gate:
            plan = build_plan(recording, condition, beds, settings)
            outcome = await client.run(
                target.url,
                target.headers,
                plan,
                max_reply_wait_s=settings.max_reply_wait_s,
                subprotocols=target.subprotocols,
            )
            synthetic = recording.speaker.synthetic or (condition.noise in synthetic_beds)
            row = score(recording, condition, outcome, settings, synthetic)
            rows.append(row)
            on_row(row)

    await asyncio.gather(*(one(r, c) for r in recordings for c in conditions))
    order = {(r.speaker.id, r.item.id): i for i, r in enumerate(recordings)}
    rows.sort(key=lambda row: (order.get((row.speaker, row.item_id), 0), row.condition != "clean", row.condition))
    return rows
