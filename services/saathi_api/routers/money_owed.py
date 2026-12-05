"""Money owed back to the user (spec §6.14, §9)."""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.clock import IST, utcnow
from core.gateway.gateway import GatewayDenied, ToolGateway, record_denial
from core.gateway.registry import default_gateway
from core.recover import money_owed
from db.models import MoneyOwed, User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/money-owed", tags=["money owed"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


class RaiseIn(BaseModel):
    # Ignored since G4: the dispute goes out after the spoken confirmation and device signature.
    method: Literal["tap", "otp", "biometric"] | None = None


@router.get("")
def list_owed(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    today = utcnow().astimezone(IST).date()
    rows = session.execute(
        select(MoneyOwed).where(MoneyOwed.user_id == user.id).order_by(MoneyOwed.txn_date.desc())
    ).scalars()
    return [money_owed.owed_view(row, today) for row in rows]


@router.post("/{owed_id}/raise")
def raise_dispute(
    owed_id: uuid.UUID, body: RaiseIn, session: SessionDep, user: UserDep, gateway: GatewayDep
) -> dict[str, Any]:
    """Prepare the dispute: the row plus `approval`; the dispute is raised once that approval is signed."""
    try:
        request = money_owed.raise_dispute(session, gateway, actor=user, owed_id=owed_id)
    except GatewayDenied as denied:
        record_denial(session, denied)
        raise HTTPException(status_code=denied.status, detail={"code": denied.code, "message": str(denied)}) from None
    except money_owed.OwedError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    row = session.get(MoneyOwed, owed_id)
    assert row is not None
    return {**money_owed.owed_view(row, utcnow().astimezone(IST).date()), "approval": approvals.view(session, request)}
