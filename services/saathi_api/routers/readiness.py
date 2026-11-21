"""Crisis readiness score (spec §6.1, §9)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.signals.jobs import latest_readiness, store_readiness
from db.models import ReadinessScore, User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/readiness", tags=["readiness"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


class ReadinessOut(BaseModel):
    score: int
    components: dict[str, Any]
    fixes: list[dict[str, Any]]
    computed_at: datetime


def readiness_out(row: ReadinessScore) -> ReadinessOut:
    return ReadinessOut(score=row.score, components=row.components, fixes=row.fixes, computed_at=row.computed_at)


@router.get("")
def get_readiness(session: SessionDep, user: UserDep) -> ReadinessOut:
    row = latest_readiness(session, user.id) or store_readiness(session, user, utcnow())
    return readiness_out(row)


@router.post("/recompute")
def recompute(session: SessionDep, user: UserDep) -> ReadinessOut:
    return readiness_out(store_readiness(session, user, utcnow()))
