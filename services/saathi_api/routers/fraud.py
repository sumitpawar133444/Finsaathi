"""Fraud shield and Scam SOS (spec §6.6, §9 `POST /fraud/sos`)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.gateway.gateway import GatewayDenied, ToolGateway
from core.gateway.registry import default_gateway
from core.orchestrator import scam_sos
from core.orchestrator.money_sos import can_view
from db.models import Case, User
from saathi_api.auth import current_user
from saathi_api.denials import http_denied
from saathi_api.deps import get_session

router = APIRouter(prefix="/fraud", tags=["fraud"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


class SosIn(BaseModel):
    # Ignored since G4: blocking needs the spoken confirmation and device signature (see `approval` in the answer).
    method: Literal["tap", "otp", "biometric"] | None = None
    txn_refs: list[str] | None = Field(
        default=None, max_length=50, description="The suspicious payments to report; all of them when omitted"
    )


@router.get("/suspicious")
def suspicious(session: SessionDep, user: UserDep, gateway: GatewayDep) -> dict[str, Any]:
    """Recent payments and collect requests that look like fraud, with the reasons."""
    try:
        return scam_sos.scan_view(scam_sos.scan_user(session, gateway, user))
    except GatewayDenied as denied:
        raise http_denied(session, denied) from None


@router.post("/sos", status_code=201)
def sos(body: SosIn, session: SessionDep, user: UserDep, gateway: GatewayDep) -> dict[str, Any]:
    """Open the Scam SOS. The bank blocks wait for the approval in `approval` (none when there is nothing to block)."""
    try:
        case, request = scam_sos.raise_scam_sos(session, gateway, actor=user, txn_refs=body.txn_refs)
    except GatewayDenied as denied:
        raise http_denied(session, denied) from None
    except scam_sos.ScamSosError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    view = scam_sos.fraud_view(session, case, user)
    return {**view, "approval": approvals.view(session, request) if request else None}


@router.get("/sos/{case_id}")
def get_sos(case_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    case = session.get(Case, case_id)
    if case is None or case.playbook != scam_sos.FRAUD_PLAYBOOK or not can_view(session, user, case):
        raise HTTPException(status_code=404, detail="Scam SOS not found.")
    return scam_sos.fraud_view(session, case, user)
