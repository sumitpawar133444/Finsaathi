"""Saathi 2.0 API (FastAPI). Run: python -m uvicorn saathi_api.main:app --app-dir services"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.config import get_settings
from core.observability.errors import configure_sentry
from core.observability.logging import configure_logging
from core.observability.tracing import configure_tracing
from core.security.rate_limit import RateLimited
from db.session import get_engine
from saathi_api.middleware import RequestContextMiddleware
from saathi_api.routers import (
    aa,
    alerts,
    appeals,
    auth,
    case_stream,
    cases,
    cashflow,
    dev,
    family,
    fraud,
    health,
    hospitals,
    me,
    mock_aa,
    money_owed,
    readiness,
    speech,
    vault,
)
from saathi_api.scheduler import SignalsScheduler


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    configure_sentry(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        scheduler = SignalsScheduler(settings.signals_tick_seconds) if settings.signals_scheduler_enabled else None
        app.state.signals_scheduler = scheduler
        if scheduler:
            scheduler.start()
        yield
        if scheduler:
            scheduler.stop()

    app = FastAPI(
        title="Paytm Saathi 2.0 API",
        version="2.0.0a1",
        lifespan=lifespan,
        # No interactive docs on a production deployment.
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.add_middleware(RequestContextMiddleware, production=settings.is_production)

    @app.exception_handler(RateLimited)
    async def rate_limited(_: Request, error: RateLimited) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=429, headers={"Retry-After": str(error.retry_after)})

    configure_tracing(settings, app, get_engine() if settings.otel_endpoint else None)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(aa.router)
    app.include_router(alerts.router)
    app.include_router(readiness.router)
    app.include_router(cashflow.router)
    app.include_router(family.router)
    app.include_router(cases.router)
    app.include_router(case_stream.router)
    app.include_router(speech.router)
    app.include_router(appeals.router)
    app.include_router(money_owed.router)
    app.include_router(fraud.router)
    app.include_router(hospitals.router)
    app.include_router(vault.router)
    if not settings.is_production:
        app.include_router(dev.router)
        if settings.aa_provider == "mock":
            app.include_router(mock_aa.router)
    return app


app = create_app()
