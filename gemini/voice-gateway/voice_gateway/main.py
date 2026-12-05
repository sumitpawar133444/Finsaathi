"""Voice gateway: `WS /ws/voice` streams the user's voice to the FinSaathi agent on the Gemini Live API and back.

Connect with an access token (see voice_gateway/auth.py) and optional query settings: `vad=auto|manual`,
`vad_start=default|low|high`, `vad_end=default|low|high`. The first message is
`{"type": "ready", ...}` (with the session's `trace_id` and its caps); the protocol after that is in
voice_gateway/bridge.py. Limits are in voice_gateway/limits.py.
Close codes: 4401 not signed in, 4400 bad settings, 4429 too many sessions or connections, 4408 a session cap was
reached, 1013 voice not configured or paused for today, 1011 the voice session failed.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, FastAPI, WebSocket
from google.adk.agents.live_request_queue import LiveRequestQueue
from google.adk.agents.run_config import RunConfig
from google.adk.apps import App
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from core.config import get_settings
from core.observability.logging import configure_logging, request_id_var
from core.observability.trace_context import from_headers, trace_var
from gemini.agents.finsaathi.agent import build_voice_agent
from gemini.agents.finsaathi.tools import USER_ID_KEY
from gemini.health import Check, check, health_router
from gemini.settings import GeminiSettings, get_gemini_settings
from voice_gateway.approvals import DatabaseApprovals, SpokenRouter
from voice_gateway.auth import identify
from voice_gateway.bridge import LiveAgent, VoiceBridge
from voice_gateway.config import INPUT_SAMPLE_RATE, OUTPUT_SAMPLE_RATE, OptionsError, build_run_config, options_from
from voice_gateway.instructions import VOICE_INSTRUCTION
from voice_gateway.limits import Admission, DatabaseSessions, SessionMeter, SessionStore, session_rules, utc_now

logger = logging.getLogger(__name__)

APP_NAME = "finsaathi"
NOT_SIGNED_IN = 4401
BAD_SETTINGS = 4400
NOT_CONFIGURED = 1013


class VoiceUnavailable(Exception):
    """Voice can't start (e.g. Vertex AI is not configured). The message is safe to show."""


class AdkLiveAgent:
    """FinSaathi's voice agent on the Live model, run by ADK's live runner, with the specialists as tools."""

    def __init__(self, settings: GeminiSettings) -> None:
        self._settings = settings
        self._sessions = InMemorySessionService()
        app = App(
            name=APP_NAME,
            root_agent=build_voice_agent(settings.gemini_live_model, settings.gemini_model, VOICE_INSTRUCTION),
        )
        self._runner = Runner(app=app, session_service=self._sessions)

    async def start_session(self, user_id: str) -> str:
        if missing := self._settings.missing_vertex():
            raise VoiceUnavailable(f"Voice is not configured ({', '.join(missing)}).")
        # Tools act for this user (and only through the gateway's consent and family checks).
        session = await self._sessions.create_session(app_name=APP_NAME, user_id=user_id, state={USER_ID_KEY: user_id})
        return session.id

    def run_live(
        self, *, user_id: str, session_id: str, live_request_queue: LiveRequestQueue, run_config: RunConfig
    ) -> AsyncIterator[Event]:
        return self._runner.run_live(
            user_id=user_id, session_id=session_id, live_request_queue=live_request_queue, run_config=run_config
        )

    async def end_session(self, user_id: str, session_id: str) -> None:
        await self._sessions.delete_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)


router = APIRouter()


def _reason(text: str) -> str:
    # A close reason may carry at most 123 bytes.
    return text.encode()[:123].decode(errors="ignore")


@router.websocket("/ws/voice")
async def voice(websocket: WebSocket) -> None:
    trace = from_headers(dict(websocket.headers))
    trace_token = trace_var.set(trace)
    try:
        await _voice(websocket, trace.trace_id)
    finally:
        trace_var.reset(trace_token)


