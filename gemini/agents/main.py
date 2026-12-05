"""Local agents service: ADK's FastAPI server over gemini/agents, the same code Agent Engine runs in G6."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.routing import APIRoute
from google.adk.cli.fast_api import get_fast_api_app

from gemini.health import Check, check, health_router
from gemini.settings import GeminiSettings, get_gemini_settings

AGENTS_DIR = Path(__file__).resolve().parent


def _checks(settings: GeminiSettings) -> dict[str, Check]:
    return {"vertex_ai": check(settings.missing_vertex())}


def create_app() -> FastAPI:
    settings = get_gemini_settings()
    settings.export_google_env()
    # In-memory sessions: nothing is written next to the agent code.
    app = get_fast_api_app(agents_dir=str(AGENTS_DIR), web=settings.agents_web_ui, use_local_storage=False)
    # ADK registers a bare {"status": "ok"} /health; replace it with the one every Gemini service shares.
    app.router.routes[:] = [r for r in app.router.routes if not (isinstance(r, APIRoute) and r.path == "/health")]
    app.include_router(health_router("agents", _checks))
    return app


app = create_app()
