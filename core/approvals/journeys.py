"""Which journey carries out a signed approval, by the request's `kind`."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from core.gateway.gateway import ToolGateway
from db.models import ApprovalRequest

Executor = Callable[[Session, ToolGateway, ApprovalRequest, dict[uuid.UUID, str]], dict[str, Any]]


class JourneyError(Exception):
    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


def execute(
    session: Session, gateway: ToolGateway, request: ApprovalRequest, tokens: dict[uuid.UUID, str]
) -> dict[str, Any]:
    from core.claims.nhcx import ClaimsError
    from core.orchestrator import money_sos, scam_sos
    from core.recover import appeals, money_owed

    executors: dict[str, Executor] = {
        money_sos.APPROVAL_KIND: money_sos.execute_approval,
        scam_sos.APPROVAL_KIND: scam_sos.execute_approval,
        money_owed.APPROVAL_KIND: money_owed.execute_approval,
        appeals.APPROVAL_KIND: appeals.execute_approval,
    }
    run = executors.get(request.kind)
    if run is None:
        raise JourneyError(f"No journey carries out {request.kind} approvals.", 500)
    try:
        return run(session, gateway, request, tokens)
    except (
        money_sos.SosError,
        scam_sos.ScamSosError,
        money_owed.OwedError,
        appeals.AppealError,
        ClaimsError,
    ) as error:
        raise JourneyError(str(error), getattr(error, "status", 400)) from None
