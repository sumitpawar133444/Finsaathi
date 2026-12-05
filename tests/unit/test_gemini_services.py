from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import gemini.health
import gemini.settings
from gemini.agents.finsaathi.agent import root_agent
from gemini.agents.main import create_app as agents_app
from gemini.claims_exchange.main import create_app as claims_exchange_app
from gemini.settings import GeminiSettings
from voice_gateway.main import create_app as voice_gateway_app


def use_settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> None:
    monkeypatch.setattr(gemini.settings, "vertex_credentials_found", lambda: True)
    for field in GeminiSettings.model_fields.values():
        if field.alias:
            monkeypatch.delenv(field.alias, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    settings = GeminiSettings(_env_file=None)
    monkeypatch.setattr(gemini.health, "get_gemini_settings", lambda: settings)


@pytest.mark.parametrize(
    ("create_app", "service"),
    [
        (voice_gateway_app, "voice-gateway"),
        (agents_app, "agents"),
        (claims_exchange_app, "claims-exchange"),
    ],
)
def test_every_service_answers_health(
    monkeypatch: pytest.MonkeyPatch, create_app: Callable[[], FastAPI], service: str
) -> None:
    use_settings(monkeypatch)
    response = TestClient(create_app()).get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == service
    assert body["integrations_mode"] == "sandbox"


def test_health_names_missing_settings_without_values(monkeypatch: pytest.MonkeyPatch) -> None:
    use_settings(monkeypatch)
    monkeypatch.setattr(gemini.settings, "vertex_credentials_found", lambda: False)
    checks = TestClient(agents_app()).get("/health").json()["checks"]
    assert checks["vertex_ai"] == {
        "configured": False,
        "missing": ["GOOGLE_CLOUD_PROJECT", gemini.settings.ADC_MISSING],
    }


def test_offline_mode_shows_in_health(monkeypatch: pytest.MonkeyPatch) -> None:
    use_settings(monkeypatch, INTEGRATIONS_MODE="offline")
    assert TestClient(agents_app()).get("/health").json()["integrations_mode"] == "offline"


def test_agents_service_loads_the_orchestrator(monkeypatch: pytest.MonkeyPatch) -> None:
    use_settings(monkeypatch)
    assert TestClient(agents_app()).get("/list-apps").json() == ["finsaathi"]


def test_orchestrator_has_the_planned_sub_agents() -> None:
    assert root_agent.name == "finsaathi"
    assert [agent.name for agent in root_agent.sub_agents] == ["intake", "evidence", "planner", "action", "guardrail"]
