"""Per-turn timings as the gateway sees them: end of user speech to the first audio byte back.

End of speech comes from the strongest signal the session has, recorded as `speech_end_source`:
- `client_activity_end`: push-to-talk released (vad=manual). Exact.
- `client_text`: a typed message was sent.
- `server_vad`: the Live API's voice activity end. It arrives after the API's end-of-speech silence window, so these
  timings leave that window out; the voice bench (G5) measures from the client's side.
- `input_transcript`: the final transcript of the user's speech, when no voice activity signal came.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

SpeechEndSource = Literal["client_activity_end", "client_text", "server_vad", "input_transcript"]
_STRENGTH: dict[SpeechEndSource, int] = {
    "client_activity_end": 3,
    "client_text": 3,
    "server_vad": 2,
    "input_transcript": 1,
}


@dataclass(frozen=True)
class TurnTiming:
    turn: int
    speech_end_to_first_audio_ms: int | None
    speech_end_source: SpeechEndSource | None
    first_audio_to_turn_end_ms: int | None
    interrupted: bool
    tool_calls: int


class TurnTimer:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._turns = 0
        # The latest end of user speech that no reply audio has answered yet.
        self._speech_end: tuple[float, SpeechEndSource] | None = None
        self._reset_turn()

    def _reset_turn(self) -> None:
        self._first_audio: float | None = None
        self._latency_ms: int | None = None
        self._latency_source: SpeechEndSource | None = None
        self._tool_calls = 0

    def speech_started(self) -> None:
        """The user is talking again; an earlier end mark no longer marks the end of what they are saying."""
        self._speech_end = None

    def speech_ended(self, source: SpeechEndSource) -> None:
        # Several signals can mark the same utterance; a weaker or later one never replaces a stronger one.
        if self._speech_end is not None and _STRENGTH[self._speech_end[1]] >= _STRENGTH[source]:
            return
        self._speech_end = (self._clock(), source)

    def audio_out(self) -> None:
        now = self._clock()
        if self._first_audio is None:
            self._first_audio = now
        if self._speech_end is not None and self._latency_ms is None:
            at, source = self._speech_end
            self._latency_ms = round((now - at) * 1000)
            self._latency_source = source
            self._speech_end = None

    def tool_call(self) -> None:
        self._tool_calls += 1

    def end_turn(self, *, interrupted: bool) -> TurnTiming | None:
        """Close the agent's turn. None when nothing happened in it (e.g. a second end signal for the same turn)."""
        if self._first_audio is None and self._tool_calls == 0:
            return None
        self._turns += 1
        timing = TurnTiming(
            turn=self._turns,
            speech_end_to_first_audio_ms=self._latency_ms,
            speech_end_source=self._latency_source,
            first_audio_to_turn_end_ms=(
                round((self._clock() - self._first_audio) * 1000) if self._first_audio is not None else None
            ),
            interrupted=interrupted,
            tool_calls=self._tool_calls,
        )
        self._reset_turn()
        return timing
