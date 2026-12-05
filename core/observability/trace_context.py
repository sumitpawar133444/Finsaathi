"""Trace ids for logs without an exporter: every request and voice session gets one, so its log lines can be found
together in Cloud Logging and followed from one service to the next.

The id comes from the caller's W3C `traceparent`, else Cloud Run's `X-Cloud-Trace-Context`, else a new random one.
When OpenTelemetry is exporting, its span ids win (core/observability/logging.py). Responses carry `traceparent`
so a client, the voice bench or the next service can quote the same trace.
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from contextvars import ContextVar
from dataclasses import dataclass

_TRACEPARENT = re.compile(r"00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})")
_CLOUD = re.compile(r"([0-9a-fA-F]{32})(?:/(\d{1,20}))?(?:;o=([01]))?")


@dataclass(frozen=True)
class TraceContext:
    trace_id: str
    span_id: str
    sampled: bool = False

    def traceparent(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-{'01' if self.sampled else '00'}"


trace_var: ContextVar[TraceContext | None] = ContextVar("trace_context", default=None)


def new_trace() -> TraceContext:
    return TraceContext(secrets.token_hex(16), secrets.token_hex(8))


def from_headers(headers: Mapping[str, str]) -> TraceContext:
    """The caller's trace, with a new span for this hop; a new trace when the caller sent none (or a malformed or
    all-zero one, which W3C says to ignore)."""
    lowered = {key.lower(): value for key, value in headers.items()}
    if match := _TRACEPARENT.fullmatch(lowered.get("traceparent", "").strip()):
        trace_id, _, flags = match.groups()
        if trace_id != "0" * 32:
            return TraceContext(trace_id, secrets.token_hex(8), bool(int(flags, 16) & 1))
    if match := _CLOUD.fullmatch(lowered.get("x-cloud-trace-context", "").strip()):
        trace_id, _, sampled = match.groups()
        if trace_id.strip("0"):
            return TraceContext(trace_id.lower(), secrets.token_hex(8), sampled == "1")
    return new_trace()
