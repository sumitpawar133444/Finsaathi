"""Every request: a request id (X-Request-ID, kept from the client if well formed), a trace context (from the
caller's `traceparent` or Cloud Run's `X-Cloud-Trace-Context`, returned as `traceparent`), security headers, and one
structured access-log line without query strings (they can carry personal data)."""

from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Any

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from core.observability.logging import request_id_var
from core.observability.trace_context import from_headers, trace_var

logger = logging.getLogger("saathi.access")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, *, production: bool) -> None:
        self.app = app
        self.production = production

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        raw = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope.get("headers") or []}
        incoming = raw.get("x-request-id", "")
        request_id = incoming if _REQUEST_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        trace = from_headers(raw)
        trace_token = trace_var.set(trace)
        started = time.perf_counter()
        status: dict[str, Any] = {}

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers.setdefault("traceparent", trace.traceparent())
                for name, value in SECURITY_HEADERS.items():
                    headers.setdefault(name, value)
                # Responses carry personal data; nothing in between should store them.
                headers.setdefault("Cache-Control", "no-store")
                if self.production:
                    headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        finally:
            if scope["type"] == "http" and scope.get("path") != "/health":
                logger.info(
                    "request",
                    extra={
                        "method": scope.get("method"),
                        "path": scope.get("path"),
                        "status": status.get("code", 500),
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    },
                )
            trace_var.reset(trace_token)
            request_id_var.reset(token)
