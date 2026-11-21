from __future__ import annotations

import contextlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, NoSuchModuleError

REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_SQLITE_URL = f"sqlite:///{(REPO_ROOT / 'data' / 'saathi2.sqlite3').as_posix()}"


class DatabaseUrlError(ValueError):
    """The configured database URL can't be used. The message never contains the password."""


def clean_database_url(value: str) -> str:
    """Drop surrounding whitespace and one pair of matching quotes, as pasted into a hosting dashboard."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    return value


def to_sqlalchemy_url(value: str, variable: str = "DATABASE_URL") -> str:
    """Normalise a database URL for SQLAlchemy, or raise DatabaseUrlError naming `variable`."""
    url = clean_database_url(value)
    # Plain postgresql:// would select psycopg2; this project ships psycopg 3. Some hosts hand out the older
    # postgres:// scheme, which SQLAlchemy does not accept at all.
    for scheme in ("postgresql://", "postgres://"):
        if url.startswith(scheme):
            url = "postgresql+psycopg://" + url.removeprefix(scheme)
            break
    try:
        make_url(url).get_dialect()
    except (ArgumentError, NoSuchModuleError, ValueError):
        # `from None`: SQLAlchemy's own errors can quote parts of the URL.
        raise DatabaseUrlError(_invalid_url_message(variable, url)) from None
    return url


def _invalid_url_message(variable: str, url: str) -> str:
    scheme, separator, _ = url.partition("://")
    if not (separator and re.fullmatch(r"[A-Za-z][A-Za-z0-9+.\-]*", scheme)):
        scheme = "missing or unreadable"
    host = ""
    with contextlib.suppress(ArgumentError, ValueError):
        host = make_url(url).host or ""
    host_part = f', host "{host}"' if re.fullmatch(r"[A-Za-z0-9.\-]+", host) else ""
    return (
        f'{variable} is not a valid database URL (scheme "{scheme}"{host_part}). '
        "Use Render's Internal Database URL without quotes, e.g. postgresql://user:***@host/db, "
        f"or remove {variable} to use the SQLite fallback."
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore", populate_by_name=True)

    env: Literal["dev", "test", "production"] = Field(default="dev", alias="SAATHI_ENV")
    # Used when DATABASE_URL is unset or blank (a platform may set it to an empty value, which would otherwise win).
    # The API image points it at /data/db, which its non-root user can write.
    default_database_url: str = Field(default=REPO_SQLITE_URL, alias="SAATHI_DEFAULT_DATABASE_URL")
    database_url: str = Field(default="", alias="DATABASE_URL", validate_default=True)
    # "key_id:base64-32-bytes" pairs, comma separated. The active key encrypts; every listed key can decrypt.
    encryption_keys: str = Field(default="", alias="SAATHI_ENCRYPTION_KEYS")
    encryption_active_key: str = Field(default="", alias="SAATHI_ENCRYPTION_ACTIVE_KEY")
    # Base64 32 bytes; keys the HMAC blind indexes used to look up encrypted values (for example phone numbers).
    blind_index_key: str = Field(default="", alias="SAATHI_BLIND_INDEX_KEY")
    fixtures_dir: Path = Field(default=REPO_ROOT / "data" / "fixtures", alias="SAATHI_FIXTURES_DIR")
    # Where this API is reachable; the mock AA builds its consent-screen links and webhook target from it.
    public_url: str = Field(default="http://127.0.0.1:8200", alias="SAATHI_API_PUBLIC_URL")

    # Account Aggregator (spec §5). "mock" serves the synthetic fixture; "setu" uses Setu's sandbox FIU APIs.
    aa_provider: Literal["mock", "setu"] = Field(default="mock", alias="AA_PROVIDER")
    # Where the AA sends the user after they approve or reject (the app's deep link).
    aa_redirect_url: str = Field(default="saathi://consents/return", alias="AA_REDIRECT_URL")
    mock_aa_webhook_secret: str = Field(default="", alias="MOCK_AA_WEBHOOK_SECRET")
    mock_aa_deliver_webhooks: bool = Field(default=True, alias="MOCK_AA_DELIVER_WEBHOOKS")
    mock_aa_webhook_delay_seconds: float = Field(default=1.0, alias="MOCK_AA_WEBHOOK_DELAY_SECONDS")
    mock_aa_auto_approve_seconds: float | None = Field(default=None, alias="MOCK_AA_AUTO_APPROVE_SECONDS")
    setu_base_url: str = Field(default="https://fiu-sandbox.setu.co", alias="SETU_BASE_URL")
    setu_token_url: str = Field(default="https://uat.setu.co/api/v2/auth/token", alias="SETU_TOKEN_URL")
    setu_client_id: str = Field(default="", alias="SETU_CLIENT_ID")
    setu_client_secret: str = Field(default="", alias="SETU_CLIENT_SECRET")
    setu_product_instance_id: str = Field(default="", alias="SETU_PRODUCT_INSTANCE_ID")
    setu_webhook_token: str = Field(default="", alias="SETU_WEBHOOK_TOKEN")
    setu_jws_public_key_pem: str = Field(default="", alias="SETU_JWS_PUBLIC_KEY_PEM")

    # LLM for reading letters and phrasing drafts (spec §12). Providers and per-task chains are in config/llm.yaml;
    # a provider whose key is unset is skipped, so with no keys every task uses the deterministic mock.
    # Separate from v1's OPENAI_API_KEY so a v1 key in .env never switches the 2.0 API to a hosted model.
    openai_api_key: str = Field(default="", alias="SAATHI_OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="SAATHI_OPENAI_BASE_URL")

    # Observability (spec §14 M8). All off unless configured; none of them receive personal data.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO", alias="LOG_LEVEL")
    log_format: Literal["json", "text"] = Field(default="json", alias="LOG_FORMAT")
    # OTLP/HTTP collector base URL, e.g. http://otel-collector:4318. Empty disables tracing export.
    otel_endpoint: str = Field(default="", alias="OTEL_EXPORTER_OTLP_ENDPOINT")
    otel_service_name: str = Field(default="saathi-api", alias="OTEL_SERVICE_NAME")
    sentry_dsn: str = Field(default="", alias="SENTRY_DSN")
    sentry_traces_sample_rate: float = Field(default=0.0, ge=0, le=1, alias="SENTRY_TRACES_SAMPLE_RATE")
    release: str = Field(default="dev", alias="SAATHI_RELEASE")
    # Per-process request limits (config/rules/rate_limits.yaml). Behind several replicas, move them to Redis.
    rate_limits_enabled: bool = Field(default=True, alias="RATE_LIMITS_ENABLED")
    # Sign-in code limits and the wrong-code lockout. Unset: on in production (SMS cost and brute force), off
    # elsewhere so demos and local testing can sign in as often as they like.
    sign_in_limits: bool | None = Field(default=None, alias="SIGN_IN_LIMITS_ENABLED")
    # Voice in and read-aloud out (spec §6.9, M15). "mock": fixture transcript and silent audio (refused in
    # production). "sarvam": Sarvam AI, which needs SARVAM_API_KEY (startup fails without it). SARVAM_ENABLED is
    # v1's switch; the 2.0 API only looks at SPEECH_PROVIDER.
    speech_provider: Literal["mock", "sarvam"] = Field(default="mock", alias="SPEECH_PROVIDER")
    sarvam_api_key: SecretStr = Field(default=SecretStr(""), alias="SARVAM_API_KEY")
    sarvam_base_url: str = Field(default="https://api.sarvam.ai", alias="SARVAM_BASE_URL")
    sarvam_stt_model: str = Field(default="saaras:v4", alias="SARVAM_STT_MODEL")
    # Empty: Sarvam's default voice model and speaker. A speaker must belong to the chosen model.
    sarvam_tts_model: str = Field(default="", alias="SARVAM_TTS_MODEL")
    sarvam_tts_speaker: str = Field(default="", alias="SARVAM_TTS_SPEAKER")
    sarvam_tts_codec: Literal["wav", "mp3"] = Field(default="wav", alias="SARVAM_TTS_CODEC")
    sarvam_timeout_seconds: float = Field(default=20.0, gt=0, le=60, alias="SARVAM_TIMEOUT_SECONDS")
    sarvam_max_retries: int = Field(default=2, ge=0, le=5, alias="SARVAM_MAX_RETRIES")

    # Sign-in (spec §9 Auth). HS256 key for access tokens; production refuses to start sessions without one.
    jwt_secret: str = Field(default="", alias="SAATHI_JWT_SECRET")
    access_token_minutes: int = Field(default=15, gt=0, alias="ACCESS_TOKEN_MINUTES")
    refresh_token_days: int = Field(default=30, gt=0, alias="REFRESH_TOKEN_DAYS")
    # The website (apps/website) is served from the same origin as the API (a /api proxy), so it needs no CORS.
    # These origins are the only places an Account Aggregator may send the browser back to after consent.
    web_origins: str = Field(default="http://localhost:5180,http://127.0.0.1:5180", alias="SAATHI_WEB_ORIGINS")

    # Encrypted files (photos and documents attached to cases). Local directory until object storage exists.
    object_store_dir: Path = Field(default=REPO_ROOT / "data" / "objects", alias="SAATHI_OBJECT_STORE_DIR")
    # How often the case WebSocket checks for new timeline events.
    case_stream_poll_seconds: float = Field(default=1.0, gt=0, alias="CASE_STREAM_POLL_SECONDS")

    # The Human Saathi phone number the assistant gives when someone asks for a person (the apps read their own
    # SAATHI_HELPLINE / VITE_SAATHI_HELPLINE). Empty: the assistant says the helpline is not set up.
    helpline: str = Field(default="", alias="SAATHI_HELPLINE")

    # Signals job (spec §6.1-6.8): runs once per fixture-clock day, checked every tick, so time travel triggers it.
    signals_scheduler_enabled: bool = Field(default=True, alias="SIGNALS_SCHEDULER_ENABLED")
    signals_tick_seconds: float = Field(default=30.0, gt=0, alias="SIGNALS_TICK_SECONDS")

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @field_validator("sign_in_limits", mode="before")
    @classmethod
    def _blank_means_default(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("database_url")
    @classmethod
    def _blank_database_url_means_default(cls, value: str, info: ValidationInfo) -> str:
        fallback = clean_database_url(info.data.get("default_database_url", ""))
        return clean_database_url(value) or fallback or REPO_SQLITE_URL

    @property
    def sign_in_limits_enabled(self) -> bool:
        return self.is_production if self.sign_in_limits is None else self.sign_in_limits

    @property
    def web_origin_list(self) -> tuple[str, ...]:
        return tuple(origin.strip().rstrip("/") for origin in self.web_origins.split(",") if origin.strip())

    @property
    def sqlalchemy_url(self) -> str:
        return to_sqlalchemy_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