async def _voice(websocket: WebSocket, trace_id: str) -> None:
    settings = get_gemini_settings()
    user_id, subprotocol = identify(websocket, production=settings.env == "production")
    # Accept before any close, so clients see the close code rather than a bare 403.
    await websocket.accept(subprotocol=subprotocol)
    if user_id is None:
        await websocket.close(code=NOT_SIGNED_IN, reason="Sign in first.")
        return
    try:
        options = options_from(settings, websocket.query_params)
    except OptionsError as error:
        await websocket.close(code=BAD_SETTINGS, reason=str(error))
        return
    admission: Admission = websocket.app.state.admission
    user = str(user_id)
    refusal = await admission.admit(user, websocket.client.host if websocket.client else "unknown", utc_now())
    if refusal is not None:
        logger.info("voice session refused", extra={"close_code": refusal.code, "reason": refusal.reason})
        await websocket.close(code=refusal.code, reason=_reason(refusal.reason))
        return
    agent: LiveAgent = websocket.app.state.live_agent
    try:
        session_id = await agent.start_session(user)
    except VoiceUnavailable as error:
        await websocket.close(code=NOT_CONFIGURED, reason=_reason(str(error)))
        return
    request_token = request_id_var.set(session_id)
    rules = session_rules()
    meter = SessionMeter(rules)
    reason = "failed"
    admission.opened(user)
    try:
        await admission.store.start(user, session_id, trace_id, utc_now())
        logger.info("voice session started", extra={"session_id": session_id, "vad": options.vad})
        await websocket.send_json(
            {
                "type": "ready",
                "session_id": session_id,
                "trace_id": trace_id,
                "vad": options.vad,
                "input": {"encoding": "pcm_s16le", "sample_rate": INPUT_SAMPLE_RATE, "channels": 1},
                "output": {"encoding": "pcm_s16le", "sample_rate": OUTPUT_SAMPLE_RATE, "channels": 1},
                "limits": {
                    "max_session_seconds": rules.caps.max_session_seconds,
                    "max_input_audio_seconds": rules.caps.max_input_audio_seconds,
                    "max_turns": rules.caps.max_turns,
                },
            }
        )
        bridge = VoiceBridge(
            websocket,
            agent,
            user_id=user,
            session_id=session_id,
            options=options,
            run_config=build_run_config(settings, options),
            approvals=websocket.app.state.approvals,
            meter=meter,
        )
        reason = await bridge.run()
    finally:
        admission.closed(user)
        await agent.end_session(user, session_id)
        summary = meter.summary()
        try:
            await admission.store.finish(session_id, utc_now(), reason, summary)
        except Exception:
            logger.exception("voice session record could not be saved", extra={"session_id": session_id})
        logger.info(
            "voice session ended",
            extra={
                "session_id": session_id,
                "end_reason": reason,
                "turns": summary["turns"],
                "cost_usd": str(summary["cost_usd"]),
                "cost_basis": summary["cost_basis"],
                "input_audio_seconds": str(summary["input_audio_seconds"]),
                "output_audio_seconds": str(summary["output_audio_seconds"]),
            },
        )
        request_id_var.reset(request_token)


def _checks(settings: GeminiSettings) -> dict[str, Check]:
    return {"vertex_ai": check(settings.missing_vertex())}


def create_app(
    live_agent: LiveAgent | None = None,
    approvals: SpokenRouter | None = None,
    sessions: SessionStore | None = None,
) -> FastAPI:
    settings = get_gemini_settings()
    settings.export_google_env()
    app = FastAPI(title="FinSaathi voice gateway", docs_url=None, redoc_url=None)
    app.state.live_agent = live_agent or AdkLiveAgent(settings)
    app.state.approvals = approvals or DatabaseApprovals()
    app.state.admission = Admission(sessions or DatabaseSessions())
    app.include_router(health_router("voice-gateway", _checks))
    app.include_router(router)
    return app


configure_logging(get_settings().log_level, get_settings().log_format, get_settings().gcp_project)
app = create_app()
