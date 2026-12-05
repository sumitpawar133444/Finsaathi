from __future__ import annotations

import os
from pathlib import Path

import pytest
from pydantic import ValidationError

import gemini.settings
from gemini.settings import ADC_MISSING, GeminiSettings, vertex_credentials_found


def isolated(monkeypatch: pytest.MonkeyPatch, credentials: bool = True, **env: str) -> GeminiSettings:
    """Settings from `env` alone: no developer .env, no stray variables from the shell, no machine credentials."""
    monkeypatch.setattr(gemini.settings, "vertex_credentials_found", lambda: credentials)
    for field in GeminiSettings.model_fields.values():
        if field.alias:
            monkeypatch.delenv(field.alias, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return GeminiSettings(_env_file=None)


def test_defaults_to_sandbox_on_vertex_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch)
    assert settings.integrations_mode == "sandbox"
    assert settings.google_genai_use_vertexai is True


def test_rejects_unknown_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError):
        isolated(monkeypatch, INTEGRATIONS_MODE="mock")


def test_offline_is_refused_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError, match="offline is not allowed in production"):
        isolated(monkeypatch, SAATHI_ENV="production", INTEGRATIONS_MODE="offline")
    assert isolated(monkeypatch, SAATHI_ENV="production", INTEGRATIONS_MODE="sandbox").integrations_mode == "sandbox"


def test_vertex_lists_missing_settings_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    assert isolated(monkeypatch).missing_vertex() == ["GOOGLE_CLOUD_PROJECT"]


def test_vertex_needs_signed_in_credentials_as_well_as_a_project(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch, credentials=False, GOOGLE_CLOUD_PROJECT="synthetic-project")
    assert settings.missing_vertex() == [ADC_MISSING]
    assert isolated(monkeypatch, GOOGLE_CLOUD_PROJECT="synthetic-project").missing_vertex() == []


def test_credentials_are_found_from_a_key_file_gcloud_or_cloud_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("K_SERVICE", "GOOGLE_APPLICATION_CREDENTIALS", "CLOUDSDK_CONFIG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(tmp_path))
    assert vertex_credentials_found() is False
    (tmp_path / "application_default_credentials.json").write_text("{}")
    assert vertex_credentials_found() is True
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(tmp_path / "missing.json"))
    assert vertex_credentials_found() is False
    monkeypatch.setenv("K_SERVICE", "voice-gateway")
    assert vertex_credentials_found() is True


def test_without_a_key_the_sdk_uses_its_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    assert isolated(monkeypatch).genai_client_kwargs() == {}
    assert isolated(monkeypatch).genai_client_kwargs(live=True) == {}


def test_with_adc_text_calls_go_to_the_text_location(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch, GOOGLE_CLOUD_PROJECT="synthetic-project")
    # gemini-3.8-flash is served in global; Live sessions keep GOOGLE_CLOUD_LOCATION from the environment.
    assert settings.genai_client_kwargs() == {"vertexai": True, "project": "synthetic-project", "location": "global"}
    assert settings.genai_client_kwargs(live=True) == {}


def test_a_vertex_api_key_replaces_adc_with_the_location_only_for_live(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch, credentials=False, GOOGLE_API_KEY="synthetic-test-key")
    assert settings.missing_vertex() == []
    assert settings.genai_client_kwargs(live=True) == {
        "vertexai": True,
        "api_key": "synthetic-test-key",
        "location": "us-central1",
    }
    # Text calls with a key go to the global express endpoint; a regional one answers 403 CONSUMER_INVALID.
    assert settings.genai_client_kwargs() == {"vertexai": True, "api_key": "synthetic-test-key"}
    assert "synthetic-test-key" not in repr(settings)


def test_a_developer_api_key_skips_vertex(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch, GOOGLE_API_KEY="synthetic-test-key", GOOGLE_GENAI_USE_VERTEXAI="false")
    assert settings.genai_client_kwargs() == {"vertexai": False, "api_key": "synthetic-test-key"}


def test_export_google_env_includes_the_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch, GOOGLE_API_KEY="synthetic-test-key")
    monkeypatch.delenv("GOOGLE_API_KEY")
    settings.export_google_env()
    assert os.environ["GOOGLE_API_KEY"] == "synthetic-test-key"


def test_export_google_env_keeps_explicit_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = isolated(monkeypatch, GOOGLE_CLOUD_PROJECT="synthetic-project")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "europe-west4")
    settings.export_google_env()
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "synthetic-project"
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "europe-west4"
    assert os.environ["GOOGLE_GENAI_USE_VERTEXAI"] == "TRUE"
