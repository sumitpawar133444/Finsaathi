"""HTTP face of the local claim exchange, on the NHCX sandbox's paths (base URLs page):

    POST /api/hiecm/gateway/v3/sessions             ABDM-style session token      (NHCX_GATEWAY_URL)
    POST /participanthcxservice/fetch/certs         participant certificates      (NHCX_PARTICIPANT_SERVICE_URL)
    POST /hcx/v1/coverageeligibility/check          eligibility, answers 202      (NHCX_EXCHANGE_URL = .../hcx)
    POST /hcx/v1/preauth/submit                     pre-authorisation, answers 202
    GET  /participanthcxservice/participants        who is registered (codes, roles; no keys)
    GET  /hcx/log                                   what passed through (identifiers and statuses only)

Run: uvicorn gemini.claims_exchange.main:app --port 8404 (make dev-claims-exchange), or the claims-exchange service
in infra/docker-compose.gemini.yml.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.config import REPO_ROOT
from gemini.claims_exchange.keys import ensure_keys
from gemini.claims_exchange.service import LABEL, ExchangeError, LocalExchange, Participant, http_post
from gemini.health import health_router
from integrations.nhcx.protocol import ELIGIBILITY_CHECK, PREAUTH_SUBMIT


class ExchangeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    keys_dir: Path = Field(default=REPO_ROOT / "data" / "nhcx-local", alias="NHCX_LOCAL_KEYS_DIR")
    provider_code: str = Field(default="saathi-hospital@hcx-local", alias="NHCX_LOCAL_PROVIDER_CODE")
    payer_code: str = Field(default="synthetic-payer@hcx-local", alias="NHCX_LOCAL_PAYER_CODE")
    provider_callback_url: str = Field(default="http://127.0.0.1:8200/nhcx", alias="NHCX_LOCAL_PROVIDER_CALLBACK_URL")
    # The provider's client credentials, the same ABDM_* values the 2.0 API sends.
    client_id: str = Field(default="saathi-local", alias="ABDM_CLIENT_ID")
    client_secret: str = Field(default="", alias="ABDM_CLIENT_SECRET")
    cm_id: str = Field(default="sbx", alias="NHCX_CM_ID")
    decision_delay_seconds: float = Field(default=1.0, ge=0, alias="NHCX_LOCAL_DECISION_DELAY_SECONDS")
    # Optional full FHIR validator (HAPI FHIR with ndhm.in loaded), e.g. http://fhir-validator:8080/fhir.
    fhir_validator_url: str = Field(default="", alias="FHIR_VALIDATOR_URL")


def build_exchange(settings: ExchangeSettings) -> LocalExchange:
    if not settings.client_secret:
        raise RuntimeError("Set ABDM_CLIENT_SECRET: the local exchange accepts the same credentials the API sends.")
    keys = ensure_keys(settings.keys_dir, settings.provider_code, settings.payer_code)
    return LocalExchange(
        participants={
            settings.provider_code: Participant(
                settings.provider_code, "provider", keys.provider_cert, settings.provider_callback_url
            ),
            settings.payer_code: Participant(settings.payer_code, "payer", keys.payer_cert),
        },
        credentials={settings.client_id: (settings.client_secret, settings.provider_code)},
        payer_code=settings.payer_code,
        payer_key_pem=keys.payer_key,
        signing_key_pem=keys.signing_key,
        cm_id=settings.cm_id,
        decision_delay_seconds=settings.decision_delay_seconds,
        fhir_validator_url=settings.fhir_validator_url,
        post=http_post,
    )


@lru_cache
def get_exchange() -> LocalExchange:
    return build_exchange(ExchangeSettings())


ExchangeDep = Annotated[LocalExchange, Depends(get_exchange)]
# NHCX's header really is "bearer_auth", with an underscore; FastAPI would otherwise look for "bearer-auth".
BearerAuth = Annotated[str | None, Header(convert_underscores=False)]


def _error(error: ExchangeError) -> JSONResponse:
    return JSONResponse(status_code=error.status, content={"error": {"code": error.code, "message": str(error)}})


def create_app() -> FastAPI:
    app = FastAPI(title=LABEL, docs_url=None, redoc_url=None)
    app.include_router(health_router("claims-exchange"))

    @app.post("/api/hiecm/gateway/v3/sessions")
    async def session(request: Request, exchange: ExchangeDep) -> Any:
        try:
            return exchange.session(dict(request.headers), await request.json())
        except ExchangeError as error:
            return _error(error)

    @app.post("/participanthcxservice/fetch/certs")
    async def fetch_certs(request: Request, exchange: ExchangeDep, bearer_auth: BearerAuth = None) -> Any:
        try:
            exchange.caller(bearer_auth)
            body = await request.json()
            return exchange.certificate(str(body.get("participantid", "")))
        except ExchangeError as error:
            return _error(error)

    @app.get("/participanthcxservice/participants")
    def participants(exchange: ExchangeDep) -> dict[str, Any]:
        return {
            "label": LABEL,
            "participants": [{"code": p.code, "role": p.role} for p in exchange.participants.values()],
        }

    async def _submit(path: str, request: Request, exchange: LocalExchange, bearer_auth: str | None) -> Any:
        try:
            caller = exchange.caller(bearer_auth)
            return JSONResponse(status_code=202, content=exchange.submit(path, caller, await request.json()))
        except ExchangeError as error:
            return _error(error)

    @app.post("/hcx/v1/coverageeligibility/check", status_code=202)
    async def check(request: Request, exchange: ExchangeDep, bearer_auth: BearerAuth = None) -> Any:
        return await _submit(ELIGIBILITY_CHECK, request, exchange, bearer_auth)

    @app.post("/hcx/v1/preauth/submit", status_code=202)
    async def submit(request: Request, exchange: ExchangeDep, bearer_auth: BearerAuth = None) -> Any:
        return await _submit(PREAUTH_SUBMIT, request, exchange, bearer_auth)

    @app.get("/hcx/log")
    def log(exchange: ExchangeDep) -> dict[str, Any]:
        return {"label": LABEL, "messages": exchange.log[-200:]}

    return app


app = create_app()
