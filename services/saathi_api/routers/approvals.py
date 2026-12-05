"""Strict approvals (G4, plan §5): device keys, and completing an approval a journey prepared.

POST /cases/{id}/approve, /fraud/sos, /money-owed/{id}/raise, /appeals/{id}/approve-send
    -> 202 {"approval": ...}: the intents, the read-back and the amounts to say
POST /approvals/{id}/kfs            loans: the Key Fact Statement was read and accepted
POST /approvals/{id}/spoken         the spoken confirmation's transcript, checked by code
POST /approvals/{id}/challenge      a fresh challenge for one of your registered devices
POST /approvals/{id}/signature      the device's signature -> single-use tokens -> the actions run, once
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import devices, journeys
from core.approvals import service as approvals
from core.gateway.audit import append_audit
from core.gateway.gateway import GatewayDenied, ToolGateway, record_denial
from core.gateway.registry import default_gateway
from db.models import ApprovalDevice, ApprovalRequest, User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/approvals", tags=["approvals"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


class RegistrationChallengeIn(BaseModel):
    platform: Literal["android", "ios", "web"]


class DeviceIn(BaseModel):
    platform: Literal["android", "ios", "web"]
    challenge: str = Field(min_length=16, max_length=128)
    label: str = Field(default="", max_length=80)
    # Android/iOS: the EC P-256 public key (base64 SPKI DER, or the 65-byte X9.63 point), its signature over the
    # registration payload (base64 DER), and the key attestation chain if the platform gives one.
    public_key: str | None = Field(default=None, max_length=4096)
    proof: str | None = Field(default=None, max_length=1024)
    attestation: list[str] | None = Field(default=None, max_length=8)
    # Web: the PublicKeyCredential from navigator.credentials.create(), JSON-encoded as WebAuthn Level 3 describes.
    credential: dict[str, Any] | None = None


class SpokenIn(BaseModel):
    transcript: str = Field(min_length=1, max_length=2000)
    audio_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class ChallengeIn(BaseModel):
    device_id: uuid.UUID


class SignatureIn(BaseModel):
    device_id: uuid.UUID
    challenge: str = Field(min_length=16, max_length=128)
    signature: str | None = Field(default=None, max_length=1024)
    credential: dict[str, Any] | None = None


def _device_view(device: ApprovalDevice) -> dict[str, Any]:
    return {
        "id": device.id,
        "platform": device.platform,
        "label": device.label,
        "status": device.status,
        "created_at": device.created_at,
        "last_used_at": device.last_used_at,
        "attestation": device.attestation,
    }


def _error(error: approvals.ApprovalError | devices.DeviceError) -> HTTPException:
    code = getattr(error, "code", "device_error")
    return HTTPException(status_code=error.status, detail={"code": code, "message": str(error)})


def _audit_refusal(session: Session, user: User, approval_id: uuid.UUID, error: approvals.ApprovalError) -> None:
    """A refused signature is rolled back with the request, but the refusal itself is kept."""
    session.rollback()
    append_audit(
        session,
        action="approval.refused",
        actor_user_id=user.id,
        payload={"request": approval_id, "code": error.code, "reason": str(error)},
    )
    session.commit()


def _request(session: Session, user: User, approval_id: uuid.UUID) -> ApprovalRequest:
    request = session.get(ApprovalRequest, approval_id)
    if request is None or user.id not in (request.actor_user_id, request.required_approver_user_id):
        raise HTTPException(status_code=404, detail="Approval not found.")
    return request


# --- devices ----------------------------------------------------------------------------------------------------


@router.get("/devices")
def list_devices(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    rows = session.execute(
        select(ApprovalDevice).where(ApprovalDevice.user_id == user.id).order_by(ApprovalDevice.created_at)
    ).scalars()
    return [_device_view(d) for d in rows]


@router.post("/devices/challenge")
def registration_challenge(body: RegistrationChallengeIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        return devices.begin_registration(session, user, body.platform)
    except devices.DeviceError as error:
        raise _error(error) from None


@router.post("/devices", status_code=201)
def register_device(body: DeviceIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        if body.platform == "web":
            if body.credential is None:
                raise devices.DeviceError("A passkey registration needs the credential.")
            device = devices.register_web(
                session, user, challenge=body.challenge, credential=body.credential, label=body.label or "Passkey"
            )
        else:
            if not body.public_key or not body.proof:
                raise devices.DeviceError("A device key needs its public key and the signed challenge.")
            device = devices.register_mobile(
                session,
                user,
                platform=body.platform,
                challenge=body.challenge,
                public_key=body.public_key,
                proof=body.proof,
                label=body.label or body.platform.capitalize(),
                attestation=body.attestation,
            )
    except devices.DeviceError as error:
        raise _error(error) from None
    return _device_view(device)


@router.delete("/devices/{device_id}")
def revoke_device(device_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        return _device_view(devices.revoke(session, user, device_id))
    except devices.DeviceError as error:
        raise _error(error) from None


# --- the approval -----------------------------------------------------------------------------------------------


@router.get("/{approval_id}")
def get_approval(approval_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    return approvals.view(session, _request(session, user, approval_id))


@router.post("/{approval_id}/kfs")
def acknowledge_kfs(approval_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    request = _request(session, user, approval_id)
    try:
        approvals.acknowledge_kfs(session, request, user)
    except approvals.ApprovalError as error:
        raise _error(error) from None
    return approvals.view(session, request)


@router.post("/{approval_id}/spoken")
def spoken(approval_id: uuid.UUID, body: SpokenIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    """The user's spoken confirmation, as transcribed on their device. A mismatch is not an error: the agent repeats
    the read-back and asks again."""
    request = _request(session, user, approval_id)
    try:
        result = approvals.confirm_spoken(session, request, user, body.transcript, audio_sha256=body.audio_sha256)
    except approvals.ApprovalError as error:
        raise _error(error) from None
    return {
        "matched": result.ok,
        "reason": result.reason,
        "heard": [str(a) for a in result.heard],
        "missing": [str(a) for a in result.missing],
        "extra": [str(a) for a in result.extra],
        "approval": approvals.view(session, request),
    }


@router.post("/{approval_id}/challenge")
def challenge(approval_id: uuid.UUID, body: ChallengeIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    request = _request(session, user, approval_id)
    try:
        return approvals.begin_signature(session, request, user, body.device_id)
    except approvals.ApprovalError as error:
        raise _error(error) from None


@router.post("/{approval_id}/signature")
def signature(
    approval_id: uuid.UUID, body: SignatureIn, session: SessionDep, user: UserDep, gateway: GatewayDep
) -> dict[str, Any]:
    """Verify the device's signature, issue single-use tokens and carry the approved actions out, once."""
    request = _request(session, user, approval_id)
    try:
        tokens = approvals.complete_signature(
            session,
            request,
            user,
            challenge=body.challenge,
            device_id=body.device_id,
            signature=body.signature,
            credential=body.credential,
        )
        result = journeys.execute(session, gateway, request, tokens)
    except approvals.ApprovalError as error:
        _audit_refusal(session, user, approval_id, error)
        raise _error(error) from None
    except GatewayDenied as denied:
        record_denial(session, denied)
        raise HTTPException(status_code=denied.status, detail={"code": denied.code, "message": str(denied)}) from None
    except journeys.JourneyError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return {"status": "executed", "approval": approvals.view(session, request), "result": result}
