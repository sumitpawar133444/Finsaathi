"""Cases and Money SOS (spec §6.9, §9)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.family.service import membership
from core.gateway.gateway import GatewayDenied, ToolGateway
from core.gateway.registry import default_gateway
from core.orchestrator import case_documents, cashless, money_sos
from core.storage.objects import ObjectStore, get_object_store
from db.models import Case, User
from saathi_api.auth import current_user
from saathi_api.denials import http_denied
from saathi_api.deps import get_session

router = APIRouter(prefix="/cases", tags=["cases"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


class CaseIn(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    acting_for_user_id: uuid.UUID | None = Field(default=None, description="The Family Circle owner this is for")


class ApproveIn(BaseModel):
    option_id: uuid.UUID
    # Ignored: every approval is now a spoken confirmation plus a device signature (G4). Kept so old clients' bodies
    # still validate.
    method: Literal["tap", "otp", "biometric"] | None = None


@router.post("", status_code=201)
def open_case(body: CaseIn, session: SessionDep, user: UserDep, gateway: GatewayDep) -> dict[str, Any]:
    try:
        case = money_sos.open_sos(
            session, gateway, actor=user, text=body.text, acting_for_user_id=body.acting_for_user_id
        )
    except GatewayDenied as denied:
        raise http_denied(session, denied) from None
    except money_sos.SosError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return money_sos.case_view(session, case, user)


@router.get("")
def list_cases(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    return [money_sos.case_view(session, case, user) for case in money_sos.visible_cases(session, user)]


@router.get("/{case_id}")
def get_case(case_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    case = session.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    if not money_sos.can_view(session, user, case):
        owner_id = case.acting_for_user_id or case.user_id
        in_circle = membership(session, user.id, owner_id) is not None
        raise HTTPException(
            status_code=403 if in_circle else 404,
            detail="You need track_case permission to see this case." if in_circle else "Case not found.",
        )
    return money_sos.case_view(session, case, user)


@router.post("/{case_id}/documents", status_code=201)
def add_document(
    case_id: uuid.UUID,
    session: SessionDep,
    user: UserDep,
    store: Annotated[ObjectStore, Depends(get_object_store)],
    file: Annotated[UploadFile, File(description="JPEG, PNG or PDF up to 10 MB")],
    doc_type: Annotated[str, Form(description=", ".join(case_documents.CASE_DOC_TYPES))] = "other",
) -> dict[str, Any]:
    case = session.get(Case, case_id)
    if case is None or not money_sos.can_view(session, user, case):
        raise HTTPException(status_code=404, detail="Case not found.")
    data = file.file.read(case_documents.MAX_BYTES + 1)
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    try:
        document = case_documents.attach(
            session, store, actor=user, case=case, doc_type=doc_type, content_type=content_type, data=data
        )
    except case_documents.VaultError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return {
        "id": document.id,
        "case_id": case.id,
        "doc_type": document.doc_type,
        "title": case_documents.CASE_DOC_TYPES[document.doc_type],
        "content_type": content_type,
        "bytes": len(data),
    }


@router.get("/{case_id}/preauth")
def preauth(case_id: uuid.UUID, session: SessionDep, user: UserDep, gateway: GatewayDep) -> dict[str, Any]:
    """Where the case's cashless pre-authorisation stands (spec §6.10), from the hospital/TPA."""
    case = session.get(Case, case_id)
    if case is None or not money_sos.can_view(session, user, case):
        raise HTTPException(status_code=404, detail="Case not found.")
    try:
        return cashless.preauth_status(session, gateway, actor=user, case=case)
    except GatewayDenied as denied:
        raise http_denied(session, denied) from None
    except cashless.CashlessError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None


@router.post("/{case_id}/approve")
def approve(
    case_id: uuid.UUID, body: ApproveIn, session: SessionDep, user: UserDep, gateway: GatewayDep
) -> dict[str, Any]:
    """Start approving an option (plan §5): the case plus `approval`, to complete at /approvals/{id}. Nothing is
    carried out until the spoken confirmation and the device signature are in."""
    try:
        request = money_sos.request_approval(session, gateway, actor=user, case_id=case_id, option_id=body.option_id)
    except GatewayDenied as denied:
        raise http_denied(session, denied) from None
    except money_sos.SosError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    case = session.get(Case, case_id)
    assert case is not None
    return {**money_sos.case_view(session, case, user), "approval": approvals.view(session, request)}
