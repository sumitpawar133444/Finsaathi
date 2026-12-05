"""NHCX (G3): the provider callbacks NHCX delivers payer answers to, and the case endpoints that feed and show them.

Callbacks follow "Receiving a callback": always 202 with a receipt within 30 seconds, idempotent on
x-hcx-api_call_id, matched to our request by x-hcx-correlation_id, stored whole. NHCX posts them to the callback URL
on our participant record, which is SAATHI_API_PUBLIC_URL/nhcx.
"""

from __future__ import annotations

import json
import logging
import uuid
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.claims import nhcx
from core.clock import utcnow
from core.gateway.gateway import CallContext, GatewayDenied, ToolGateway
from core.gateway.registry import default_gateway
from core.orchestrator import money_sos
from core.orchestrator.playbooks import load_playbooks
from db.models import Case, User
from integrations.nhcx import fhir
from integrations.nhcx.exchange import ClaimsExchange, get_exchange
from integrations.nhcx.jwe import JWEError, read_header
from integrations.nhcx.protocol import Callback, parse_callback, receipt
from saathi_api.auth import current_user
from saathi_api.denials import http_denied
from saathi_api.deps import get_session

logger = logging.getLogger(__name__)

callbacks = APIRouter(prefix="/nhcx", tags=["nhcx"])
router = APIRouter(prefix="/cases", tags=["nhcx"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
GatewayDep = Annotated[ToolGateway, Depends(default_gateway)]


# --- callbacks --------------------------------------------------------------------------------------------------


@callbacks.post("/v1/coverageeligibility/on_check", status_code=202)
async def on_check(request: Request, session: SessionDep, gateway: GatewayDep) -> JSONResponse:
    return await _callback(request, session, gateway, "/v1/coverageeligibility/on_check")


@callbacks.post("/v1/preauth/on_submit", status_code=202)
async def on_submit(request: Request, session: SessionDep, gateway: GatewayDep) -> JSONResponse:
    return await _callback(request, session, gateway, "/v1/preauth/on_submit")


@callbacks.post("/v1/error", status_code=202)
async def on_error(request: Request, session: SessionDep, gateway: GatewayDep) -> JSONResponse:
    return await _callback(request, session, gateway, "/v1/error")


async def _callback(request: Request, session: Session, gateway: ToolGateway, path: str) -> JSONResponse:
    exchange = get_exchange()
    if exchange is None:
        raise HTTPException(status_code=503, detail="NHCX is not configured on this server.")
    headers = dict(request.headers)
    if not exchange.verify_callback(headers):
        raise HTTPException(status_code=401, detail="The NHCX caller token is missing or invalid.")
    try:
        body = json.loads(await request.body(), parse_float=Decimal)
        if not isinstance(body, dict):
            raise ValueError("not an object")
        callback = parse_callback(body, path, read_header)
    except (ValueError, JWEError) as error:
        raise HTTPException(status_code=400, detail=f"Not an NHCX callback: {error}") from None
    await run_in_threadpool(_process, session, gateway, exchange, callback)
    return JSONResponse(status_code=202, content=receipt(callback, utcnow()))


def _process(session: Session, gateway: ToolGateway, exchange: ClaimsExchange, callback: Callback) -> None:
    authenticated = exchange.verifies_callbacks
    try:
        nhcx.handle_callback(session, gateway, exchange, callback, authenticated=authenticated)
        session.commit()
    except Exception:
        # NHCX does not wait for us to finish thinking: keep the message so it can be replayed, and still receipt it.
        logger.exception("NHCX callback %s could not be applied", callback.api_call_id)
        session.rollback()
        nhcx.record_failed_callback(session, exchange, callback, authenticated=authenticated)
        session.commit()


# --- case endpoints ---------------------------------------------------------------------------------------------


class EligibilityIn(BaseModel):
    purpose: fhir.EligibilityPurpose = "benefits"


def _raised_case(session: Session, user: User, case_id: uuid.UUID) -> Case:
    case = session.get(Case, case_id)
    if case is None or not money_sos.can_view(session, user, case):
        raise HTTPException(status_code=404, detail="Case not found.")
    if case.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the person who raised this case can do this.")
    return case


@router.put("/{case_id}/nhcx/details")
def save_details(
    case_id: uuid.UUID, body: nhcx.ClaimDetails, session: SessionDep, user: UserDep, gateway: GatewayDep
) -> dict[str, Any]:
    """The hospital's details for the NHCX bundles. While the plan awaits approval, it is re-planned so the cashless
    request goes over NHCX."""
    case = _raised_case(session, user, case_id)
    nhcx.save_details(session, actor=user, case=case, details=body)
    if case.status == "awaiting_approval" and get_exchange() is not None:
        try:
            money_sos.replan(session, gateway, case, trigger="nhcx_details")
        except GatewayDenied as denied:
            raise http_denied(session, denied) from None
        except money_sos.SosError as error:
            raise HTTPException(status_code=error.status, detail=str(error)) from None
    return money_sos.case_view(session, case, user)


@router.post("/{case_id}/nhcx/eligibility", status_code=202)
def check_eligibility(
    case_id: uuid.UUID, body: EligibilityIn, session: SessionDep, user: UserDep, gateway: GatewayDep
) -> dict[str, Any]:
    """Ask the insurer over NHCX; the answer arrives on the callback and shows on the case timeline."""
    case = _raised_case(session, user, case_id)
    playbook = load_playbooks()[case.playbook]
    ctx = CallContext(session, user, case, playbook.allowed_tools, purposes=playbook.purposes)
    try:
        result = gateway.invoke(nhcx.ELIGIBILITY_TOOL, {"purpose": body.purpose}, ctx)
    except GatewayDenied as denied:
        raise http_denied(session, denied) from None
    except nhcx.ClaimsError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return {**result.data, "evidence": result.evidence.as_dict()}


@router.get("/{case_id}/nhcx/messages")
def messages(case_id: uuid.UUID, session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    case = session.get(Case, case_id)
    if case is None or not money_sos.can_view(session, user, case):
        raise HTTPException(status_code=404, detail="Case not found.")
    return nhcx.messages_view(session, case)
