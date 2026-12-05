from __future__ import annotations

from voice_gateway.timing import TurnTimer


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def test_latency_runs_from_end_of_speech_to_first_audio() -> None:
    clock = Clock()
    timer = TurnTimer(clock)
    timer.speech_ended("server_vad")
    clock.now += 0.45
    timer.audio_out()
    clock.now += 2.0
    timer.audio_out()
    timing = timer.end_turn(interrupted=False)
    assert timing is not None
    assert timing.turn == 1
    assert timing.speech_end_to_first_audio_ms == 450
    assert timing.speech_end_source == "server_vad"
    assert timing.first_audio_to_turn_end_ms == 2000
    assert timing.interrupted is False


def test_a_later_weaker_signal_does_not_move_the_end_of_speech() -> None:
    clock = Clock()
    timer = TurnTimer(clock)
    timer.speech_ended("server_vad")
    clock.now += 0.3
    timer.speech_ended("input_transcript")
    clock.now += 0.2
    timer.audio_out()
    timing = timer.end_turn(interrupted=False)
    assert timing is not None
    assert (timing.speech_end_to_first_audio_ms, timing.speech_end_source) == (500, "server_vad")


def test_push_to_talk_release_beats_the_server_signal() -> None:
    clock = Clock()
    timer = TurnTimer(clock)
    timer.speech_ended("client_activity_end")
    clock.now += 0.1
    timer.speech_ended("server_vad")
    clock.now += 0.6
    timer.audio_out()
    timing = timer.end_turn(interrupted=False)
    assert timing is not None
    assert (timing.speech_end_to_first_audio_ms, timing.speech_end_source) == (700, "client_activity_end")


def test_new_speech_drops_an_unanswered_end_mark() -> None:
    clock = Clock()
    timer = TurnTimer(clock)
    timer.speech_ended("server_vad")
    clock.now += 0.2
    timer.speech_started()
    clock.now += 1.0
    timer.speech_ended("server_vad")
    clock.now += 0.3
    timer.audio_out()
    timing = timer.end_turn(interrupted=False)
    assert timing is not None
    assert timing.speech_end_to_first_audio_ms == 300


def test_barge_in_keeps_the_interrupted_turns_latency() -> None:
    clock = Clock()
    timer = TurnTimer(clock)
    timer.speech_ended("server_vad")
    clock.now += 0.4
    timer.audio_out()
    clock.now += 1.0
    timer.speech_started()
    timing = timer.end_turn(interrupted=True)
    assert timing is not None
    assert timing.speech_end_to_first_audio_ms == 400
    assert timing.interrupted is True
    # The turn_complete that can follow an interruption is not a second turn.
    assert timer.end_turn(interrupted=False) is None


def test_agent_initiated_turn_has_no_latency_and_tool_calls_count() -> None:
    timer = TurnTimer(Clock())
    timer.tool_call()
    timer.audio_out()
    timing = timer.end_turn(interrupted=False)
    assert timing is not None
    assert timing.speech_end_to_first_audio_ms is None
    assert timing.speech_end_source is None
    assert timing.tool_calls == 1


def test_latency_includes_tool_time_before_the_spoken_reply() -> None:
    clock = Clock()
    timer = TurnTimer(clock)
    timer.speech_ended("server_vad")
    clock.now += 0.2
    timer.tool_call()
    first = timer.end_turn(interrupted=False)
    clock.now += 1.3
    timer.audio_out()
    second = timer.end_turn(interrupted=False)
    assert first is not None and first.speech_end_to_first_audio_ms is None
    assert second is not None and second.speech_end_to_first_audio_ms == 1500
