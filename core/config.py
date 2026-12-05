from __future__ import annotations

import contextlib
import re
from dataclasses import dataclass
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


def _pem(inline: str, path: str) -> str:
    """A PEM from an env value (one line with \\n escapes is fine) or, failing that, a file path."""
    if inline.strip():
        return inline.replace("\\n", "\n")
    if path:
        return Path(path).read_text(encoding="ascii")
    return ""


@dataclass(frozen=True)
class NHCXConnection:
    gateway_url: str
    exchange_url: str
    participant_service_url: str
    participant_code: str
    payer_code: str
    client_id: str
    private_key_file: str
    private_key_pem: str
    callback_key_file: str
    callback_key_pem: str

    def private_key(self) -> str:
        """Our participant's PEM private key (raises OSError if its file is missing)."""
        return _pem(self.private_key_pem, self.private_key_file)

    def callback_key(self) -> str:
        return _pem(self.callback_key_pem, self.callback_key_file)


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

    # Shared with gemini/: "sandbox" talks to real provider sandboxes; "offline" uses local mocks, as a fallback only.
    integrations_mode: Literal["sandbox", "offline"] = Field(default="sandbox", alias="INTEGRATIONS_MODE")
    # Account Aggregator (spec §5). "mock" serves the synthetic fixture; "setu" uses Setu's FIU APIs. Unset or empty:
    # setu in sandbox mode, mock in offline mode.
    aa_provider: Literal["mock", "setu"] = Field(default=None, alias="AA_PROVIDER", validate_default=True)
    # Where the AA sends the user after they approve or reject (the app's deep link).
    aa_redirect_url: str = Field(default="saathi://consents/return", alias="AA_REDIRECT_URL")
    mock_aa_webhook_secret: str = Field(default="", alias="MOCK_AA_WEBHOOK_SECRET")
    mock_aa_deliver_webhooks: bool = Field(default=True, alias="MOCK_AA_DELIVER_WEBHOOKS")
    mock_aa_webhook_delay_seconds: float = Field(default=1.0, alias="MOCK_AA_WEBHOOK_DELAY_SECONDS")
    mock_aa_auto_approve_seconds: float | None = Field(default=None, alias="MOCK_AA_AUTO_APPROVE_SECONDS")
    setu_base_url: str = Field(default="https://fiu-sandbox.setu.co", alias="SETU_BASE_URL")
    # Empty: <SETU_BASE_URL>/users/login.
    setu_token_url: str = Field(default="", alias="SETU_TOKEN_URL")
    setu_client_id: str = Field(default="", alias="SETU_CLIENT_ID")
    setu_client_secret: str = Field(default="", alias="SETU_CLIENT_SECRET")
    setu_product_instance_id: str = Field(default="", alias="SETU_PRODUCT_INSTANCE_ID")
    setu_webhook_token: str = Field(default="", alias="SETU_WEBHOOK_TOKEN")
    setu_jws_public_key_pem: str = Field(default="", alias="SETU_JWS_PUBLIC_KEY_PEM")

    # NHCX, provider side (docs.abdm.gov.in/docs/nhcx/v1). Sandbox bases from the Base URLs page.
    # sandbox: the NHCX sandbox. local: the standards-compliant claim exchange (gemini/claims_exchange) while sandbox
    # access is pending; same client code and wire protocol, labelled as such on every fact. Refused in production.
    nhcx_target: Literal["sandbox", "local"] = Field(default="sandbox", alias="NHCX_TARGET")
    nhcx_gateway_url: str = Field(default="https://dev.abdm.gov.in", alias="NHCX_GATEWAY_URL")
    nhcx_exchange_url: str = Field(default="https://apisbx.abdm.gov.in/hcx", alias="NHCX_EXCHANGE_URL")
    nhcx_participant_service_url: str = Field(
        default="https://apisbx.abdm.gov.in/pmjay/sbxhcx/participanthcxservice", alias="NHCX_PARTICIPANT_SERVICE_URL"
    )
    nhcx_cm_id: str = Field(default="sbx", alias="NHCX_CM_ID")
    abdm_client_id: str = Field(default="", alias="ABDM_CLIENT_ID")
    abdm_client_secret: SecretStr = Field(default=SecretStr(""), alias="ABDM_CLIENT_SECRET")
    # Our participant code (x-hcx-sender_code) and the private key behind the certificate on our participant record.
    nhcx_participant_code: str = Field(default="", alias="NHCX_PARTICIPANT_CODE")
    nhcx_private_key_pem: SecretStr = Field(default=SecretStr(""), alias="NHCX_PRIVATE_KEY_PEM")
    # Or a path to the key file (the local exchange writes one; deployed services mount Secret Manager files).
    nhcx_private_key_file: str = Field(default="", alias="NHCX_PRIVATE_KEY_FILE")
    # The payer's processing code to address. Default: the sandbox dummy payer. TODO(verify): the docs give it as both
    # 1000003538@hcx (sandbox credentials page) and 1518@hcx (certificate and use-case pages).
    nhcx_payer_code: str = Field(default="1000003538@hcx", alias="NHCX_PAYER_CODE")
    # The NHCX key that signs its calls to our callbacks (RS256 JWT). Unpublished: ask for it at onboarding. Until it
    # is set, callbacks are accepted unauthenticated and every one is logged and audited as such.
    nhcx_callback_public_key_pem: str = Field(default="", alias="NHCX_CALLBACK_PUBLIC_KEY_PEM")
    nhcx_callback_public_key_file: str = Field(default="", alias="NHCX_CALLBACK_PUBLIC_KEY_FILE")
    # NHCX_TARGET=local: where the local claim exchange runs and the settings it shares with this API (same names in
    # gemini/claims_exchange/main.py). The sandbox URLs, codes and keys above are not used then.
    nhcx_local_url: str = Field(default="http://127.0.0.1:8404", alias="NHCX_LOCAL_URL")
    nhcx_local_keys_dir: Path = Field(default=REPO_ROOT / "data" / "nhcx-local", alias="NHCX_LOCAL_KEYS_DIR")
    nhcx_local_provider_code: str = Field(default="saathi-hospital@hcx-local", alias="NHCX_LOCAL_PROVIDER_CODE")
    nhcx_local_payer_code: str = Field(default="synthetic-payer@hcx-local", alias="NHCX_LOCAL_PAYER_CODE")
    # TODO(verify): no source names the header the NHCX JWT arrives in.
    nhcx_callback_jwt_header: str = Field(default="Authorization", alias="NHCX_CALLBACK_JWT_HEADER")
    # Offline exchange (INTEGRATIONS_MODE=offline): the simulated payer posts its answers back to
    # SAATHI_API_PUBLIC_URL/nhcx after this delay; false leaves them in its outbox (tests deliver them).
    nhcx_offline_deliver: bool = Field(default=True, alias="NHCX_OFFLINE_DELIVER")
    nhcx_offline_delay_seconds: float = Field(default=1.0, ge=0, alias="NHCX_OFFLINE_DELAY_SECONDS")

    # LLM for reading letters and phrasing drafts (spec §12). Providers and per-task chains are in config/llm.yaml;
    # a provider whose key is unset is skipped, so with no keys every task uses the deterministic mock.
    # Separate from v1's OPENAI_API_KEY so a v1 key in .env never switches the 2.0 API to a hosted model.
    openai_api_key: str = Field(default="", alias="SAATHI_OPENAI_API_KEY")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="SAATHI_OPENAI_BASE_URL")

    # Observability (spec §14 M8). All off unless configured; none of them receive personal data.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO", alias="LOG_LEVEL")
    log_format: Literal["json", "text"] = Field(default="json", alias="LOG_FORMAT")
    # Names the trace in each JSON log line (logging.googleapis.com/trace) so Cloud Logging groups a request's lines.
    gcp_project: str = Field(default="", alias="GOOGLE_CLOUD_PROJECT")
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
    # Passkey approvals on the website (G4): the WebAuthn relying party is the website's registrable domain, and
    # assertions are accepted only from SAATHI_WEB_ORIGINS.
    webauthn_rp_id: str = Field(default="localhost", alias="WEBAUTHN_RP_ID")
    webauthn_rp_name: str = Field(default="FinSaathi", alias="WEBAUTHN_RP_NAME")

    # "Try the demo" (G7): POST /demo/start gives each visitor their own synthetic family, signed in. Off unless set;
    # the families are synthetic and isolated, so a public demo deployment may turn it on.
    demo_enabled: bool = Field(default=False, alias="DEMO_MODE")

    # Frontline staff in Gemini Enterprise (G6). The agent calls /staff with the Google access token Gemini Enterprise
    # obtained through our OAuth client: the token must be issued to this client and name someone in SAATHI_STAFF.
    staff_oauth_client_id: str = Field(default="", alias="STAFF_OAUTH_CLIENT_ID")
    # email=role pairs, comma-separated; roles are in config/rules/staff.yaml.
    staff_directory: str = Field(default="", alias="SAATHI_STAFF")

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

    @field_validator("aa_provider", mode="before")
    @classmethod
    def _aa_provider_from_mode(cls, value: object, info: ValidationInfo) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return "mock" if info.data.get("integrations_mode") == "offline" else "setu"
        return value

    @field_validator("database_url")
    @classmethod
    def _blank_database_url_means_default(cls, value: str, info: ValidationInfo) -> str:
        fallback = clean_database_url(info.data.get("default_database_url", ""))
        return clean_database_url(value) or fallback or REPO_SQLITE_URL

    @property
    def nhcx_missing(self) -> list[str]:
        """Settings NHCX still needs; empty when it can be used."""
        if self.nhcx_target == "local":
            return [] if self.abdm_client_secret.get_secret_value() else ["ABDM_CLIENT_SECRET"]
        return [
            name
            for name, value in (
                ("ABDM_CLIENT_ID", self.abdm_client_id),
                ("ABDM_CLIENT_SECRET", self.abdm_client_secret.get_secret_value()),
                ("NHCX_PARTICIPANT_CODE", self.nhcx_participant_code),
                (
                    "NHCX_PRIVATE_KEY_PEM",
                    self.nhcx_private_key_pem.get_secret_value() or self.nhcx_private_key_file,
                ),
            )
            if not value
        ]

    def nhcx_connection(self) -> NHCXConnection:
        """Where and as whom to talk NHCX: the sandbox settings, or the local exchange's (NHCX_TARGET=local)."""
        if self.nhcx_target == "local":
            base, keys = self.nhcx_local_url.rstrip("/"), self.nhcx_local_keys_dir
            return NHCXConnection(
                gateway_url=base,
                exchange_url=f"{base}/hcx",
                participant_service_url=f"{base}/participanthcxservice",
                participant_code=self.nhcx_local_provider_code,
                payer_code=self.nhcx_local_payer_code,
                client_id=self.abdm_client_id or "saathi-local",
                private_key_file=str(keys / "provider.key.pem"),
                private_key_pem="",
                callback_key_file=str(keys / "exchange-signing.pub.pem"),
                callback_key_pem="",
            )
        return NHCXConnection(
            gateway_url=self.nhcx_gateway_url,
            exchange_url=self.nhcx_exchange_url,
            participant_service_url=self.nhcx_participant_service_url,
            participant_code=self.nhcx_participant_code,
            payer_code=self.nhcx_payer_code,
            client_id=self.abdm_client_id,
            private_key_file=self.nhcx_private_key_file,
            private_key_pem=self.nhcx_private_key_pem.get_secret_value(),
            callback_key_file=self.nhcx_callback_public_key_file,
            callback_key_pem=self.nhcx_callback_public_key_pem,
        )

    @property
    def sign_in_limits_enabled(self) -> bool:
        return self.is_production if self.sign_in_limits is None else self.sign_in_limits

    @property
    def staff_members(self) -> dict[str, str]:
        """Staff email (lower-case) to role, from SAATHI_STAFF."""
        members = {}
        for pair in self.staff_directory.split(","):
            email, _, role = pair.strip().partition("=")
            if email.strip() and role.strip():
                members[email.strip().lower()] = role.strip()
        return members

    @property
    def web_origin_list(self) -> tuple[str, ...]:
        return tuple(origin.strip().rstrip("/") for origin in self.web_origins.split(",") if origin.strip())

    @property
    def sqlalchemy_url(self) -> str:
        return to_sqlalchemy_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
