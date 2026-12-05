"""Who is calling, with the same access tokens as the 2.0 API (core/identity/tokens.py).

Clients send `Authorization: Bearer <access token>`. Browsers cannot set headers on a WebSocket, so they offer the
subprotocols `saathi.bearer, <access token>` instead (never a query string, which proxies log), as for
`WS /ws/cases/{id}`. Outside production, dev tools may name a user id in X-Saathi-User.
"""

from __future__ import annotations

import uuid

from fastapi import WebSocket

from core.identity.tokens import TokenError, read_access

BEARER_PROTOCOL = "saathi.bearer"
DEV_USER_HEADER = "X-Saathi-User"


def _bearer_subprotocol(websocket: WebSocket) -> str | None:
    offered = [p.strip() for p in websocket.headers.get("sec-websocket-protocol", "").split(",") if p.strip()]
    if len(offered) == 2 and offered[0] == BEARER_PROTOCOL:
        return offered[1]
    return None


def identify(websocket: WebSocket, *, production: bool) -> tuple[uuid.UUID | None, str | None]:
    """The signed-in user (None when not signed in) and the subprotocol to accept the connection with."""
    browser_token = _bearer_subprotocol(websocket)
    subprotocol = BEARER_PROTOCOL if browser_token else None
    authorization = websocket.headers.get("authorization")
    token: str | None = browser_token
    if authorization:
        scheme, _, value = authorization.partition(" ")
        token = value.strip() if scheme.lower() == "bearer" else ""
    if token is not None:
        try:
            return read_access(token), subprotocol
        except TokenError:
            return None, subprotocol
    dev_user = websocket.headers.get(DEV_USER_HEADER)
    if dev_user and not production:
        try:
            return uuid.UUID(dev_user), subprotocol
        except ValueError:
            return None, subprotocol
    return None, subprotocol
