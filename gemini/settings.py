from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent
# Vertex AI needs a signed-in identity: ADC, a service account, or an API key bound to a service account.
ADC_MISSING = "Google credentials (gcloud ADC, a service account or GOOGLE_API_KEY)"


def vertex_credentials_found() -> bool:
    """Whether Application Default Credentials exist, without google.auth.default()'s slow metadata-server probe."""
    if os.environ.get("K_SERVICE"):
        # Cloud Run: the service's own service account, from the metadata server.
        return True
    if key_file := os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        return Path(key_file).is_file()
    if config_dir := os.environ.get("CLOUDSDK_CONFIG"):
        gcloud = Path(config_dir)
    elif os.name == "nt":
        gcloud = Path(os.environ.get("APPDATA", "")) / "gcloud"
    else:
        gcloud = Path.home() / ".config" / "gcloud"
    return (gcloud / "application_default_credentials.json").is_file()


IntegrationsMode = Literal["sandbox", "offline"]
# "default" leaves the Live API's own value in place.
Sensitivity = Literal["default", "low", "high"]


class GeminiSettings(BaseSettings):
    """Settings shared by every service under gemini/. Read from the environment, then the repo's .env."""

    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore", populate_by_name=True)

    env: Literal["dev", "test", "production"] = Field(default="dev", alias="SAATHI_ENV")
    # sandbox: real provider sandboxes (AA, NHCX). offline: local mocks, a fallback only and never in production.
    integrations_mode: IntegrationsMode = Field(default="sandbox", alias="INTEGRATIONS_MODE")

    google_cloud_project: str = Field(default="", alias="GOOGLE_CLOUD_PROJECT")
    # Vertex AI location for Live sessions; the SDKs read this name. gemini-3.8-live answered in us-central1 and was
    # refused in global (1 Dec 2026). TODO(verify): latency from India (measure in G5).
    google_cloud_location: str = Field(default="us-central1", alias="GOOGLE_CLOUD_LOCATION")
    # Vertex AI location for text calls: gemini-3.8-flash answered only in global (404 in us-central1, asia-south1).
    gemini_text_location: str = Field(default="global", alias="GEMINI_TEXT_LOCATION")
    google_genai_use_vertexai: bool = Field(default=True, alias="GOOGLE_GENAI_USE_VERTEXAI")
    # Optional. With Vertex AI, a key bound to a service account (express mode) instead of ADC; without Vertex AI, a
    # Gemini Developer API key. The service account needs the Vertex AI User role. Empty: ADC.
    google_api_key: SecretStr = Field(default=SecretStr(""), alias="GOOGLE_API_KEY")
    gemini_model: str = Field(default="gemini-3.8-flash", alias="GEMINI_MODEL")
    gemini_live_model: str = Field(default="gemini-3.8-live", alias="GEMINI_LIVE_MODEL")

    # Serve ADK's developer web UI from the agents service (local only).
    agents_web_ui: bool = Field(default=False, alias="AGENTS_WEB_UI")

    # Voice gateway: automatic voice activity detection, per session overridable by the client. Unset values keep the
    # Live API defaults; the voice bench (G5) picks values for noisy rooms.
    voice_vad_start_sensitivity: Sensitivity = Field(default="default", alias="VOICE_VAD_START_SENSITIVITY")
    voice_vad_end_sensitivity: Sensitivity = Field(default="default", alias="VOICE_VAD_END_SENSITIVITY")
    voice_vad_prefix_padding_ms: int | None = Field(default=None, ge=0, le=2000, alias="VOICE_VAD_PREFIX_PADDING_MS")
    voice_vad_silence_ms: int | None = Field(default=None, ge=0, le=5000, alias="VOICE_VAD_SILENCE_MS")
    # A prebuilt Live API voice (e.g. Aoede); empty keeps the model's default.
    voice_name: str = Field(default="", alias="VOICE_NAME")
    # Carry a conversation past the Live API's ~10 minute connection limit.
    voice_session_resumption: bool = Field(default=True, alias="VOICE_SESSION_RESUMPTION")

    @model_validator(mode="after")
    def _no_offline_in_production(self) -> GeminiSettings:
        if self.env == "production" and self.integrations_mode == "offline":
            raise ValueError("INTEGRATIONS_MODE=offline is not allowed in production")
        return self

    def missing_vertex(self) -> list[str]:
        if self.google_api_key.get_secret_value():
            return []
        missing = [name for name, value in (("GOOGLE_CLOUD_PROJECT", self.google_cloud_project),) if not value]
        if not vertex_credentials_found():
            missing.append(ADC_MISSING)
        return missing

    def genai_client_kwargs(self, *, live: bool = False) -> dict[str, Any]:
        """google.genai.Client arguments for Gemini calls. Empty: the SDK's own environment settings.

        Live sessions go to GOOGLE_CLOUD_LOCATION and text calls to GEMINI_TEXT_LOCATION, since each model is served
        in different places. An API key is passed explicitly: in Vertex AI mode an environment GOOGLE_CLOUD_PROJECT
        would otherwise win over an environment GOOGLE_API_KEY. With a key, text calls use the express endpoint with
        no location at all: a regional one, or even location="global", has no project to bill and answers 403
        CONSUMER_INVALID.
        """
        key = self.google_api_key.get_secret_value()
        if not self.google_genai_use_vertexai:
            return {"vertexai": False, "api_key": key} if key else {}
        if key:
            if live:
                return {"vertexai": True, "api_key": key, "location": self.google_cloud_location}
            return {"vertexai": True, "api_key": key}
        if live or not self.google_cloud_project:
            return {}
        return {"vertexai": True, "project": self.google_cloud_project, "location": self.gemini_text_location}

    def export_google_env(self) -> None:
        """Put the Vertex AI settings in os.environ, where google-genai and ADK read them; explicit env wins."""
        os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE" if self.google_genai_use_vertexai else "FALSE")
        os.environ.setdefault("GOOGLE_CLOUD_LOCATION", self.google_cloud_location)
        if self.google_cloud_project:
            os.environ.setdefault("GOOGLE_CLOUD_PROJECT", self.google_cloud_project)
        if key := self.google_api_key.get_secret_value():
            os.environ.setdefault("GOOGLE_API_KEY", key)


@lru_cache
def get_gemini_settings() -> GeminiSettings:
    return GeminiSettings()
