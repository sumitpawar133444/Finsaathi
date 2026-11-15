"""Cashless navigator (spec §6.10, §9 `GET /hospitals/network`) and the policies a user may search with."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from core.gateway.gateway import GatewayDenied, ToolGateway, record_denial
from core.gateway.registry import default_gateway
from core.orchestrator import cashless
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(tags=["cashless navigator"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


@router.get("/policies")
def policies(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    """Your policies, and Family Circle owners' policies you hold view_policy for."""
    return cashless.policies_view(session, user)


@router.get("/hospitals/network")
def network_hospitals(
    session: SessionDep,
    user: UserDep,
    gateway: GatewayDep,
    policy_id: uuid.UUID,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
    radius_km: Annotated[float, Query(gt=0, le=100)] = 15,
) -> dict[str, Any]:
    """Network hospitals near (lat, lng), or near your city centre when the phone shares no location."""
    try:
        return cashless.search_hospitals(
            session, gateway, actor=user, policy_id=policy_id, lat=lat, lng=lng, radius_km=radius_km
        )
    except GatewayDenied as denied:
        record_denial(session, denied)
        raise HTTPException(status_code=denied.status, detail={"code": denied.code, "message": str(denied)}) from None
    except cashless.CashlessError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
