"""The signed-in user's profile (spec §9 Me)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.gateway.audit import append_audit
from core.identity import otp, privacy
from core.storage.objects import ObjectStore, get_object_store
from db.models import User
from integrations.aa.factory import get_aa_provider
from integrations.aa.provider import AAProvider
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/me", tags=["me"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]

Language = Literal["en", "hi", "mr", "hinglish"]


class MeOut(BaseModel):
    id: uuid.UUID
    name: str
    phone: str = Field(description="Masked")
    language: str
    city: str | None
    pay_now_cap: Decimal | None


class MePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    language: Language | None = None
    city: str | None = Field(default=None, min_length=2, max_length=80)
    pay_now_cap: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2, description="Most you want to pay at once in an SOS"
    )


def me_view(user: User) -> dict[str, Any]:
    return MeOut(
        id=user.id,
        name=user.name,
        phone=f"{user.phone[:3]} ••••• {user.phone[-4:]}",
        language=user.language,
        city=user.city,
        pay_now_cap=user.pay_now_cap,
    ).model_dump(mode="json")


@router.get("")
def get_me(user: UserDep) -> MeOut:
    return MeOut.model_validate(me_view(user))


@router.patch("")
def update_me(body: MePatch, user: UserDep, session: SessionDep) -> MeOut:
    changed = body.model_dump(exclude_unset=True)
    for field in ("name", "language", "city"):
        if changed.get(field) is not None:
            setattr(user, field, changed[field].strip() if isinstance(changed[field], str) else changed[field])
    if "pay_now_cap" in changed:
        user.pay_now_cap = changed["pay_now_cap"]
    append_audit(session, action="me.update", actor_user_id=user.id, payload={"fields": sorted(changed)})
    session.flush()
    return MeOut.model_validate(me_view(user))


# --- DPDP: export and erasure (spec §11) -----------------------------------------------------------------------

DELETE_ACCOUNT = "delete_account"


class DeleteIn(BaseModel):
    code: str = Field(min_length=4, max_length=10, description="The code sent by POST /me/delete/code")


@router.get("/export")
def export(user: UserDep, session: SessionDep) -> JSONResponse:
    """Everything Saathi holds about you, as JSON (documents are listed with their download links)."""
    return JSONResponse(
        jsonable_encoder(privacy.export_user_data(session, user)),
        headers={"Content-Disposition": 'attachment; filename="saathi-my-data.json"'},
    )


@router.post("/delete/code", status_code=202)
def request_delete_code(user: UserDep, session: SessionDep) -> dict[str, str]:
    """Deleting your account needs a fresh code sent to your phone."""
    try:
        otp.issue(session, user, purpose=DELETE_ACCOUNT, subject_id=user.id)
    except otp.OtpError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    return {"sent_to": f"{user.phone[:3]} ••••• {user.phone[-4:]}"}


@router.delete("")
def delete_me(
    body: DeleteIn,
    user: UserDep,
    session: SessionDep,
    provider: Annotated[AAProvider, Depends(get_aa_provider)],
    store: Annotated[ObjectStore, Depends(get_object_store)],
) -> dict[str, Any]:
    try:
        otp.verify(session, purpose=DELETE_ACCOUNT, subject_id=user.id, code=body.code)
    except otp.OtpError as error:
        session.commit()  # keep the failed attempt so the limit holds
        raise HTTPException(status_code=400, detail=str(error)) from None
    summary = privacy.delete_account(session, provider, store, user)
    return {"deleted": True, **summary}
