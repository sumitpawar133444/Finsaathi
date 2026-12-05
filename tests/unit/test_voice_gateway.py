from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.live_request_queue import LiveRequest, LiveRequestQueue
from google.adk.agents.run_config import RunConfig
from google.adk.events import Event
from google.adk.models import Gemini
from google.adk.tools.agent_tool import AgentTool
from google.genai import types
from starlette.websockets import WebSocketDisconnect

import gemini.agents.finsaathi.agent as finsaathi_agent
import gemini.health
import gemini.settings
import voice_gateway.main
from core.identity.tokens import issue_access
from gemini.agents.finsaathi.agent import build_root_agent, build_voice_agent
from gemini.settings import GeminiSettings
from voice_gateway.config import OptionsError, build_run_config, options_from
from voice_gateway.instructions import VOICE_INSTRUCTION
from voice_gateway.limits import MemorySessions
from voice_gateway.main import APP_NAME, AdkLiveAgent, create_app

DEV_USER = {"X-Saathi-User": str(uuid.UUID(int=7))}
AUDIO_FRAME = b"\x00\x01" * 1600  # 100 ms of 16 kHz 16-bit mono
REPLY_AUDIO = b"\x10\x20" * 2400

Script = Callable[[LiveRequestQueue, list[LiveRequest]], AsyncIterator[Event]]


