"""Voice bench (G5): the scripts are scorable, audio mixing hits the target SNR, scoring and percentiles are right,
and a run goes through the real gateway WebSocket (with a scripted agent) end to end, barge-in included."""

from __future__ import annotations

import asyncio
import math
import socket
import sys
import threading
import time
import uuid
from array import array
from collections.abc import AsyncIterator, Iterator
from decimal import Decimal
from pathlib import Path

import pytest
import uvicorn
import yaml
from google.adk.agents.live_request_queue import LiveRequest, LiveRequestQueue
from google.adk.events import Event
from google.genai import types

BENCH = Path(__file__).resolve().parents[2] / "gemini" / "voice-gateway" / "tests" / "voice_bench"
sys.path.insert(0, str(BENCH))

from voice_bench import audio, client, dataset, report, runner, scoring  # noqa: E402

from tests.unit.test_voice_gateway import FakeAgent, FakeApprovals, audio_event, event, make_settings  # noqa: E402
from voice_gateway.limits import MemorySessions  # noqa: E402
from voice_gateway.main import create_app  # noqa: E402

SETTINGS = dataset.load_settings()
ITEMS = dataset.load_items(SETTINGS)


# --- the scripts ------------------------------------------------------------------------------------------------


def test_the_manifest_has_twenty_lines_per_language_and_a_stressed_set() -> None:
    for language in dataset.LANGUAGES:
        normal = [i for i in ITEMS if i.language == language and not i.stressed]
        stressed = {i.style for i in ITEMS if i.language == language and i.stressed}
        assert len(normal) == 20, language
        assert stressed == set(dataset.STRESSED), language


@pytest.mark.parametrize("item", ITEMS, ids=lambda i: i.id)
def test_every_line_is_scorable_from_its_own_words(item: dataset.Item) -> None:
    """If a line read perfectly could not score, the bench would blame the system for the script."""
    spoken = f"{item.text} {item.barge_in or ''}"
    found = scoring.details(spoken, item.expect, SETTINGS, with_intent=True)
    assert found.intent, f"intent {item.expect.intent}"
    assert found.amount is not False, f"amount {item.expect.amount} in {scoring.amounts(spoken)}"
    assert found.relation is not False, f"relation {item.expect.relation}"
    assert found.hospital is not False, f"hospital {item.expect.hospital}"


# --- audio ------------------------------------------------------------------------------------------------------


