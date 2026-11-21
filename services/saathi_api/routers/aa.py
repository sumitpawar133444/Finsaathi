"""Account Aggregator consent API (spec §5.4, §9) and the consent dashboard data (§6.17)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.consent import service
from core.consent.templates import UnknownTemplate, get_template, load_templates
from core.profile.service import purge_snapshots
from db.models import AAConsent, User
from integrations.aa.factory import get_aa_provider
from integrations.aa.provider import AAError, AAProvider, WebhookRejected
from integrations.aa.setu import WEBHOOK_TOKEN_HEADER
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/aa", tags=["account aggregator"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
ProviderDep = Annotated[AAProvider, Depends(get_aa_provider)]


class TemplateOut(BaseModel):
    name: str
    title: str
    purpose_text: str
    purpose_code: str
    fi_types: list[str]
    data_range_months: int
    fetch_type: str
    consent_validity: str
    data_life: str
    used_by: list[str]


class ConsentOut(BaseModel):
    id: uuid.UUID
    template: str | None
    title: str | None
    purpose_text: str | None
    purpose_code: str
    provider: str
    status: str
    fi_types: list[str]
    data_range_from: date
    data_range_to: date
    data_life: str
    frequency: str
    expires_at: datetime
    created_at: datetime
    playbook: str | None
    used_by: list[str]
    data_held: dict[str, int]


class ConsentCreate(BaseModel):
    template: str = Field(description="One of GET /aa/templates")
    playbook: str | None = None
    return_to: str | None = Field(
        default=None,
        max_length=500,
        description="Website page the AA sends the browser back to. Must be on SAATHI_WEB_ORIGINS; apps omit it.",
    )


def _return_url(return_to: str | None) -> str:
    settings = get_settings()
    if return_to is None:
        return settings.aa_redirect_url
    parts = urlsplit(return_to)
    if f"{parts.scheme}://{parts.netloc}" not in settings.web_origin_list or parts.username or parts.password:
        raise HTTPException(status_code=422, detail="return_to must be a page on the Saathi website.")
    return return_to


class ConsentCreated(BaseModel):
    consent: ConsentOut
    redirect_url: str = Field(description="Open this in a WebView or browser so the user can approve on the AA.")


class ConsentRevoked(BaseModel):
    consent: ConsentOut
    deleted: dict[str, int]
    provider_notified: bool | None
    provider_error: str | None


def consent_out(session: Session, consent: AAConsent) -> ConsentOut:
    try:
        template = get_template(consent.template) if consent.template else None
    except UnknownTemplate:
        template = None
    return ConsentOut(
        id=consent.id,
        template=consent.template,
        title=template.title if template else None,
        purpose_text=template.purpose_text if template else None,
        purpose_code=consent.purpose_code,
        provider=consent.provider,
        status=consent.status,
        fi_types=list(consent.fi_types),
        data_range_from=consent.data_range_from,
        data_range_to=consent.data_range_to,
        data_life=consent.data_life,
        frequency=consent.frequency,
        expires_at=consent.expires_at,
        created_at=consent.created_at,
        playbook=consent.playbook,
        used_by=list(template.used_by) if template else [],
        data_held=service.data_held(session, consent.id),
    )


def _provider_failure(error: AAError) -> HTTPException:
    return HTTPException(
        status_code=503 if error.retryable else 502, detail=f"The Account Aggregator could not complete this: {error}"
    )


@router.get("/templates")
def list_templates() -> list[TemplateOut]:
    return [
        TemplateOut(**template.model_dump(include=set(TemplateOut.model_fields)))
        for template in load_templates().values()
    ]


@router.post("/consents", status_code=201)
def create_consent(body: ConsentCreate, session: SessionDep, user: UserDep, provider: ProviderDep) -> ConsentCreated:
    redirect_url = _return_url(body.return_to)
    try:
        created = service.create_consent(
            session,
            provider,
            user=user,
            template_name=body.template,
            playbook=body.playbook,
            redirect_url=redirect_url,
        )
    except UnknownTemplate:
        raise HTTPException(status_code=422, detail=f"Unknown consent template {body.template!r}.") from None
    except AAError as error:
        raise _provider_failure(error) from error
    return ConsentCreated(consent=consent_out(session, created.consent), redirect_url=created.redirect_url)


@router.get("/consents")
def list_consents(session: SessionDep, user: UserDep) -> list[ConsentOut]:
    consents = session.execute(
        select(AAConsent).where(AAConsent.user_id == user.id).order_by(AAConsent.created_at.desc())
    ).scalars()
    return [consent_out(session, consent) for consent in consents]


@router.post("/consents/revoke-all")
def revoke_all(session: SessionDep, user: UserDep, provider: ProviderDep) -> list[ConsentRevoked]:
    consents = (
        session.execute(
            select(AAConsent).where(AAConsent.user_id == user.id, AAConsent.status.in_(("PENDING", "ACTIVE", "PAUSED")))
        )
        .scalars()
        .all()
    )
    revoked = []
    for consent in consents:
        outcome = service.revoke_consent(session, provider, consent, actor_user_id=user.id)
        revoked.append(ConsentRevoked(consent=consent_out(session, consent), **outcome))
    purge_snapshots(session, user.id)
    return revoked


@router.post("/consents/{consent_id}/revoke")
def revoke(consent_id: uuid.UUID, session: SessionDep, user: UserDep, provider: ProviderDep) -> ConsentRevoked:
    try:
        consent = service.get_user_consent(session, user.id, consent_id)
    except service.ConsentNotFound:
        raise HTTPException(status_code=404, detail="Consent not found.") from None
    outcome = service.revoke_consent(session, provider, consent, actor_user_id=user.id)
    purge_snapshots(session, user.id)
    return ConsentRevoked(consent=consent_out(session, consent), **outcome)


@router.post("/webhooks", status_code=200)
async def webhook(request: Request, session: SessionDep, provider: ProviderDep) -> dict[str, Any]:
    body = await request.body()
    headers = dict(request.headers)
    # Setu posts to the URL registered on the Bridge, so its shared token travels as ?token=...
    if "token" in request.query_params:
        headers[WEBHOOK_TOKEN_HEADER] = request.query_params["token"]
    return await run_in_threadpool(_process_webhook, session, provider, headers, body)


def _process_webhook(session: Session, provider: AAProvider, headers: dict[str, str], body: bytes) -> dict[str, Any]:
    try:
        event = provider.verify_webhook(headers, body)
    except WebhookRejected as error:
        raise HTTPException(status_code=401, detail=str(error)) from None
    try:
        outcome = service.handle_webhook(session, provider, event)
    except AAError as error:
        raise _provider_failure(error) from error
    return {"ok": True, "action": outcome.action, "detail": outcome.detail}
