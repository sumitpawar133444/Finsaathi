"""Family Circle API (spec §6.3)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.family import service
from core.identity.otp import OtpError
from db.models import FamilyCircle, FamilyMember, User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/family", tags=["family circle"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


class InviteIn(BaseModel):
    owner_phone: str = Field(description="The owner's mobile number in E.164 form, e.g. +91XXXXXXXXXX")
    relation: str = Field(min_length=2, max_length=40, description="Your relation to the owner, e.g. son")
    owner_alias: str | None = Field(default=None, max_length=40, description='What you call them, e.g. "Baba"')
    scopes: list[str] | None = Field(default=None, description="Defaults to view_policy, raise_claim, track_case")


class AcceptIn(BaseModel):
    otp: str = Field(min_length=4, max_length=10)
    scopes: list[str] | None = Field(default=None, description="The owner may grant fewer scopes than requested")


class ScopesIn(BaseModel):
    scopes: dict[str, bool]
    expires_at: datetime | None = None


def _fail(error: service.FamilyError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=str(error))


def _member_out(session: Session, row: FamilyMember) -> dict[str, Any]:
    return service.describe_member(session, row)


@router.post("/invites", status_code=201)
def invite(body: InviteIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        row, requested = service.request_to_join(
            session,
            user,
            owner_phone=body.owner_phone,
            relation=body.relation,
            owner_alias=body.owner_alias,
            scopes=body.scopes,
        )
    except service.FamilyError as error:
        raise _fail(error) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return {
        "invite_id": row.id,
        "status": row.status,
        "requested_scopes": requested,
        "otp_sent_to": "the owner's phone",
        "next": "Ask them to accept with the code, or read it to you on a call.",
    }


@router.post("/invites/{invite_id}/accept")
def accept(invite_id: uuid.UUID, body: AcceptIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        row = service.accept_invite(session, user, invite_id, body.otp, body.scopes)
    except OtpError as error:
        session.commit()  # keep the failed attempt so the limit holds
        raise HTTPException(status_code=400, detail=str(error)) from None
    except service.FamilyError as error:
        raise _fail(error) from None
    return _member_out(session, row)


@router.get("")
def my_family(session: SessionDep, user: UserDep) -> dict[str, Any]:
    circle = session.execute(select(FamilyCircle).where(FamilyCircle.owner_user_id == user.id)).scalar_one_or_none()
    members = (
        session.execute(select(FamilyMember).where(FamilyMember.circle_id == circle.id)).scalars().all()
        if circle
        else []
    )
    memberships = []
    for row in session.execute(select(FamilyMember).where(FamilyMember.member_user_id == user.id)).scalars():
        owner = service.owner_of(session, row)
        memberships.append({**_member_out(session, row), "owner": {"user_id": owner.id, "name": owner.name}})
    return {
        "my_circle": {"id": circle.id, "members": [_member_out(session, m) for m in members]} if circle else None,
        "member_of": memberships,
    }


@router.patch("/members/{member_id}/scopes")
def change_scopes(member_id: uuid.UUID, body: ScopesIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        row = service.set_scopes(session, user, member_id, body.scopes, body.expires_at)
    except service.FamilyError as error:
        raise _fail(error) from None
    return _member_out(session, row)


@router.delete("/members/{member_id}")
def remove(member_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        row = service.remove_member(session, user, member_id)
    except service.FamilyError as error:
        raise _fail(error) from None
    return _member_out(session, row)
