"""One bench run over the gateway's real WebSocket path (WS /ws/voice), as an app would drive it.

Frames go out in real time (100 ms of 16 kHz PCM every 100 ms, on a fixed schedule so pacing never drifts): lead-in
background, the utterance mixed into the background, then background only, as a microphone keeps hearing the room.
The gateway's own voice activity detection decides when the speaker stopped, exactly as in use.

Timed on the client's clock:
- latency: end of speech (known from the recording) -> first audio byte of the reply;
- barge-in: start of the barge-in speech -> the gateway's `interrupted` message, and the second reply's latency.
The gateway's own measurement (`turn_complete.timing`) is kept alongside.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException


@dataclass
class Plan:
    """What to send. Offsets are seconds from the first frame (or from the first barge-in frame)."""

    frame_s: float
    opening: list[bytes]
    speech_start_s: float
    speech_end_s: float
    background: Iterator[bytes]
    barge: list[bytes] | None = None
    barge_speech_start_s: float = 0.0
    barge_speech_end_s: float = 0.0
    barge_after_s: float = 0.9


@dataclass
class Outcome:
    status: str = "ok"  # ok | timeout | no_reply | error
    error: str | None = None
    latency_ms: float | None = None
    server_latency_ms: float | None = None
    server_speech_end_source: str | None = None
    heard: str = ""
    reply: str = ""
    first_reply: str = ""
    # The agent started talking before the speaker finished (latency_ms is then negative).
    cut_in: bool = False
    barge_interrupted: bool | None = None
    barge_in_ms: float | None = None
    second_latency_ms: float | None = None
    events: list[str] = field(default_factory=list)


def assemble(pieces: list[tuple[str, bool]]) -> str:
    """Transcript pieces as they stream (partial chunks, then a final one) into one text, per turn."""
    turns: list[str] = []
    current: list[str] = []
    for text, final in pieces:
        if not final:
            current.append(text.strip())
            continue
        joined = " ".join(p for p in current if p)
        final_text = text.strip()
        turns.append(final_text if not joined or final_text.startswith(joined) else f"{joined} {final_text}")
        current = []
    if current:
        turns.append(" ".join(p for p in current if p))
    return " ".join(t for t in turns if t).strip()


async def run(
    url: str,
    headers: dict[str, str],
    plan: Plan,
    *,
    max_reply_wait_s: float,
    subprotocols: list[str] | None = None,
) -> Outcome:
    outcome = Outcome()
    loop = asyncio.get_running_loop()
    try:
        async with connect(
            url,
            additional_headers=headers,
            subprotocols=subprotocols,  # type: ignore[arg-type]
            max_size=None,
            open_timeout=15,
        ) as ws:
            ready = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
            if ready.get("type") != "ready":
                outcome.status, outcome.error = "error", f"gateway said {ready}"
                return outcome
            await _session(ws, plan, outcome, loop, max_reply_wait_s)
    except (OSError, WebSocketException, TimeoutError) as error:
        outcome.status, outcome.error = "error", f"{type(error).__name__}: {error}"
    return outcome


async def _session(
    ws: Any, plan: Plan, outcome: Outcome, loop: asyncio.AbstractEventLoop, max_reply_wait_s: float
) -> None:
    t0 = loop.time() + 0.05
    speech_end = t0 + plan.speech_end_s
    state: dict[str, float | None] = {
        "any_audio": None,
        "first_audio": None,
        "barge_due": None,
        "barge_start": None,
        "barge_end": None,
        "second_audio": None,
        "interrupted": None,
    }
    done = asyncio.Event()
    user: list[tuple[str, bool]] = []
    agent_first: list[tuple[str, bool]] = []
    agent_second: list[tuple[str, bool]] = []

    async def send() -> None:
        index = 0
        opening = iter(plan.opening)
        barge: Iterator[bytes] | None = None
        while not done.is_set():
            due = t0 + index * plan.frame_s
            await asyncio.sleep(max(0.0, due - loop.time()))
            frame = next(opening, None)
            if frame is None and barge is not None:
                frame = next(barge, None)
                if frame is None:
                    barge = None
            if frame is None and plan.barge is not None and state["barge_start"] is None:
                barge_due = state["barge_due"]
                if barge_due is not None and due >= barge_due:
                    state["barge_start"] = due + plan.barge_speech_start_s
                    state["barge_end"] = due + plan.barge_speech_end_s
                    barge = iter(plan.barge)
                    frame = next(barge)
            if frame is None:
                frame = next(plan.background)
            await ws.send(frame)
            index += 1

    async def receive() -> None:
        async for message in ws:
            now = loop.time()
            if isinstance(message, bytes):
                if state["any_audio"] is None:
                    state["any_audio"] = now
                if state["first_audio"] is None and now >= speech_end:
                    state["first_audio"] = now
                    if plan.barge is not None:
                        state["barge_due"] = now + plan.barge_after_s
                barge_end = state["barge_end"]
                if barge_end is not None and state["second_audio"] is None and now >= barge_end:
                    state["second_audio"] = now
                continue
            event = json.loads(message)
            kind = event.get("type")
            outcome.events.append(str(kind))
            if kind == "transcript":
                piece = (str(event.get("text", "")), bool(event.get("final")))
                if event.get("role") == "user":
                    user.append(piece)
                else:
                    # The interrupted reply's transcript can still arrive after the barge-in starts; the answer to
                    # the barge-in is what comes after the gateway's `interrupted`.
                    (agent_second if state["interrupted"] is not None else agent_first).append(piece)
            elif kind == "interrupted" and state["barge_start"] is not None and state["interrupted"] is None:
                state["interrupted"] = now
            elif kind == "turn_complete":
                timing = event.get("timing") or {}
                if outcome.server_latency_ms is None and timing.get("speech_end_to_first_audio_ms") is not None:
                    outcome.server_latency_ms = float(timing["speech_end_to_first_audio_ms"])
                    outcome.server_speech_end_source = timing.get("speech_end_source")
                if (plan.barge is None and state["first_audio"] is not None) or (
                    plan.barge is not None and state["second_audio"] is not None
                ):
                    done.set()
            elif kind == "error":
                outcome.error = f"{event.get('code')}: {event.get('message')}"
            if done.is_set():
                return

    async def watchdog() -> None:
        while not done.is_set():
            await asyncio.sleep(0.1)
            now = loop.time()
            waiting_from = state["barge_end"] if plan.barge is not None and state["barge_end"] else speech_end
            if waiting_from is not None and now > waiting_from + max_reply_wait_s:
                outcome.status = "timeout" if state["first_audio"] is not None or outcome.events else "no_reply"
                done.set()

    tasks = [asyncio.create_task(c) for c in (send(), receive(), watchdog())]
    started = time.monotonic()
    try:
        await asyncio.wait({tasks[1], tasks[2]}, return_when=asyncio.FIRST_COMPLETED)
        done.set()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        with contextlib.suppress(WebSocketException):
            await ws.send(json.dumps({"type": "close"}))
    first_audio, any_audio = state["first_audio"], state["any_audio"]
    if any_audio is not None and any_audio < speech_end:
        outcome.cut_in = True
        outcome.latency_ms = round((any_audio - speech_end) * 1000, 1)
    else:
        outcome.latency_ms = round((first_audio - speech_end) * 1000, 1) if first_audio is not None else None
    if plan.barge is not None:
        barge_start, interrupted = state["barge_start"], state["interrupted"]
        outcome.barge_interrupted = interrupted is not None if barge_start is not None else None
        if barge_start is not None and interrupted is not None:
            outcome.barge_in_ms = round((interrupted - barge_start) * 1000, 1)
        second, barge_end = state["second_audio"], state["barge_end"]
        if second is not None and barge_end is not None:
            outcome.second_latency_ms = round((second - barge_end) * 1000, 1)
    if outcome.status == "ok" and first_audio is None:
        outcome.status = "no_reply"
    outcome.events.append(f"session_s={time.monotonic() - started:.1f}")
    outcome.heard = assemble(user)
    outcome.first_reply = assemble(agent_first)
    outcome.reply = assemble(agent_second) if plan.barge is not None else outcome.first_reply
