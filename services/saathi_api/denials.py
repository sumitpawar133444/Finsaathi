"""How a router answers a tool call the gateway refused: the refusal is audited, then returned with its code."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from core.gateway.gateway import GatewayDenied, record_denial


def http_denied(session: Session, denied: GatewayDenied) -> HTTPException:
    record_denial(session, denied)
    return HTTPException(status_code=denied.status, detail={"code": denied.code, "message": str(denied)})
