"""Alerts (spec §9): what the signals job found for the signed-in user, with evidence for every figure."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from core.gateway.audit import append_audit
from db.models import Alert, User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/alerts", tags=["alerts"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
AlertStatus = Literal["new", "seen", "acted", "dismissed"]


class AlertOut(BaseModel):
    id: uuid.UUID
    type: str
    severity: str
    title: str
    body: str
    status: str
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime
    data: dict[str, Any]


def alert_out(alert: Alert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        type=alert.type,
        severity=alert.severity,
        title=alert.title,
        body=alert.body,
        status=alert.status,
        due_at=alert.due_at,
        created_at=alert.created_at,
        updated_at=alert.updated_at,
        data=alert.data,
    )


_SEVERITY_ORDER = case({"high": 0, "medium": 1}, value=Alert.severity, else_=2)


@router.get("")
def list_alerts(
    session: SessionDep,
    user: UserDep,
    status: Annotated[list[AlertStatus] | None, Query(description="Defaults to new and seen.")] = None,
) -> list[AlertOut]:
    wanted = status or ["new", "seen"]
    alerts = session.execute(
        select(Alert)
        .where(Alert.user_id == user.id, Alert.status.in_(wanted))
        .order_by(_SEVERITY_ORDER, Alert.due_at.is_(None), Alert.due_at, Alert.created_at.desc())
    ).scalars()
    return [alert_out(alert) for alert in alerts]


def _set_status(session: Session, user: User, alert_id: uuid.UUID, status: AlertStatus) -> AlertOut:
    alert = session.get(Alert, alert_id)
    if alert is None or alert.user_id != user.id:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = status
    append_audit(session, action=f"alert.{status}", actor_user_id=user.id, payload={"alert": alert.id})
    session.flush()
    return alert_out(alert)


@router.post("/{alert_id}/act")
def act(alert_id: uuid.UUID, session: SessionDep, user: UserDep) -> AlertOut:
    return _set_status(session, user, alert_id, "acted")


@router.post("/{alert_id}/dismiss")
def dismiss(alert_id: uuid.UUID, session: SessionDep, user: UserDep) -> AlertOut:
    return _set_status(session, user, alert_id, "dismissed")
