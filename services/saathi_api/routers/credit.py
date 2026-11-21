"""Credit health (M12): Saathi's estimate of a credit score from a credit report, and what would move it.

- POST /credit/consent `{agree: true}`: record the user's consent (the words they agreed to), fetch the report.
- DELETE /credit/consent: withdraw it; every report fetched under it is deleted.
- GET /credit: the estimate (saathi-credit-v1, 300-900, NOT a bureau score), factors, report summary and facts.
- POST /credit/simulate `{scenario}`: the estimate after one hypothetical change.
Without the consent: 403 with `{needs_consent: "credit_report"}`. Only a mock bureau exists; production answers 503.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.credit import service
from core.decision.credit import Scenario
from core.profile.service import purge_snapshots
from db.models import User
from integrations.bureau.factory import get_bureau_provider
from integrations.bureau.provider import BureauError, BureauProvider
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/credit", tags=["credit"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


def _provider() -> BureauProvider:
    try:
        return get_bureau_provider()
    except BureauError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None


ProviderDep = Annotated[BureauProvider, Depends(_provider)]


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agree: Literal[True] = Field(description="The user read the consent text and agrees")


class SimulateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: Scenario


def _needs_consent() -> JSONResponse:
    return JSONResponse(
        {
            "detail": "This needs your consent to fetch your credit report first.",
            "needs_consent": service.PURPOSE,
            "consent": {
                "title": service.consent_settings().title,
                "text": service.consent_settings().text,
                "used_by": list(service.consent_settings().used_by),
            },
        },
        status_code=403,
    )


def _bureau_failed(error: BureauError) -> HTTPException:
    return HTTPException(
        status_code=503 if error.retryable else 502, detail=f"The credit bureau could not answer: {error}"
    )


@router.post("/consent", status_code=201)
def give_consent(body: ConsentIn, session: SessionDep, user: UserDep, provider: ProviderDep) -> dict[str, Any]:
    now = utcnow()
    consent, _ = service.grant_consent(session, user, now)
    try:
        row = service.fetch_report(session, user, consent, provider, now)
    except BureauError as error:
        raise _bureau_failed(error) from None
    return service.credit_view(consent, row, now)


@router.delete("/consent")
def withdraw_consent(session: SessionDep, user: UserDep) -> dict[str, Any]:
    outcome = service.revoke_consent(session, user, utcnow())
    if outcome is None:
        raise HTTPException(status_code=404, detail="You haven't given consent for your credit report.")
    consent, deleted = outcome
    purge_snapshots(session, user.id)
    return {"revoked": True, "consent": service.consent_view(consent), "deleted": deleted}


@router.get("")
def get_credit(session: SessionDep, user: UserDep, provider: ProviderDep) -> Any:
    now = utcnow()
    try:
        consent, row = service.current_report(session, user, provider, now, use=service.HEALTH_USE)
    except service.CreditConsentRequired:
        return _needs_consent()
    except BureauError as error:
        raise _bureau_failed(error) from None
    return service.credit_view(consent, row, now)


@router.post("/simulate")
def simulate(body: SimulateIn, session: SessionDep, user: UserDep, provider: ProviderDep) -> Any:
    now = utcnow()
    try:
        consent, row = service.current_report(session, user, provider, now, use=service.HEALTH_USE)
    except service.CreditConsentRequired:
        return _needs_consent()
    except BureauError as error:
        raise _bureau_failed(error) from None
    if row is None:
        raise HTTPException(status_code=404, detail="The credit bureau has no credit history for you yet.")
    return service.simulate_view(consent, row, body.scenario, now)
