from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.config import get_settings
from saathi_api.deps import get_session

router = APIRouter(tags=["system"])


class Health(BaseModel):
    status: str
    env: str
    database: str


@router.get("/health")
def health(session: Annotated[Session, Depends(get_session)]) -> Health:
    session.execute(text("SELECT 1"))
    return Health(status="ok", env=get_settings().env, database=session.get_bind().dialect.name)
