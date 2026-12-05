"""One voice session: client WebSocket <-> ADK live runner <-> Gemini Live API.

Client to gateway:
- binary frames: 16 kHz, 16-bit little-endian, mono PCM, ideally 20-100 ms per frame
- `{"type": "activity_start"}` / `{"type": "activity_end"}`: push-to-talk (only with vad=manual)
- `{"type": "text", "text": "..."}`: a typed message
- `{"type": "close"}`

Gateway to client:
- binary frames: the agent's voice, 16-bit little-endian mono PCM at the announced sample rate
- `{"type": "audio_format", "sample_rate": n}`: only if the Live API sends a rate other than the announced one
- `{"type": "vad", "state": "speech_start" | "speech_end"}`: the Live API heard the user start or stop
- `{"type": "transcript", "role": "user" | "agent", "text": "...", "final": bool}`
- `{"type": "interrupted"}`: the user spoke over the agent; drop any audio still queued for playback
- `{"type": "turn_complete", "timing": {...} | null}`
- `{"type": "approval", "approval_id", "matched", "reason", "status", "heard", "missing", "extra"}`: the user's last
  words were checked, by code, as the spoken confirmation of their pending approval (plan §5 step 3)
- `{"type": "session_limit_warning", "message": "..."}`: the session is near one of its caps (voice_gateway/limits.py)
- `{"type": "session_limit", "reason": "cost_cap" | "duration_cap" | "input_audio_cap" | "turns_cap", "message"}`:
  a cap was reached; the reply in progress may finish, then the socket closes with code 4408
- `{"type": "error", "code": "...", "message": "..."}`
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
from collections.abc import AsyncIterator
from dataclasses import asdict
from typing import Any, Protocol

from fastapi import WebSocket
from google.adk.agents.live_request_queue import LiveRequestQueue
from google.adk.agents.run_config import RunConfig
from google.adk.events import Event
from google.genai import types

from core.config import get_settings
from core.security.rate_limit import RateLimited, limiter, limits
from voice_gateway.approvals import SpokenRouter, note_for_agent
from voice_gateway.config import INPUT_MIME_TYPE, OUTPUT_SAMPLE_RATE, VoiceOptions
from voice_gateway.limits import SESSION_LIMIT, EndReason, SessionMeter, billed_tokens, session_rules
from voice_gateway.timing import TurnTimer

logger = logging.getLogger(__name__)

# Half a second of input audio; the Live API wants 20-100 ms frames.
MAX_AUDIO_FRAME_BYTES = 16_000
MAX_TEXT_CHARS = 2_000
# How long a finished session waits for the Live API connection to close cleanly.
CLOSE_GRACE_SECONDS = 2.0
# How often an idle session's wall-clock and input-audio caps are checked.
WATCH_SECONDS = 1.0
_RATE = re.compile(r"rate=(\d+)")
LIMIT_MESSAGES: dict[EndReason, str] = {
    "cost_cap": "This voice session has reached its limit. Start a new one, or type, to carry on.",
    "duration_cap": "This voice session has reached its time limit. Start a new one, or type, to carry on.",
    "input_audio_cap": "This voice session has reached its listening limit. Start a new one, or type, to carry on.",
    "turns_cap": "This voice session has reached its limit. Start a new one, or type, to carry on.",
}
WARNING_MESSAGE = "This voice session is nearly at its limit."
NOTE_NEAR_LIMIT = (
    "[Saathi system] This voice session is nearly at its limit. Finish the current point in one or two sentences, "
    "and say they can carry on in a new voice session or by typing. Anything waiting for approval stays saved."
)


class LiveAgent(Protocol):
    async def start_session(self, user_id: str) -> str: ...

    def run_live(
        self, *, user_id: str, session_id: str, live_request_queue: LiveRequestQueue, run_config: RunConfig
    ) -> AsyncIterator[Event]: ...

    async def end_session(self, user_id: str, session_id: str) -> None: ...


class VoiceBridge:
    def __init__(
        self,
        websocket: WebSocket,
        agent: LiveAgent,
        *,
        user_id: str,
        session_id: str,
        options: VoiceOptions,
        run_config: RunConfig,
        timer: TurnTimer | None = None,
        approvals: SpokenRouter | None = None,
        meter: SessionMeter | None = None,
    ) -> None:
        self._websocket = websocket
        self._agent = agent
        self._user_id = user_id
        self._session_id = session_id
        self._options = options
        self._run_config = run_config
        self._timer = timer or TurnTimer()
        self._approvals = approvals
        self.meter = meter or SessionMeter(session_rules())
        # Set when a cap is reached: user input stops going to the model, and the session ends after the reply in
        # progress (or the grace period).
        self.ending: EndReason | None = None
        self._stop = asyncio.Event()
        self._turn_done = asyncio.Event()
        self._send_lock = asyncio.Lock()
        self._output_rate = OUTPUT_SAMPLE_RATE
        # Agent audio has gone out since the last interruption, so the client may have some queued to drop.
        self._speaking = False
        # The model is still producing this turn's reply (audio out, no turn_complete or interruption yet).
        self._replying = False
        # The user's words so far this turn: the transcript arrives in pieces before the final one.
        self._heard: list[str] = []
        self._queue: LiveRequestQueue | None = None

    async def run(self) -> str:
        """Run the session until the client leaves, the Live API fails or a cap ends it. Returns why it ended:
        "client_closed", "failed" or the cap's reason."""
        queue = LiveRequestQueue()
        self._queue = queue
        upstream = asyncio.create_task(self._upstream(queue))
        downstream = asyncio.create_task(self._downstream(queue))
        watchdog = asyncio.create_task(self._watch())
        stop = asyncio.create_task(self._stop.wait())
        error: BaseException | None = None
        try:
            done, _ = await asyncio.wait({upstream, downstream, stop}, return_when=asyncio.FIRST_COMPLETED)
            if downstream in done:
                error = downstream.exception()
        finally:
            # Always close the queue: it is the Live API's signal to end the session cleanly.
            queue.close()
            upstream.cancel()
            watchdog.cancel()
            stop.cancel()
            await asyncio.wait({downstream}, timeout=CLOSE_GRACE_SECONDS)
            downstream.cancel()
            await asyncio.gather(upstream, downstream, watchdog, stop, return_exceptions=True)
        if self.ending is not None:
            with contextlib.suppress(Exception):
                await self._websocket.close(code=SESSION_LIMIT, reason="Session limit reached.")
            return self.ending
        if error is not None:
            logger.error(
                "voice session failed",
                extra={"session_id": self._session_id, "error_type": type(error).__name__},
                exc_info=error,
            )
            with contextlib.suppress(Exception):
                await self._send_json({"type": "error", "code": "live_session_failed", "message": "Voice stopped."})
                await self._websocket.close(code=1011)
            return "failed"
        return "client_closed"

    # --- limits ----------------------------------------------------------------------------------------------

    async def _watch(self) -> None:
        """Caps that grow without turns (wall clock, input audio) are checked every second."""
        while self.ending is None:
            await asyncio.sleep(WATCH_SECONDS)
            if reason := self.meter.exceeded():
                await self._end(reason)

    async def _after_turn(self) -> None:
        self.meter.turn_complete()
        self._turn_done.set()
        if self.ending is not None:
            return
        if reason := self.meter.exceeded():
            await self._end(reason)
        elif self.meter.warning_due():
            await self._send_json({"type": "session_limit_warning", "message": WARNING_MESSAGE})
            if self._queue is not None:
                self._queue.send_content(types.Content(role="user", parts=[types.Part(text=NOTE_NEAR_LIMIT)]))

    async def _end(self, reason: EndReason) -> None:
        if self.ending is not None:
            return
        self.ending = reason
        logger.info(
            "voice session limit",
            extra={"session_id": self._session_id, "reason": reason, "cost_usd": str(self.meter.cost)},
        )
        await self._send_json({"type": "session_limit", "reason": reason, "message": LIMIT_MESSAGES[reason]})
        self._turn_done.clear()
        asyncio.get_running_loop().create_task(self._close_after_reply())

    async def _close_after_reply(self) -> None:
        grace = self.meter.rules.caps.close_grace_seconds
        if self._replying:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._turn_done.wait(), timeout=grace)
        self._stop.set()

    # --- client -> Live API ----------------------------------------------------------------------------------

    async def _upstream(self, queue: LiveRequestQueue) -> None:
        while True:
            message = await self._websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
            if (data := message.get("bytes")) is not None:
                if not data or len(data) % 2 or len(data) > MAX_AUDIO_FRAME_BYTES:
                    await self._error("bad_audio", "Send 16-bit PCM frames of at most half a second.")
                    continue
                if self.ending is not None:
                    continue
                self.meter.audio_in(len(data))
                queue.send_realtime(types.Blob(mime_type=INPUT_MIME_TYPE, data=data))
            elif (text := message.get("text")) is not None and not await self._control(queue, text):
                return

    async def _control(self, queue: LiveRequestQueue, raw: str) -> bool:
        """Handle one control message. False ends the session."""
        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            message = None
        kind = message.get("type") if isinstance(message, dict) else None
        if kind == "close":
            return False
        if kind in ("activity_start", "activity_end"):
            if self._options.vad != "manual":
                await self._error("vad_is_automatic", "Connect with vad=manual to use push-to-talk.")
            elif kind == "activity_start":
                self._timer.speech_started()
                queue.send_activity_start()
            else:
                queue.send_activity_end()
                self._timer.speech_ended("client_activity_end")
        elif kind == "text" and isinstance(message, dict):
            text = message.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT_CHARS:
                await self._error("bad_text", f"Send text of 1 to {MAX_TEXT_CHARS} characters.")
            elif self.ending is not None:
                await self._error("session_limit", "This voice session has ended. Start a new one.")
            elif not self._text_allowed():
                await self._error("slow_down", "Too many messages. Wait a moment.")
            else:
                queue.send_content(types.Content(role="user", parts=[types.Part(text=text)]))
                self._timer.speech_ended("client_text")
        else:
            await self._error("bad_message", "Unknown message.")
        return True

    def _text_allowed(self) -> bool:
        if not get_settings().rate_limits_enabled:
            return True
        try:
            limiter.hit(f"voice-text:{self._session_id}", limits()["voice_text_per_session"])
        except RateLimited:
            return False
        return True

    # --- Live API -> client ----------------------------------------------------------------------------------

    async def _downstream(self, queue: LiveRequestQueue) -> None:
        events = self._agent.run_live(
            user_id=self._user_id, session_id=self._session_id, live_request_queue=queue, run_config=self._run_config
        )
        async for event in events:
            await self._forward(event)

    async def _forward(self, event: Event) -> None:
        if event.voice_activity and event.voice_activity.voice_activity_type:
            kind = event.voice_activity.voice_activity_type
            if kind == types.VoiceActivityType.ACTIVITY_START:
                self._timer.speech_started()
                await self._send_json({"type": "vad", "state": "speech_start"})
            elif kind == types.VoiceActivityType.ACTIVITY_END:
                self._timer.speech_ended("server_vad")
                await self._send_json({"type": "vad", "state": "speech_end"})

        if event.input_transcription and event.input_transcription.text:
            final = bool(event.input_transcription.finished)
            if final:
                self._timer.speech_ended("input_transcript")
            await self._transcript("user", event.input_transcription.text, final)
            await self._heard_user(event.input_transcription.text, final)
        if event.output_transcription and event.output_transcription.text:
            await self._transcript("agent", event.output_transcription.text, bool(event.output_transcription.finished))

        for part in event.content.parts if event.content and event.content.parts else []:
            blob = part.inline_data
            if blob and blob.data and (blob.mime_type or "").startswith("audio/pcm"):
                await self._audio(blob.data, blob.mime_type or "")
            elif part.function_call:
                self._timer.tool_call()

        if event.usage_metadata:
            try:
                self.meter.usage(event.usage_metadata)
            except Exception:  # metering must never end a call; this turn falls back to the audio estimate
                logger.exception("voice usage could not be metered", extra={"session_id": self._session_id})
            logger.info(
                "voice usage",
                extra={
                    "session_id": self._session_id,
                    "prompt_tokens": event.usage_metadata.prompt_token_count,
                    "total_tokens": event.usage_metadata.total_token_count,
                    "billed": json.dumps(dict(billed_tokens(event.usage_metadata))),
                    "turn": self.meter.turns,
                    "turn_complete": bool(event.turn_complete),
                },
            )
        if event.interrupted and self._speaking:
            self._speaking = False
            await self._send_json({"type": "interrupted"})
        if event.turn_complete or event.interrupted:
            timing = self._timer.end_turn(interrupted=bool(event.interrupted))
            if timing:
                logger.info("voice turn", extra={"session_id": self._session_id, **asdict(timing)})
            if event.turn_complete:
                await self._send_json({"type": "turn_complete", "timing": asdict(timing) if timing else None})
            self._replying = False
            await self._after_turn()

        if event.error_code:
            logger.warning("live model error", extra={"session_id": self._session_id, "error_code": event.error_code})
            await self._error("model_error", "The voice model reported an error.")

    async def _audio(self, data: bytes, mime_type: str) -> None:
        if (match := _RATE.search(mime_type)) and int(match.group(1)) != self._output_rate:
            self._output_rate = int(match.group(1))
            await self._send_json({"type": "audio_format", "sample_rate": self._output_rate})
        self._timer.audio_out()
        self.meter.audio_out(len(data), self._output_rate)
        self._speaking = True
        self._replying = True
        async with self._send_lock:
            await self._websocket.send_bytes(data)

    async def _heard_user(self, text: str, final: bool) -> None:
        """Collect the user's turn; when it is final, a pending approval's spoken confirmation is checked by code.
        TODO(verify): whether the final input transcription repeats the turn's earlier pieces; if it already starts
        with them it is taken alone, otherwise the pieces and the final text are joined."""
        if not final:
            self._heard.append(text.strip())
            return
        pieces, self._heard = " ".join(p for p in self._heard if p), []
        said = text.strip() if not pieces or text.strip().startswith(pieces) else f"{pieces} {text.strip()}"
        if self._approvals is None:
            return
        message = await self._approvals.confirm(self._user_id, said)
        if message is None:
            return
        await self._send_json(message)
        if self._queue is not None:
            self._queue.send_content(types.Content(role="user", parts=[types.Part(text=note_for_agent(message))]))

    async def _transcript(self, role: str, text: str, final: bool) -> None:
        await self._send_json({"type": "transcript", "role": role, "text": text, "final": final})

    async def _error(self, code: str, message: str) -> None:
        await self._send_json({"type": "error", "code": code, "message": message})

    async def _send_json(self, payload: dict[str, Any]) -> None:
        async with self._send_lock:
            await self._websocket.send_json(payload)
