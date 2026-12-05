"""Structured logs (spec §11 Logging): one JSON object per line with the request id and trace id, and no personal
data. Every message and extra field passes through core.security.pii.redact. The audit log is separate
(core/gateway/audit.py) and hash-chained.

Lines also carry Cloud Logging's own keys: `severity`, and with GOOGLE_CLOUD_PROJECT set,
`logging.googleapis.com/trace` and `logging.googleapis.com/spanId`, so Cloud Run groups a request's lines under its
trace. The trace id is OpenTelemetry's when it is exporting, otherwise the request's or voice session's trace context
(core/observability/trace_context.py)."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from opentelemetry import trace

from core.observability.trace_context import trace_var
from core.security.pii import redact

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
_project = ""

_STANDARD = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime"}


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return redact(str(value))


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "severity": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        if request_id := request_id_var.get():
            entry["request_id"] = request_id
        span = trace.get_current_span().get_span_context()
        context = trace_var.get()
        if span.is_valid:
            entry["trace_id"] = format(span.trace_id, "032x")
            entry["span_id"] = format(span.span_id, "016x")
        elif context is not None:
            entry["trace_id"], entry["span_id"] = context.trace_id, context.span_id
        if _project and "trace_id" in entry:
            entry["logging.googleapis.com/trace"] = f"projects/{_project}/traces/{entry['trace_id']}"
            entry["logging.googleapis.com/spanId"] = entry["span_id"]
        for key, value in record.__dict__.items():
            if key not in _STANDARD and not key.startswith("_"):
                entry[key] = _clean(value)
        if record.exc_info:
            entry["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: str = "INFO", fmt: str = "json", project: str = "") -> None:
    global _project
    _project = project
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RedactingFilter())
    handler.setFormatter(
        JsonFormatter() if fmt == "json" else logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Requests are logged once by the API's middleware (without query strings); uvicorn's own access log is off,
    # and outbound HTTP clients log only warnings (their request lines carry full URLs).
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("httpx").setLevel(logging.WARNING)
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
