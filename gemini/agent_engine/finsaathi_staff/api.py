"""saathi-api's /staff endpoints, called with the staff member's own Google access token.

Bounded: one timeout per call, and one retry only for a read that failed to connect or met a 502-504.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

_RETRYABLE = {502, 503, 504}


def _trace_headers() -> dict[str, str]:
    """The current OpenTelemetry trace (Agent Engine traces the agent), as `traceparent`, so saathi-api's log lines
    for this call share the agent's trace."""
    try:
        from opentelemetry import propagate
    except ImportError:
        return {}
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    return carrier


@dataclass(frozen=True)
class Reply:
    status: int
    body: Any


class StaffAPI:
    """The HTTP client is made on first use and left out of pickles: Agent Engine pickles the agent at deploy time."""

    def __init__(self, base_url: str, timeout_seconds: float, transport: httpx.BaseTransport | None = None) -> None:
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self._transport = transport
        self._http: httpx.Client | None = None

    def __getstate__(self) -> dict[str, Any]:
        return {"base_url": self.base_url, "timeout_seconds": self.timeout_seconds}

    def __setstate__(self, state: dict[str, Any]) -> None:
        self.__init__(state["base_url"], state["timeout_seconds"])  # type: ignore[misc]

    @property
    def _client(self) -> httpx.Client:
        if self._http is None:
            self._http = httpx.Client(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout_seconds),
                transport=self._transport,
                follow_redirects=False,
            )
        return self._http

    def case(self, token: str, reference: str) -> Reply:
        return self._call("GET", f"/staff/cases/{quote(reference, safe='')}", token, retry=True)

    def prepare_preauth_draft(self, token: str, reference: str, details: dict[str, Any]) -> Reply:
        return self._call("PUT", f"/staff/cases/{quote(reference, safe='')}/preauth-draft", token, json=details)

    def _call(
        self, method: str, path: str, token: str, *, json: dict[str, Any] | None = None, retry: bool = False
    ) -> Reply:
        headers = {"Authorization": f"Bearer {token}", **_trace_headers()}
        for attempt in range(2 if retry else 1):
            try:
                response = self._client.request(method, path, headers=headers, json=json)
            except httpx.TransportError:
                if attempt == 0 and retry:
                    continue
                return Reply(0, {"detail": "FinSaathi could not be reached."})
            if response.status_code in _RETRYABLE and attempt == 0 and retry:
                continue
            try:
                body = response.json()
            except ValueError:
                body = {"detail": response.text[:200]}
            return Reply(response.status_code, body)
        return Reply(0, {"detail": "FinSaathi could not be reached."})
