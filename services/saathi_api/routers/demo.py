""" "Try the demo" (G7). `POST /demo/start` gives the visitor their own synthetic family and signs them in as Rahul,
answering exactly like `POST /auth/otp/verify` (the website gets the refresh cookie) plus `demo`. `POST /demo/switch`
signs in as another person of the same family. On only with DEMO_MODE=true; the logic is in saathi_api/demo.py."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.config import get_settings
from core.identity import tokens
from core.security.rate_limit import RateLimited, limiter, limits
from db.models import User
from saathi_api import demo
from saathi_api.auth import current_user
from saathi_api.deps import get_session
from saathi_api.routers.auth import _client, _issue
from saathi_api.routers.me import Language

router = APIRouter(prefix="/demo", tags=["demo"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


class StartIn(BaseModel):
    language: Language | None = None


class SwitchIn(BaseModel):
    person: str = Field(min_length=1, max_length=40)


def _failure(error: demo.DemoError) -> HTTPException:
    return HTTPException(status_code=error.status, detail={"code": error.code, "message": str(error)})


def _signed_in(request: Request, response: Response, session: Session, user: User, workspace: Any) -> dict[str, Any]:
    try:
        pair = tokens.start_session(session, user, device="demo")
    except tokens.TokenError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    return {**_issue(request, response, user, pair), "demo": demo.view(session, workspace, user)}


@router.get("/available")
def available() -> dict[str, bool]:
    return {"enabled": get_settings().demo_enabled}


@router.post("/start", status_code=201)
def start(body: StartIn, session: SessionDep, request: Request, response: Response) -> dict[str, Any]:
    if get_settings().rate_limits_enabled:
        try:
            limiter.hit(f"demo-ip:{_client(request)}", limits()["demo_start_per_ip"])
        except RateLimited as error:
            raise HTTPException(
                status_code=429,
                detail={"code": "rate_limited", "message": str(error)},
                headers={"Retry-After": str(error.retry_after)},
            ) from None
    try:
        workspace, rahul = demo.start(session, now=utcnow(), language=body.language)
    except demo.DemoError as error:
        raise _failure(error) from None
    return _signed_in(request, response, session, rahul, workspace)


@router.get("")
def current(session: SessionDep, user: UserDep) -> dict[str, Any]:
    workspace = demo.workspace_for(session, user, utcnow())
    if workspace is None:
        raise HTTPException(status_code=404, detail={"code": "not_demo", "message": "Not a demo family."})
    return demo.view(session, workspace, user)


@router.post("/switch")
def switch(body: SwitchIn, session: SessionDep, user: UserDep, request: Request, response: Response) -> dict[str, Any]:
    try:
        workspace, target = demo.switch(session, user, body.person, utcnow())
    except demo.DemoError as error:
        raise _failure(error) from None
    return _signed_in(request, response, session, target, workspace)
