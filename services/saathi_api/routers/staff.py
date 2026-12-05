"""Frontline staff (G6): the endpoints the FinSaathi agent on Agent Engine calls for a hospital billing desk or an
insurer helpline signed in through Gemini Enterprise. Read and draft only: nothing here approves, files or pays."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.claims import nhcx
from core.gateway.gateway import ToolGateway
from core.gateway.registry import default_gateway
from core.staff import service
from saathi_api.deps import get_session
from saathi_api.staff_auth import StaffDep

router = APIRouter(prefix="/staff", tags=["staff"])

SessionDep = Annotated[Session, Depends(get_session)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


@router.get("/me")
def me(member: StaffDep) -> dict[str, str]:
    return member.ref()


@router.get("/cases/{reference}")
def view_case(reference: str, session: SessionDep, member: StaffDep) -> dict[str, Any]:
    """The case as this staff member's role may see it, every figure with its source."""
    try:
        return service.view_case(session, reference, member)
    except service.StaffError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None


@router.put("/cases/{reference}/preauth-draft")
def prepare_preauth_draft(
    reference: str, body: nhcx.ClaimDetails, session: SessionDep, member: StaffDep, gateway: GatewayDep
) -> dict[str, Any]:
    """The hospital desk's details, and the pre-authorisation built from them and the plan's estimate. Not sent: the
    family approves on their own device first."""
    try:
        return service.prepare_preauth_draft(session, gateway, reference, member, body)
    except service.StaffError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