def tone(ms: int, freq: float = 440.0, level: int = 8000, pad_ms: int = 300) -> audio.Clip:
    body = [int(level * math.sin(2 * math.pi * freq * i / audio.RATE)) for i in range(audio.RATE * ms // 1000)]
    pad = [0] * (audio.RATE * pad_ms // 1000)
    return audio.Clip(array("h", pad + body + pad))


def test_wav_round_trip_and_resampling(tmp_path: Path) -> None:
    clip = tone(500)
    audio.write_wav(tmp_path / "a.wav", clip)
    assert audio.read_wav(tmp_path / "a.wav").samples == clip.samples
    assert len(audio.resample(clip.samples, 16_000, 24_000)) == round(len(clip.samples) * 1.5)
    assert len(audio.resample(array("h", [0] * 48_000), 48_000)) == 16_000


def test_speech_bounds_find_the_voiced_part() -> None:
    start, end = audio.speech_bounds(tone(1000, pad_ms=400))
    assert abs(start - audio.RATE * 0.4) <= 320 and abs(end - audio.RATE * 1.4) <= 320


@pytest.mark.parametrize("snr", [20.0, 10.0, 0.0])
def test_noise_is_mixed_at_the_requested_snr(snr: float) -> None:
    speech, bed = tone(1000), audio.white_noise(3000)
    gain = audio.noise_gain(speech, bed, snr)
    noise = audio.background(audio.noise_stream(bed, gain), 2000)
    assert audio.measured_snr(speech, noise) == pytest.approx(snr, abs=0.6)


def test_frames_are_100_ms_of_pcm16() -> None:
    chunks = audio.frames(tone(1000, pad_ms=0).samples, 100)
    assert len(chunks) == 10 and all(len(c) == 3200 for c in chunks)


# --- scoring and statistics -------------------------------------------------------------------------------------


def test_percentiles_interpolate_between_ranks() -> None:
    values = [100.0, 200.0, 300.0, 400.0, 1000.0]
    assert report.percentile(values, 50) == 300.0
    assert report.percentile(values, 95) == pytest.approx(880.0)
    assert report.percentile([], 50) is None
    assert report.percentile([42.0], 95) == 42.0


def test_read_back_needs_every_detail_and_no_other_amount() -> None:
    expect = dataset.Expect("hospital_sos", Decimal(50000), "mother", "sanjeevani")
    ok, _ = scoring.readback_correct("Aai Sanjeevani Hospital mein, pachaas hazaar rupaye, sahi?", expect, SETTINGS)
    assert ok
    wrong, others = scoring.readback_correct("Mother at Sanjeevani, forty thousand rupees?", expect, SETTINGS)
    assert not wrong and others == ["40000.00"]
    both, others = scoring.readback_correct("आई संजीवनी, चालीस हज़ार, नहीं, पचास हज़ार?", expect, SETTINGS)
    assert not both and others == ["40000.00"]


def test_a_correction_read_back_with_the_superseded_hospital_fails() -> None:
    expect = dataset.Expect("hospital_sos", Decimal(50000), "mother", "lifeline")
    wrong, others = scoring.readback_correct("Your mother at Shanti Hospital, fifty thousand?", expect, SETTINGS)
    assert not wrong and others == ["shanti"]
    ok, _ = scoring.readback_correct("Got it, Lifeline Hospital, correct?", expect, SETTINGS, ("hospital",))
    assert ok
    partial, _ = scoring.readback_correct("Got it, Lifeline Hospital, correct?", expect, SETTINGS)
    assert not partial


def test_aliases_match_inflections_in_devanagari_and_whole_words_in_latin() -> None:
    assert scoring.mentions("माझ्या आईला हॉस्पिटलमध्ये", SETTINGS.relations["mother"])
    assert scoring.mentions("माझ्या आईला हॉस्पिटलमध्ये", SETTINGS.intents["hospital_sos"])
    assert not scoring.mentions("maaf kijiye", SETTINGS.relations["mother"])
    assert scoring.mentions("Jeevan  Jyoti hospital", SETTINGS.hospitals["jeevan_jyoti"])


def test_streamed_transcripts_are_assembled_per_turn() -> None:
    assert (
        client.assemble([("haan", False), ("approve", False), ("haan approve 50,000", True)]) == "haan approve 50,000"
    )
    assert client.assemble([("haan approve", False), ("50,000", True)]) == "haan approve 50,000"
    assert client.assemble([("one", True), ("two", False)]) == "one two"


# --- end to end through the gateway's WebSocket -----------------------------------------------------------------

# The test speech peaks at 8000; background at 20 dB below it stays well under this.
LOUD = 4000


def _level(data: bytes) -> int:
    samples = array("h", data)
    return max((abs(s) for s in samples), default=0)


def replies(said: list[str], answers: list[str]) -> object:
    """A scripted agent with an energy VAD: after speech then 300 ms of quiet, it answers; while it talks, new speech
    is a barge-in (it stops, then answers the barge-in)."""

    async def script(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
        turn, heard_speech, quiet, talking = 0, False, 0, 0
        while not (request := await queue.get()).close:
            seen.append(request)
            loud = request.blob is not None and _level(request.blob.data or b"") > LOUD
            if loud:
                if talking:
                    talking = 0
                    yield event(interrupted=True)
                    yield event(turn_complete=True, interrupted=True)
                heard_speech, quiet = True, 0
                continue
            if talking:
                talking -= 1
                yield audio_event()
                if talking == 0:
                    yield event(turn_complete=True)
                continue
            if heard_speech:
                quiet += 1
                if quiet >= 3 and turn < len(answers):
                    yield event(
                        voice_activity=types.VoiceActivity(voice_activity_type=types.VoiceActivityType.ACTIVITY_END)
                    )
                    yield event(input_transcription=types.Transcription(text=said[turn], finished=True))
                    yield audio_event()
                    yield event(output_transcription=types.Transcription(text=answers[turn], finished=True))
                    heard_speech, quiet, turn, talking = False, 0, turn + 1, 12

    return script


@pytest.fixture
def gateway(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, list[object]]]:
    make_settings(monkeypatch)
    scripts: list[object] = []

    class Agents(FakeAgent):
        def __init__(self) -> None:
            super().__init__(lambda q, s: scripts.pop(0)(q, s))  # type: ignore[operator]

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(live_agent=Agents(), approvals=FakeApprovals(), sessions=MemorySessions()),
            port=port,
            log_level="warning",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    yield f"ws://127.0.0.1:{port}/ws/voice", scripts
    server.should_exit = True
    thread.join(timeout=5)


def recording(tmp_path: Path, item_id: str, *, barge: bool = False) -> dataset.Recording:
    item = next(i for i in ITEMS if i.id == item_id)
    path = tmp_path / f"{item_id}.wav"
    audio.write_wav(path, tone(700, pad_ms=200))
    barge_path = None
    if barge:
        barge_path = tmp_path / f"{item_id}.barge.wav"
        audio.write_wav(barge_path, tone(500, freq=660, pad_ms=100))
    return dataset.Recording(item, dataset.Speaker("tester", True), path, barge_path)


def test_a_run_through_the_gateway_measures_latency_and_scores_the_read_back(
    gateway: tuple[str, list[object]], tmp_path: Path
) -> None:
    url, scripts = gateway
    scripts.append(
        replies(
            ["My mother has been admitted to Shanti Hospital and they want fifty thousand rupees as deposit."],
            ["Your mother is at Shanti Hospital and they need fifty thousand rupees, is that right?"],
        )
    )
    target = runner.Target(url, {"X-Saathi-User": str(uuid.UUID(int=7))})
    beds = {"crowded_room": audio.white_noise(2000, level=300)}
    conditions = [dataset.Condition("crowded_room", "low", 20.0)]
    rows = asyncio.run(runner.run_all(target, [recording(tmp_path, "en-01")], conditions, beds, set(), SETTINGS))
    (row,) = rows
    assert row.status == "ok", row
    # The fake answers 300-400 ms after the speech ends (its VAD), plus pacing.
    assert row.latency_ms is not None and 150 <= row.latency_ms <= 1500
    assert (row.heard_amount, row.heard_relation, row.heard_hospital, row.heard_intent) == (True, True, True, True)
    assert row.readback_correct is True and row.condition == "crowded_room/low"
    assert row.server_speech_end_source == "server_vad" and row.cut_in is False


def test_a_barge_in_is_timed_and_the_second_reply_is_scored(gateway: tuple[str, list[object]], tmp_path: Path) -> None:
    url, scripts = gateway
    scripts.append(
        replies(
            ["My mother is at Shanti Hospital, fifty thousand rupees.", "Wait, it is Lifeline Hospital, not Shanti."],
            [
                "Your mother, Shanti Hospital, fifty thousand rupees?",
                "Your mother is at Lifeline Hospital, fifty thousand rupees?",
            ],
        )
    )
    target = runner.Target(url, {"X-Saathi-User": str(uuid.UUID(int=7))})
    rows = asyncio.run(
        runner.run_all(
            target,
            [recording(tmp_path, "en-b1", barge=True)],
            [dataset.Condition(None, "clean", None)],
            {},
            set(),
            SETTINGS,
        )
    )
    (row,) = rows
    assert row.status == "ok", row
    assert row.barge_interrupted is True and row.barge_in_ms is not None and row.barge_in_ms < 1000
    assert row.second_latency_ms is not None
    assert row.readback_correct is True and "Lifeline" in row.reply


def interrupts_the_speaker(answer: str) -> object:
    """An agent that takes the first pause-free 300 ms of speech as the end of the turn and starts talking."""

    async def script(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
        loud, answered = 0, False
        while not (request := await queue.get()).close:
            seen.append(request)
            if request.blob is not None and _level(request.blob.data or b"") > LOUD:
                loud += 1
            if loud >= 3 and not answered:
                answered = True
                yield audio_event()
                yield event(output_transcription=types.Transcription(text=answer, finished=True))
                yield event(turn_complete=True)

    return script


def test_a_reply_that_starts_before_the_speaker_finishes_counts_as_a_cut_in(
    gateway: tuple[str, list[object]], tmp_path: Path
) -> None:
    url, scripts = gateway
    scripts.append(interrupts_the_speaker("Your mother, Shanti Hospital, fifty thousand?"))
    target = runner.Target(url, {"X-Saathi-User": str(uuid.UUID(int=7))})
    rows = asyncio.run(
        runner.run_all(
            target, [recording(tmp_path, "en-01")], [dataset.Condition(None, "clean", None)], {}, set(), SETTINGS
        )
    )
    (row,) = rows
    assert row.cut_in is True and row.latency_ms is not None and row.latency_ms < 0
    summary = report.summarise("all", rows)
    assert summary.cut_in == "100% (1/1)" and summary.p50_ms is None


def test_the_report_groups_by_language_noise_and_stressed_style(tmp_path: Path) -> None:
    def row(language: str, style: str, condition: str, latency: float, ok: bool) -> report.Row:
        return report.Row(
            run_id=f"s/{language}/{condition}", item_id="x", speaker="s01", synthetic=False, language=language,
            style=style, condition=condition, noise="none", level="clean", snr_db=None, status="ok",
            latency_ms=latency, cut_in=False, server_latency_ms=latency - 100, server_speech_end_source="server_vad",
            heard_amount=ok, heard_relation=ok, heard_hospital=None, heard_intent=True, readback_amount=ok,
            readback_relation=ok, readback_hospital=None, readback_correct=ok, readback_other="",
            barge_interrupted=None, barge_in_ms=None, second_latency_ms=None, heard="", reply="", error=None,
        )  # fmt: skip

    rows = [row("hi", "normal", "clean", 600, True), row("hi", "normal", "clean", 900, False),
            row("mr", "normal", "traffic/high", 1200, True), row("en", "fast", "clean", 700, True)]  # fmt: skip
    tables = report.groups(rows)
    hi = next(s for s in tables["language_noise"] if s.group == "hi · clean")
    assert (hi.runs, hi.p50_ms, hi.readback) == (2, 750.0, "50% (1/2)")
    assert [s.group for s in tables["stressed"]] == ["fast · clean"]
    text = report.markdown(rows, {"url": "ws://x"})
    assert "## By language and noise" in text and "Synthetic smoke run" not in text
    report.write_csv(tmp_path / "runs.csv", rows)
    from voice_bench.cli import load_rows

    assert load_rows(tmp_path / "runs.csv") == rows


def test_recordings_need_consent_and_a_known_line(tmp_path: Path) -> None:
    (tmp_path / "recordings" / "s01").mkdir(parents=True)
    (tmp_path / "recordings" / "s02").mkdir(parents=True)
    audio.write_wav(tmp_path / "recordings" / "s01" / "hi-01.wav", tone(300))
    audio.write_wav(tmp_path / "recordings" / "s01" / "zz-99.wav", tone(300))
    audio.write_wav(tmp_path / "recordings" / "s01" / "en-b1.wav", tone(300))
    audio.write_wav(tmp_path / "recordings" / "s02" / "hi-02.wav", tone(300))
    speakers = {"speakers": [{"id": "s01", "consent": True}, {"id": "s02", "consent": False}]}
    (tmp_path / "speakers.yaml").write_text(yaml.safe_dump(speakers), encoding="utf-8")
    found, skipped = dataset.find_recordings(ITEMS, tmp_path)
    assert [(r.speaker.id, r.item.id) for r in found] == [("s01", "hi-01")]
    assert any("s02" in s for s in skipped) and any("zz-99" in s for s in skipped)
    assert any("en-b1.barge.wav" in s for s in skipped)
