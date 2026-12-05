"""Claim appeals (spec §6.13, §9)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.gateway.gateway import GatewayDenied, ToolGateway, record_denial
from core.gateway.registry import default_gateway
from core.orchestrator.money_sos import can_view
from core.recover import appeals
from db.models import Appeal, ApprovalRequest, Case, User
from integrations.llm.provider import LLMProvider, get_llm_provider
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/appeals", tags=["appeals"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]
LLMDep = Annotated[LLMProvider, Depends(get_llm_provider)]


class AppealIn(BaseModel):
    letter_text: str = Field(
        min_length=50,
        max_length=20000,
        description="The settlement letter's text (OCR of photos arrives with the LLM provider)",
    )
    acting_for_user_id: uuid.UUID | None = None


class SendIn(BaseModel):
    # Ignored since G4: filing with the insurer needs the spoken confirmation and device signature.
    method: Literal["tap", "otp", "biometric"] | None = None


def _readable(session: Session, user: User, appeal_id: uuid.UUID) -> Appeal:
    appeal = session.get(Appeal, appeal_id)
    case = session.get(Case, appeal.case_id) if appeal else None
    if appeal is None or case is None or not can_view(session, user, case):
        raise HTTPException(status_code=404, detail="Appeal not found.")
    return appeal


@router.post("", status_code=201)
def open_appeal(body: AppealIn, session: SessionDep, user: UserDep, gateway: GatewayDep, llm: LLMDep) -> dict[str, Any]:
    try:
        appeal = appeals.open_appeal(
            session, gateway, llm, actor=user, letter_text=body.letter_text, acting_for_user_id=body.acting_for_user_id
        )
    except GatewayDenied as denied:
        record_denial(session, denied)
        raise HTTPException(status_code=denied.status, detail={"code": denied.code, "message": str(denied)}) from None
    except appeals.AppealError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return appeals.appeal_view(session, appeal)


@router.get("")
def list_appeals(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    rows = session.execute(select(Appeal).order_by(Appeal.created_at.desc())).scalars().all()
    visible = []
    for appeal in rows:
        case = session.get(Case, appeal.case_id)
        if case is not None and can_view(session, user, case):
            visible.append(appeals.appeal_view(session, appeal))
    return visible


@router.get("/{appeal_id}")
def get_appeal(appeal_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    return appeals.appeal_view(session, _readable(session, user, appeal_id))


@router.post("/{appeal_id}/approve-send")
def approve_send(
    appeal_id: uuid.UUID, body: SendIn, session: SessionDep, user: UserDep, gateway: GatewayDep
) -> dict[str, Any]:
    """The insurer stage returns the appeal plus `approval` (filing waits for it); later stages are sent at once."""
    try:
        outcome = appeals.approve_send(session, gateway, actor=user, appeal_id=appeal_id)
    except GatewayDenied as denied:
        record_denial(session, denied)
        raise HTTPException(status_code=denied.status, detail={"code": denied.code, "message": str(denied)}) from None
    except appeals.AppealError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    if isinstance(outcome, ApprovalRequest):
        appeal = session.get(Appeal, appeal_id)
        assert appeal is not None
        return {**appeals.appeal_view(session, appeal), "approval": approvals.view(session, outcome)}
    return {**appeals.appeal_view(session, outcome), "approval": None}
