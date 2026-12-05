"""Saathi 2.0 API (FastAPI). Run: python -m uvicorn saathi_api.main:app --app-dir services"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from core.assistant.guard import coach_disclosure, securities_policy
from core.assistant.intents import intent_rules
from core.assistant.replies import load_replies
from core.config import get_settings
from core.credit.service import consent_settings
from core.decision.afford import afford_rules
from core.decision.budget import budget_rules
from core.decision.credit import credit_rules
from core.decision.scenarios import plan_rules
from core.ingest.csv_parser import csv_rules
from core.ingest.pdf_parser import pdf_rules
from core.ingest.service import import_settings
from core.ingest.sms_parser import sms_rules
from core.loans.catalogue import load_catalogue
from core.observability.errors import configure_sentry
from core.observability.logging import configure_logging
from core.observability.tracing import configure_tracing
from core.review.monthly import review_text
from core.security.rate_limit import RateLimited
from core.signals.drift import drift_rules, nudge_text
from core.signals.health import health_rules
from core.signals.insights import insights_rules
from core.signals.profile import profile_rules
from core.signals.subscriptions import subscription_rules
from core.signals.what_if import forecast_rules
from db.schema_check import ensure_migrated
from db.session import get_engine, is_database_busy
from integrations.speech.factory import check_speech_settings
from saathi_api.middleware import RequestContextMiddleware
from saathi_api.routers import (
    aa,
    alerts,
    appeals,
    approvals,
    assistant,
    auth,
    case_stream,
    cases,
    cashflow,
    credit,
    demo,
    dev,
    family,
    fraud,
    goals,
    health,
    hospitals,
    imports,
    insights,
    loans,
    me,
    mock_aa,
    money_owed,
    nhcx,
    plan,
    profile,
    readiness,
    reviews,
    speech,
    staff,
    subscriptions,
    transactions,
    vault,
)
from saathi_api.scheduler import SignalsScheduler

DATABASE_BUSY_RETRY_AFTER = 5


def create_app() -> FastAPI:
    settings = get_settings()
    # Fail at startup, not mid-chat, if the assistant's intents or reply templates are broken.
    intent_rules()
    load_replies()
    # Likewise for the lender catalogue and the affordability rules (M11), and the M12 money-picture rules.
    load_catalogue()
    afford_rules()
    insights_rules()
    health_rules()
    forecast_rules()
    credit_rules()
    consent_settings()
    # And for the coach guardrails and statement uploads (C0, C1).
    securities_policy()
    csv_rules()
    import_settings()
    # And for PDF and SMS statements and the subscription register (C2, C3, C5).
    pdf_rules()
    sms_rules()
    subscription_rules()
    # And for the profile, budget plan and planner (C6, C7).
    profile_rules()
    budget_rules()
    plan_rules()
    # And for off-plan nudges, the monthly review and the coach disclosure (C8, C9, C10).
    drift_rules()
    nudge_text()
    review_text()
    coach_disclosure()
    # And for SPEECH_PROVIDER=sarvam without its key.
    check_speech_settings(settings)
    configure_logging(settings.log_level, settings.log_format, settings.gcp_project)
    configure_sentry(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # A stale database fails every new feature with a 500; refuse to start instead.
        ensure_migrated(get_engine())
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

    @app.exception_handler(OperationalError)
    async def database_busy(_: Request, error: OperationalError) -> JSONResponse:
        # Nothing was written (the transaction rolled back), so the client can safely try again.
        if not is_database_busy(error):
            raise error
        detail = {"code": "busy", "message": "Saathi is busy for a moment. Try again in a few seconds."}
        return JSONResponse(
            {"detail": detail}, status_code=503, headers={"Retry-After": str(DATABASE_BUSY_RETRY_AFTER)}
        )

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
    app.include_router(approvals.router)
    app.include_router(nhcx.router)
    app.include_router(nhcx.callbacks)
    app.include_router(case_stream.router)
    app.include_router(speech.router)
    app.include_router(appeals.router)
    app.include_router(money_owed.router)
    app.include_router(fraud.router)
    app.include_router(hospitals.router)
    app.include_router(vault.router)
    app.include_router(assistant.router)
    app.include_router(goals.router)
    app.include_router(loans.router)
    app.include_router(insights.router)
    app.include_router(credit.router)
    app.include_router(imports.router)
    app.include_router(transactions.router)
    app.include_router(subscriptions.router)
    app.include_router(profile.router)
    app.include_router(plan.router)
    app.include_router(reviews.router)
    app.include_router(staff.router)
    app.include_router(demo.router)
    if not settings.is_production:
        app.include_router(dev.router)
        if settings.aa_provider == "mock":
            app.include_router(mock_aa.router)
    return app


app = create_app()