def make_settings(monkeypatch: pytest.MonkeyPatch, credentials: bool = True, **env: str) -> GeminiSettings:
    monkeypatch.setattr(gemini.settings, "vertex_credentials_found", lambda: credentials)
    for field in GeminiSettings.model_fields.values():
        if field.alias:
            monkeypatch.delenv(field.alias, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    settings = GeminiSettings(_env_file=None)
    for module in (gemini.health, voice_gateway.main, finsaathi_agent):
        monkeypatch.setattr(module, "get_gemini_settings", lambda: settings)
    return settings


def event(**fields: Any) -> Event:
    return Event(author="finsaathi", **fields)


def audio_event(data: bytes = REPLY_AUDIO, mime_type: str = "audio/pcm;rate=24000") -> Event:
    return event(
        content=types.Content(role="model", parts=[types.Part(inline_data=types.Blob(mime_type=mime_type, data=data))])
    )


def vad(kind: types.VoiceActivityType) -> Event:
    return event(voice_activity=types.VoiceActivity(voice_activity_type=kind))


async def until_closed(queue: LiveRequestQueue, seen: list[LiveRequest]) -> None:
    while not (request := await queue.get()).close:
        seen.append(request)


class FakeAgent:
    """Stands in for ADK's live runner: reads what the gateway queues and plays back scripted events."""

    def __init__(self, script: Script) -> None:
        self.script = script
        self.requests: list[LiveRequest] = []
        self.run_configs: list[RunConfig] = []
        self.ended: list[tuple[str, str]] = []

    async def start_session(self, user_id: str) -> str:
        return "session-1"

    async def run_live(
        self, *, user_id: str, session_id: str, live_request_queue: LiveRequestQueue, run_config: RunConfig
    ) -> AsyncIterator[Event]:
        self.run_configs.append(run_config)
        async for item in self.script(live_request_queue, self.requests):
            yield item

    async def end_session(self, user_id: str, session_id: str) -> None:
        self.ended.append((user_id, session_id))


async def reply_after_speech(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
    seen.append(await queue.get())
    yield vad(types.VoiceActivityType.ACTIVITY_START)
    yield vad(types.VoiceActivityType.ACTIVITY_END)
    yield event(input_transcription=types.Transcription(text="Aai hospital mein hai", finished=True))
    yield audio_event()
    yield event(output_transcription=types.Transcription(text="Aai, sahi?", finished=True))
    yield event(turn_complete=True)
    await until_closed(queue, seen)


async def barge_in(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
    seen.append(await queue.get())
    yield audio_event()
    yield vad(types.VoiceActivityType.ACTIVITY_START)
    yield event(interrupted=True)
    yield event(turn_complete=True, interrupted=True)
    await until_closed(queue, seen)


async def listen_only(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
    await until_closed(queue, seen)
    return
    yield  # an async generator that yields nothing


async def fails(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
    await queue.get()
    raise ConnectionError("Live API went away")
    yield


class ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


class FakeApprovals:
    """Records what the gateway routes as spoken confirmations and answers with a scripted check."""

    def __init__(self, answer: dict[str, Any] | None = None) -> None:
        self.answer = answer
        self.heard: list[tuple[str, str]] = []

    async def confirm(self, user_id: str, transcript: str) -> dict[str, Any] | None:
        self.heard.append((user_id, transcript))
        return self.answer


def client_for(
    agent: FakeAgent, approvals: FakeApprovals | None = None, sessions: MemorySessions | None = None
) -> TestClient:
    return TestClient(
        create_app(live_agent=agent, approvals=approvals or FakeApprovals(), sessions=sessions or MemorySessions())
    )


# --- run config -------------------------------------------------------------------------------------------------


def test_run_config_streams_audio_with_barge_in_and_transcripts(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch)
    config = build_run_config(settings, options_from(settings, {}))
    assert config.response_modalities == ["AUDIO"]
    assert config.realtime_input_config is not None
    assert config.realtime_input_config.activity_handling == types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS
    detection = config.realtime_input_config.automatic_activity_detection
    assert detection is not None
    assert detection.disabled is False
    assert detection.start_of_speech_sensitivity is None
    assert detection.end_of_speech_sensitivity is None
    assert config.input_audio_transcription is not None
    assert "Aai" in (config.input_audio_transcription.custom_vocabulary or [])
    assert config.output_audio_transcription is not None
    assert config.session_resumption is not None
    # 3.8 Live rejects these; it has both on by default.
    assert config.enable_affective_dialog is None
    assert config.proactivity is None
    assert config.speech_config is None


def test_vad_sensitivity_from_settings_and_per_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(
        monkeypatch, VOICE_VAD_START_SENSITIVITY="low", VOICE_VAD_SILENCE_MS="600", VOICE_NAME="Aoede"
    )
    config = build_run_config(settings, options_from(settings, {"vad_end": "high"}))
    assert config.realtime_input_config is not None
    detection = config.realtime_input_config.automatic_activity_detection
    assert detection is not None
    assert detection.start_of_speech_sensitivity == types.StartSensitivity.START_SENSITIVITY_LOW
    assert detection.end_of_speech_sensitivity == types.EndSensitivity.END_SENSITIVITY_HIGH
    assert detection.silence_duration_ms == 600
    assert config.speech_config is not None


def test_push_to_talk_turns_automatic_detection_off(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch)
    config = build_run_config(settings, options_from(settings, {"vad": "manual"}))
    assert config.realtime_input_config is not None
    assert config.realtime_input_config.automatic_activity_detection is not None
    assert config.realtime_input_config.automatic_activity_detection.disabled is True


@pytest.mark.parametrize("query", [{"vad": "push"}, {"vad_start": "medium"}, {"vad_end": ""}])
def test_unknown_options_are_refused(monkeypatch: pytest.MonkeyPatch, query: dict[str, str]) -> None:
    settings = make_settings(monkeypatch)
    with pytest.raises(OptionsError):
        options_from(settings, query)


def voice_tool_agents(root: LlmAgent) -> list[LlmAgent]:
    agents = []
    for tool in root.tools:
        assert isinstance(tool, AgentTool)
        assert isinstance(tool.agent, LlmAgent)
        agents.append(tool.agent)
    return agents


def test_voice_is_one_speaking_agent_with_specialists_as_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch, GOOGLE_CLOUD_PROJECT="synthetic-project")
    app = AdkLiveAgent(settings)._runner.app
    assert app is not None
    root = app.root_agent
    assert isinstance(root, LlmAgent)
    assert root.model == "gemini-3.8-live"
    # No sub-agents means no mid-call hand-offs, each of which would open a new Live connection.
    assert root.sub_agents == []
    assert VOICE_INSTRUCTION in str(root.instruction)
    specialists = voice_tool_agents(root)
    assert [a.name for a in specialists] == ["evidence", "planner", "action"]
    assert {getattr(a.model, "model", a.model) for a in specialists} == {"gemini-3.8-flash"}
    assert app.plugins == []


def test_voice_sessions_carry_the_signed_in_user_for_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch, GOOGLE_CLOUD_PROJECT="synthetic-project")
    agent = AdkLiveAgent(settings)
    session_id = asyncio.run(agent.start_session("user-7"))
    stored = asyncio.run(agent._sessions.get_session(app_name=APP_NAME, user_id="user-7", session_id=session_id))
    assert stored is not None
    assert stored.state["user_id"] == "user-7"
    app = agent._runner.app
    assert app is not None and isinstance(app.root_agent, LlmAgent)
    evidence = next(a for a in voice_tool_agents(app.root_agent) if a.name == "evidence")
    assert [getattr(tool, "__name__", None) for tool in evidence.tools] == ["check_bank_balance"]


def test_text_channel_keeps_the_orchestrator_hand_offs(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    root = build_root_agent("gemini-3.8-flash")
    assert root.model == "gemini-3.8-flash"
    assert [a.name for a in root.sub_agents] == ["intake", "evidence", "planner", "action", "guardrail"]


def test_an_api_key_reaches_every_agents_gemini_client(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch, GOOGLE_API_KEY="synthetic-test-key", GOOGLE_CLOUD_LOCATION="us-central1")
    live_kwargs = {"vertexai": True, "api_key": "synthetic-test-key", "location": "us-central1"}
    text_kwargs = {"vertexai": True, "api_key": "synthetic-test-key"}
    voice = build_voice_agent("gemini-3.8-live", "gemini-3.8-flash", VOICE_INSTRUCTION)
    text = build_root_agent("gemini-3.8-flash")
    expected: list[tuple[BaseAgent, str, dict[str, object]]] = [(voice, "gemini-3.8-live", live_kwargs)]
    expected += [(a, "gemini-3.8-flash", text_kwargs) for a in voice_tool_agents(voice)]
    expected += [(a, "gemini-3.8-flash", text_kwargs) for a in [text, *text.sub_agents]]
    for agent, model, client_kwargs in expected:
        assert isinstance(agent, LlmAgent)
        assert isinstance(agent.model, Gemini)
        assert agent.model.model == model
        assert agent.model.client_kwargs == client_kwargs


def test_voice_instruction_demands_read_back_and_repeats() -> None:
    text = VOICE_INSTRUCTION.lower()
    for phrase in ("amount", "relation", "hospital name", "repeat it back", "ask them to repeat"):
        assert phrase in text
    for language in ("english", "hindi", "marathi", "hinglish"):
        assert language in text


# --- WebSocket session ------------------------------------------------------------------------------------------


def test_voice_round_trip_with_transcripts_and_turn_timing(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    agent = FakeAgent(reply_after_speech)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready"
        assert ready["input"] == {"encoding": "pcm_s16le", "sample_rate": 16000, "channels": 1}
        assert ready["output"]["sample_rate"] == 24000
        ws.send_bytes(AUDIO_FRAME)
        assert ws.receive_json() == {"type": "vad", "state": "speech_start"}
        assert ws.receive_json() == {"type": "vad", "state": "speech_end"}
        assert ws.receive_json() == {
            "type": "transcript",
            "role": "user",
            "text": "Aai hospital mein hai",
            "final": True,
        }
        assert ws.receive_bytes() == REPLY_AUDIO
        assert ws.receive_json()["role"] == "agent"
        done = ws.receive_json()
        assert done["type"] == "turn_complete"
        assert done["timing"]["speech_end_source"] == "server_vad"
        assert done["timing"]["speech_end_to_first_audio_ms"] >= 0
        assert done["timing"]["turn"] == 1
    blob = agent.requests[0].blob
    assert blob is not None
    assert (blob.mime_type, blob.data) == ("audio/pcm;rate=16000", AUDIO_FRAME)
    assert agent.ended == [(str(uuid.UUID(int=7)), "session-1")]


async def confirms_aloud(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
    seen.append(await queue.get())
    yield event(input_transcription=types.Transcription(text="haan approve", finished=False))
    yield event(input_transcription=types.Transcription(text="1,60,000 aur 30,000", finished=True))
    yield event(turn_complete=True)
    await until_closed(queue, seen)


def test_a_final_transcript_is_checked_as_the_pending_spoken_confirmation(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    answer = {
        "type": "approval",
        "approval_id": str(uuid.UUID(int=9)),
        "matched": True,
        "reason": "ok",
        "status": "awaiting_signature",
        "heard": ["30000.00", "160000.00"],
        "missing": [],
        "extra": [],
    }
    approvals = FakeApprovals(answer)
    agent = FakeAgent(confirms_aloud)
    with client_for(agent, approvals).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_bytes(AUDIO_FRAME)
        assert ws.receive_json()["final"] is False
        assert ws.receive_json()["final"] is True
        assert ws.receive_json() == answer
        assert ws.receive_json()["type"] == "turn_complete"
    # The whole turn is checked, by code, not the model's reading of it.
    assert approvals.heard == [(str(uuid.UUID(int=7)), "haan approve 1,60,000 aur 30,000")]
    told = [part.text for r in agent.requests if r.content for part in r.content.parts or []]
    assert told and "fingerprint or face" in str(told[-1])


def test_turn_timings_are_logged_without_transcripts(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    handler = ListHandler()
    records = handler.records
    bridge_logger = logging.getLogger("voice_gateway.bridge")
    bridge_logger.addHandler(handler)
    bridge_logger.setLevel(logging.INFO)
    try:
        with client_for(FakeAgent(reply_after_speech)).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
            ws.receive_json()
            ws.send_bytes(AUDIO_FRAME)
            while ws.receive().get("text", "").find("turn_complete") < 0:
                pass
    finally:
        bridge_logger.removeHandler(handler)
    turns = [r for r in records if r.getMessage() == "voice turn"]
    assert len(turns) == 1
    fields = turns[0].__dict__
    assert fields["session_id"] == "session-1"
    assert fields["speech_end_source"] == "server_vad"
    assert isinstance(fields["speech_end_to_first_audio_ms"], int)
    assert "Aai" not in str(fields)


def test_barge_in_tells_the_client_to_drop_queued_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    with client_for(FakeAgent(barge_in)).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_bytes(AUDIO_FRAME)
        assert ws.receive_bytes() == REPLY_AUDIO
        assert ws.receive_json() == {"type": "vad", "state": "speech_start"}
        assert ws.receive_json() == {"type": "interrupted"}
        done = ws.receive_json()
        assert done["type"] == "turn_complete"
        # The interruption closed the agent's turn; the trailing turn_complete is not a second turn.
        assert done["timing"] is None


def test_push_to_talk_sends_activity_signals(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    agent = FakeAgent(listen_only)
    with client_for(agent).websocket_connect("/ws/voice?vad=manual", headers=DEV_USER) as ws:
        assert ws.receive_json()["vad"] == "manual"
        ws.send_json({"type": "activity_start"})
        ws.send_bytes(AUDIO_FRAME)
        ws.send_json({"type": "activity_end"})
        ws.send_json({"type": "close"})
    assert [bool(r.activity_start) for r in agent.requests] == [True, False, False]
    assert agent.requests[2].activity_end is not None
    detection = agent.run_configs[0].realtime_input_config
    assert detection is not None and detection.automatic_activity_detection is not None
    assert detection.automatic_activity_detection.disabled is True


def test_activity_signals_need_push_to_talk_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    agent = FakeAgent(listen_only)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_json({"type": "activity_start"})
        assert ws.receive_json()["code"] == "vad_is_automatic"
        ws.send_json({"type": "close"})
    assert agent.requests == []


@pytest.mark.parametrize(
    ("frame", "code"),
    [(b"\x00\x01\x02", "bad_audio"), (b"\x00" * 16_002, "bad_audio"), ("not json", "bad_message")],
)
def test_bad_frames_get_an_error_and_the_session_continues(
    monkeypatch: pytest.MonkeyPatch, frame: bytes | str, code: str
) -> None:
    make_settings(monkeypatch)
    agent = FakeAgent(listen_only)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        if isinstance(frame, bytes):
            ws.send_bytes(frame)
        else:
            ws.send_text(frame)
        assert ws.receive_json()["code"] == code
        ws.send_bytes(AUDIO_FRAME)
        ws.send_json({"type": "close"})
    assert len(agent.requests) == 1


def test_typed_text_goes_to_the_agent(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    agent = FakeAgent(listen_only)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_json({"type": "text", "text": "Baba ki policy hai"})
        ws.send_json({"type": "close"})
    content = agent.requests[0].content
    assert content is not None and content.parts is not None
    assert content.parts[0].text == "Baba ki policy hai"


def test_a_failed_live_session_closes_with_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    agent = FakeAgent(fails)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_bytes(AUDIO_FRAME)
        assert ws.receive_json()["code"] == "live_session_failed"
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
    assert closed.value.code == 1011
    assert agent.ended == [(str(uuid.UUID(int=7)), "session-1")]


# --- who may connect --------------------------------------------------------------------------------------------


def closed_with(client: TestClient, url: str = "/ws/voice", **kwargs: Any) -> int:
    with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(url, **kwargs) as ws:
        ws.receive_json()
    return closed.value.code


def test_not_signed_in_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    client = client_for(FakeAgent(listen_only))
    assert closed_with(client) == 4401
    assert closed_with(client, headers={"Authorization": "Bearer not-a-token"}) == 4401


def test_dev_user_header_is_ignored_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch, SAATHI_ENV="production")
    assert closed_with(client_for(FakeAgent(listen_only)), headers=DEV_USER) == 4401


def test_browser_sends_the_access_token_as_a_subprotocol(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    user_id = uuid.uuid4()
    token, _ = issue_access(user_id, uuid.uuid4())
    agent = FakeAgent(listen_only)
    with client_for(agent).websocket_connect("/ws/voice", subprotocols=["saathi.bearer", token]) as ws:
        assert ws.accepted_subprotocol == "saathi.bearer"
        assert ws.receive_json()["type"] == "ready"
        ws.send_json({"type": "close"})
    assert agent.ended == [(str(user_id), "session-1")]


def test_bad_settings_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    assert closed_with(client_for(FakeAgent(listen_only)), "/ws/voice?vad_start=loud", headers=DEV_USER) == 4400


def test_voice_without_vertex_ai_settings_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch)
    client = TestClient(create_app(live_agent=AdkLiveAgent(settings), sessions=MemorySessions()))
    assert closed_with(client, headers=DEV_USER) == 1013


def test_voice_without_google_credentials_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = make_settings(monkeypatch, credentials=False, GOOGLE_CLOUD_PROJECT="synthetic-project")
    client = TestClient(create_app(live_agent=AdkLiveAgent(settings), sessions=MemorySessions()))
    with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
    assert closed.value.code == 1013
    assert "Google credentials" in closed.value.reason


# --- limits and trace ids (G7) ----------------------------------------------------------------------------------

TRACE = "4bf92f3577b34da6a3ce929d0e0e4736"
USAGE = types.GenerateContentResponseUsageMetadata(
    prompt_token_count=1000,
    prompt_tokens_details=[
        types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=400),
        types.ModalityTokenCount(modality=types.MediaModality.TEXT, token_count=600),
    ],
    candidates_token_count=300,
    candidates_tokens_details=[types.ModalityTokenCount(modality=types.MediaModality.AUDIO, token_count=300)],
)


def with_rules(monkeypatch: pytest.MonkeyPatch, **caps: Any) -> None:
    from dataclasses import replace

    import voice_gateway.limits as limits

    base = limits.session_rules()
    admission = {key: caps.pop(key) for key in ("max_concurrent_per_user", "daily_budget_usd") if key in caps}
    rules = replace(base, caps=replace(base.caps, **caps), **admission)
    monkeypatch.setattr(limits, "session_rules", lambda: rules)
    monkeypatch.setattr(voice_gateway.main, "session_rules", lambda: rules)


async def one_paid_turn(queue: LiveRequestQueue, seen: list[LiveRequest]) -> AsyncIterator[Event]:
    seen.append(await queue.get())
    yield audio_event()
    yield event(usage_metadata=USAGE)
    yield event(turn_complete=True)
    await until_closed(queue, seen)


def test_ready_carries_the_trace_and_the_caps_and_the_session_is_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    sessions = MemorySessions()
    headers = {**DEV_USER, "traceparent": f"00-{TRACE}-00f067aa0ba902b7-01"}
    with client_for(FakeAgent(one_paid_turn), sessions=sessions).websocket_connect("/ws/voice", headers=headers) as ws:
        ready = ws.receive_json()
        assert ready["trace_id"] == TRACE
        assert ready["limits"] == {"max_session_seconds": 900.0, "max_input_audio_seconds": 600.0, "max_turns": 60}
        ws.send_bytes(AUDIO_FRAME)
        assert ws.receive_bytes() == REPLY_AUDIO
        assert ws.receive_json()["type"] == "turn_complete"
        ws.send_json({"type": "close"})
    (row,) = sessions.rows.values()
    assert (row["trace_id"], row["end_reason"], row["turns"], row["cost_basis"]) == (TRACE, "client_closed", 1, "usage")
    assert row["cost_usd"] == Decimal("0.0052") and row["tokens"]["output_audio"] == 300
    assert row["input_audio_seconds"] == Decimal("0.1")


def test_the_cost_cap_ends_the_session_after_the_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    with_rules(monkeypatch, max_cost_usd=Decimal("0.005"))
    sessions, agent = MemorySessions(), FakeAgent(one_paid_turn)
    with client_for(agent, sessions=sessions).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_bytes(AUDIO_FRAME)
        ws.receive_bytes()
        assert ws.receive_json()["type"] == "turn_complete"
        limit = ws.receive_json()
        assert (limit["type"], limit["reason"]) == ("session_limit", "cost_cap")
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
    assert closed.value.code == 4408
    assert next(iter(sessions.rows.values()))["end_reason"] == "cost_cap"
    assert agent.ended == [(str(uuid.UUID(int=7)), "session-1")]


def test_near_a_cap_the_user_and_the_agent_are_told_to_wrap_up(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    with_rules(monkeypatch, max_cost_usd=Decimal("0.006"))
    agent = FakeAgent(one_paid_turn)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        ws.send_bytes(AUDIO_FRAME)
        ws.receive_bytes()
        ws.receive_json()
        assert ws.receive_json()["type"] == "session_limit_warning"
        ws.send_json({"type": "close"})
    notes = [r.content.parts[0].text for r in agent.requests if r.content and r.content.parts]
    assert any("nearly at its limit" in (note or "") for note in notes)


def test_the_listening_cap_is_checked_without_any_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    import voice_gateway.bridge as bridge

    make_settings(monkeypatch)
    with_rules(monkeypatch, max_input_audio_seconds=0.2)
    monkeypatch.setattr(bridge, "WATCH_SECONDS", 0.02)
    agent = FakeAgent(listen_only)
    with client_for(agent).websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
        for _ in range(3):
            ws.send_bytes(AUDIO_FRAME)
        limit = ws.receive_json()
        assert limit["reason"] == "input_audio_cap"
        ws.send_bytes(AUDIO_FRAME)  # dropped: nothing more goes to the model
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
    assert closed.value.code == 4408
    assert sum(1 for r in agent.requests if r.blob) == 3


def test_too_many_open_sessions_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    with_rules(monkeypatch, max_concurrent_per_user=1)
    client = client_for(FakeAgent(listen_only))
    with client.websocket_connect("/ws/voice", headers=DEV_USER) as first:
        first.receive_json()
        assert closed_with(client, headers=DEV_USER) == 4429
        first.send_json({"type": "close"})


def test_the_hourly_session_limit_counts_recorded_sessions(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime

    make_settings(monkeypatch)
    sessions = MemorySessions()
    now = datetime.now(UTC)
    for n in range(12):
        sessions.rows[f"old-{n}"] = {"user_id": str(uuid.UUID(int=7)), "started_at": now}
    assert closed_with(client_for(FakeAgent(listen_only), sessions=sessions), headers=DEV_USER) == 4429


def test_voice_pauses_for_the_day_at_the_daily_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime

    make_settings(monkeypatch)
    with_rules(monkeypatch, daily_budget_usd=Decimal("1.00"))
    sessions = MemorySessions()
    sessions.rows["spent"] = {"user_id": "someone", "started_at": datetime.now(UTC), "cost_usd": Decimal("1.00")}
    client = client_for(FakeAgent(listen_only), sessions=sessions)
    with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect("/ws/voice", headers=DEV_USER) as ws:
        ws.receive_json()
    assert closed.value.code == 1013 and "paused for today" in closed.value.reason


def test_connection_attempts_are_limited_per_address(monkeypatch: pytest.MonkeyPatch) -> None:
    make_settings(monkeypatch)
    client = client_for(FakeAgent(listen_only))
    for _ in range(30):
        with client.websocket_connect("/ws/voice", headers=DEV_USER) as ws:
            ws.receive_json()
            ws.send_json({"type": "close"})
    assert closed_with(client, headers=DEV_USER) == 4429


def test_session_logs_carry_the_trace(monkeypatch: pytest.MonkeyPatch) -> None:
    import json as jsonlib

    from core.observability.logging import JsonFormatter

    class Formatted(logging.Handler):
        """Formats at emit time, inside the session's context, as the real JSON handler does."""

        def __init__(self) -> None:
            super().__init__()
            self.setFormatter(JsonFormatter())
            self.lines: list[dict[str, Any]] = []

        def emit(self, record: logging.LogRecord) -> None:
            self.lines.append(jsonlib.loads(self.format(record)))

    from opentelemetry import trace as otel

    make_settings(monkeypatch)
    # Without an OpenTelemetry exporter (the gateway's default) the session's own trace names the lines. Other tests
    # may leave instrumentation behind, whose spans would otherwise win.
    monkeypatch.setattr(otel, "get_current_span", lambda *_: otel.INVALID_SPAN)
    handler = Formatted()
    logger = logging.getLogger("voice_gateway")
    logger.addHandler(handler)
    level = logger.level
    logger.setLevel(logging.INFO)
    try:
        headers = {**DEV_USER, "X-Cloud-Trace-Context": f"{TRACE}/123;o=1"}
        with client_for(FakeAgent(listen_only)).websocket_connect("/ws/voice", headers=headers) as ws:
            ws.receive_json()
            ws.send_json({"type": "close"})
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    lines = handler.lines
    ended = next(line for line in lines if line["message"] == "voice session ended")
    assert ended["trace_id"] == TRACE and ended["end_reason"] == "client_closed"
    assert all(line["trace_id"] == TRACE for line in lines)
