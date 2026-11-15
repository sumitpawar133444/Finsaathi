"""Live case timeline (spec §6.16, §9 `WS /ws/cases/{id}`).

The client connects with `Authorization: Bearer <access token>` (or X-Saathi-User outside production). Browsers
cannot set headers on a WebSocket, so the website offers the subprotocols `saathi.bearer, <access token>`
instead (never a query string, which proxies log); the server answers with `saathi.bearer`. The server
sends `{"type": "case", "case": <same body as GET /cases/{id}>}` at once and again whenever the case changes, and
re-checks permission on every poll, so revoking `track_case` cuts a family member off immediately.
Close codes: 4401 not signed in, 4404 case not found or not visible.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from starlette.concurrency import run_in_threadpool

from core.config import get_settings
from core.orchestrator import money_sos
from db.models import Case
from db.session import get_session_factory
from saathi_api.auth import DEV_USER_HEADER, resolve_user

router = APIRouter(tags=["cases"])

NOT_SIGNED_IN = 4401
NOT_FOUND = 4404
BEARER_PROTOCOL = "saathi.bearer"


def _bearer_subprotocol(websocket: WebSocket) -> str | None:
    offered = [p.strip() for p in websocket.headers.get("sec-websocket-protocol", "").split(",") if p.strip()]
    if len(offered) == 2 and offered[0] == BEARER_PROTOCOL:
        return offered[1]
    return None


class _Closed(Exception):
    def __init__(self, code: int) -> None:
        self.code = code


def _snapshot(case_id: uuid.UUID, authorization: str | None, dev_user: str | None) -> dict[str, Any]:
    with get_session_factory()() as session:
        try:
            user = resolve_user(session, authorization, dev_user)
        except HTTPException:
            raise _Closed(NOT_SIGNED_IN) from None
        case = session.get(Case, case_id)
        if case is None or not money_sos.can_view(session, user, case):
            raise _Closed(NOT_FOUND)
        view: dict[str, Any] = jsonable_encoder(money_sos.case_view(session, case, user))
        return view


def _fingerprint(view: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(view, sort_keys=True).encode()).hexdigest()


@router.websocket("/ws/cases/{case_id}")
async def case_stream(websocket: WebSocket, case_id: uuid.UUID) -> None:
    authorization = websocket.headers.get("authorization")
    browser_token = _bearer_subprotocol(websocket)
    if browser_token and not authorization:
        authorization = f"Bearer {browser_token}"
    dev_user = websocket.headers.get(DEV_USER_HEADER)
    poll = get_settings().case_stream_poll_seconds
    # Accept before any close, so clients see the close code rather than a bare 403.
    await websocket.accept(subprotocol=BEARER_PROTOCOL if browser_token else None)
    try:
        view = await run_in_threadpool(_snapshot, case_id, authorization, dev_user)
    except _Closed as closed:
        await websocket.close(code=closed.code)
        return
    last = _fingerprint(view)
    await websocket.send_json({"type": "case", "case": view})
    try:
        while True:
            # Client messages (pings) are ignored; waiting on them is how a disconnect is noticed.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(websocket.receive_text(), timeout=poll)
            view = await run_in_threadpool(_snapshot, case_id, authorization, dev_user)
            current = _fingerprint(view)
            if current != last:
                last = current
                await websocket.send_json({"type": "case", "case": view})
    except _Closed as closed:
        await websocket.close(code=closed.code)
    except WebSocketDisconnect:
        return
