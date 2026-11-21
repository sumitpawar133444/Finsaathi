"""OpenTelemetry tracing. Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set; then FastAPI requests, SQL statements
(text only: values are bound parameters, never recorded) and every gateway tool call become spans sent over
OTLP/HTTP. Span attributes carry tool names and decisions, never arguments."""

from __future__ import annotations

from typing import Any

from opentelemetry import trace

from core.config import Settings

tracer = trace.get_tracer("saathi")
_configured = False


def configure_tracing(settings: Settings, app: Any, engine: Any | None = None) -> bool:
    """Instrument the app (and engine) and export spans. Returns False when tracing is not configured."""
    global _configured
    if not settings.otel_endpoint:
        return False
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    if not _configured:
        provider = TracerProvider(
            resource=Resource.create(
                {
                    "service.name": settings.otel_service_name,
                    "service.version": settings.release,
                    "deployment.environment": settings.env,
                }
            )
        )
        endpoint = settings.otel_endpoint.rstrip("/") + "/v1/traces"
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        trace.set_tracer_provider(provider)
        if engine is not None:
            SQLAlchemyInstrumentor().instrument(engine=engine)
        _configured = True
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health")
    return True
