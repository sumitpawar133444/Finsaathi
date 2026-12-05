"""Structured logs, Sentry scrubbing and gateway spans carry no personal data."""

from __future__ import annotations

import json
import logging

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy.orm import Session

import core.gateway.gateway as gateway_module
from core.config import Settings
from core.gateway.gateway import CallContext, GatewayDenied
from core.gateway.registry import default_gateway
from core.observability.errors import configure_sentry, scrub_event
from core.observability.logging import JsonFormatter, RedactingFilter, configure_logging, request_id_var
from core.observability.trace_context import from_headers, trace_var
from core.observability.tracing import configure_tracing
from core.security.lookups import phone_lookup
from db.models import User


def test_json_logs_carry_the_request_id_and_no_personal_data() -> None:
    record = logging.LogRecord("saathi", logging.INFO, __file__, 1, "OTP sent to %s", ("+910000000101",), None)
    record.phone = "+910000000102"
    record.path = "/cases/123"
    token = request_id_var.set("req-12345678")
    try:
        RedactingFilter().filter(record)
        line = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert line["request_id"] == "req-12345678"
    assert line["message"] == "OTP sent to [PHONE]"
    assert line["phone"] == "[PHONE]" and line["path"] == "/cases/123"


TRACE = "4bf92f3577b34da6a3ce929d0e0e4736"


@pytest.mark.parametrize(
    ("headers", "trace_id", "sampled"),
    [
        ({"traceparent": f"00-{TRACE}-00f067aa0ba902b7-01"}, TRACE, True),
        ({"Traceparent": f"00-{TRACE}-00f067aa0ba902b7-00"}, TRACE, False),
        ({"X-Cloud-Trace-Context": f"{TRACE.upper()}/123456;o=1"}, TRACE, True),
        ({"x-cloud-trace-context": TRACE}, TRACE, False),
    ],
)
def test_trace_context_comes_from_the_caller(headers: dict[str, str], trace_id: str, sampled: bool) -> None:
    context = from_headers(headers)
    assert (context.trace_id, context.sampled) == (trace_id, sampled)
    assert context.span_id != "00f067aa0ba902b7" and len(context.span_id) == 16
    assert context.traceparent() == f"00-{trace_id}-{context.span_id}-{'01' if sampled else '00'}"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"traceparent": "00-" + "0" * 32 + "-00f067aa0ba902b7-01"},
        {"traceparent": "garbage"},
        {"X-Cloud-Trace-Context": "0" * 32 + "/1"},
    ],
)
def test_a_missing_or_invalid_trace_starts_a_new_one(headers: dict[str, str]) -> None:
    context = from_headers(headers)
    assert len(context.trace_id) == 32 and context.trace_id.strip("0") and context.trace_id != TRACE


def test_json_logs_name_the_trace_for_cloud_logging() -> None:
    record = logging.LogRecord("saathi", logging.WARNING, __file__, 1, "slow", (), None)
    token = trace_var.set(from_headers({"traceparent": f"00-{TRACE}-00f067aa0ba902b7-01"}))
    configure_logging("INFO", "json", "finsaathi-test")
    try:
        line = json.loads(JsonFormatter().format(record))
    finally:
        trace_var.reset(token)
        configure_logging("INFO", "json")
    assert line["severity"] == "WARNING" and line["trace_id"] == TRACE
    assert line["logging.googleapis.com/trace"] == f"projects/finsaathi-test/traces/{TRACE}"
    assert line["logging.googleapis.com/spanId"] == line["span_id"]
    assert "logging.googleapis.com/trace" not in json.loads(JsonFormatter().format(record))


def test_api_responses_continue_the_callers_trace(client: TestClient) -> None:
    response = client.get("/health", headers={"traceparent": f"00-{TRACE}-00f067aa0ba902b7-01"})
    version, trace_id, span_id, flags = response.headers["traceparent"].split("-")
    assert (version, trace_id, flags) == ("00", TRACE, "01") and span_id != "00f067aa0ba902b7"
    fresh = client.get("/health").headers["traceparent"]
    assert fresh.split("-")[1] != TRACE


def test_sentry_events_lose_bodies_headers_and_personal_data() -> None:
    event = {
        "request": {
            "url": "https://api.saathi/me",
            "data": {"phone": "+910000000101"},
            "cookies": {"s": "1"},
            "query_string": "phone=+910000000101",
            "headers": {"Authorization": "Bearer abc", "X-Saathi-User": "u", "User-Agent": "okhttp"},
        },
        "user": {"id": "u1", "ip_address": "10.0.0.1"},
        "message": "failed for +910000000101",
        "exception": {"values": [{"value": "card XXXXXXXX4521 declined for vasant@example.com"}]},
    }
    scrubbed = scrub_event(event)
    assert "data" not in scrubbed["request"] and "query_string" not in scrubbed["request"]
    assert scrubbed["request"]["headers"] == {"User-Agent": "okhttp"}
    assert "user" not in scrubbed
    assert scrubbed["message"] == "failed for [PHONE]"
    assert scrubbed["exception"]["values"][0]["value"] == "card [MASKED] declined for [EMAIL]"


def test_tracing_and_sentry_are_off_unless_configured() -> None:
    settings = Settings.model_validate({})
    assert configure_tracing(settings, app=None) is False
    assert configure_sentry(settings) is False


def test_gateway_spans_name_the_tool_and_decision_but_not_the_arguments(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(gateway_module, "tracer", provider.get_tracer("test"))
    user = User(phone="+910000000777", phone_lookup=phone_lookup("+910000000777"), name="Test Person")
    session.add(user)
    session.flush()

    with pytest.raises(GatewayDenied):
        default_gateway().invoke(
            "paytm.create_link",
            {"amount": "100", "payee": "hospital", "purpose": "deposit"},
            CallContext(session, user, None, frozenset()),
        )
    [span] = exporter.get_finished_spans()
    assert span.name == "gateway.invoke"
    assert span.attributes is not None
    assert span.attributes["saathi.tool"] == "paytm.create_link"
    assert span.attributes["saathi.tool_kind"] == "write"
    assert span.attributes["saathi.decision"] == "deny:playbook_scope"
    assert all("100" not in str(value) and "hospital" not in str(value) for value in span.attributes.values())
