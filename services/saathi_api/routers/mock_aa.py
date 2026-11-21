"""The mock Account Aggregator's consent screen: what Setu's hosted screens do, minimally, for local demos.

Mounted only outside production and only when AA_PROVIDER=mock. The app opens the `redirect_url` returned by
POST /aa/consents (a WebView in Flutter); approving here makes the mock AA send its webhooks.
"""

from __future__ import annotations

from html import escape
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse

from core.config import get_settings
from integrations.aa.factory import get_aa_provider
from integrations.aa.mock import MockAAProvider, MockConsent
from integrations.aa.provider import AAError, AAProvider

router = APIRouter(prefix="/mock-aa", tags=["mock account aggregator"], include_in_schema=False)


def mock_provider(provider: Annotated[AAProvider, Depends(get_aa_provider)]) -> MockAAProvider:
    if not isinstance(provider, MockAAProvider):
        raise HTTPException(status_code=404)
    return provider


MockDep = Annotated[MockAAProvider, Depends(mock_provider)]


def _consent(provider: MockAAProvider, handle: str) -> MockConsent:
    try:
        return provider.describe(handle)
    except AAError:
        raise HTTPException(status_code=404, detail="Consent request not found.") from None


def _page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
        f"<title>{escape(title)}</title><style>body{{font-family:system-ui;max-width:28rem;margin:2rem auto;"
        "padding:0 1rem;color:#0A1F44}button{padding:.7rem 1.2rem;margin-right:.5rem;border:0;border-radius:.5rem}"
        ".ok{background:#00B8F0;color:#fff}.no{background:#F2F6FB}</style></head>"
        f"<body><p><small>Mock Account Aggregator (synthetic data)</small></p>{body}</body></html>"
    )


@router.get("/consents/{handle}", response_class=HTMLResponse)
def consent_screen(handle: str, provider: MockDep) -> HTMLResponse:
    consent = _consent(provider, handle)
    request = consent.request
    actions = (
        f"<form method='post' action='{escape(handle)}/approve' style='display:inline'>"
        "<button class='ok'>Approve</button></form>"
        f"<form method='post' action='{escape(handle)}/reject' style='display:inline'>"
        "<button class='no'>Reject</button></form>"
        if consent.status == "PENDING"
        else f"<p>This request is <b>{escape(consent.status)}</b>.</p>"
    )
    return _page(
        "Review data request",
        f"<h2>Saathi wants to read your data</h2><p>{escape(request.purpose_text)}</p><ul>"
        f"<li>Data: {escape(', '.join(request.fi_types))}</li>"
        f"<li>From {request.data_from:%d %b %Y} to {request.data_to:%d %b %Y}</li>"
        f"<li>Fetch: {escape(request.fetch_type.lower())}</li>"
        f"<li>Purpose code: {escape(request.purpose_code)}</li></ul>{actions}",
    )


@router.post("/consents/{handle}/approve", response_class=HTMLResponse)
def approve(handle: str, provider: MockDep) -> HTMLResponse:
    consent = _consent(provider, handle)
    try:
        provider.approve(handle)
    except AAError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return _done(consent, "Approved", "Saathi will receive your data shortly.")


@router.post("/consents/{handle}/reject", response_class=HTMLResponse)
def reject(handle: str, provider: MockDep) -> HTMLResponse:
    consent = _consent(provider, handle)
    try:
        provider.reject(handle)
    except AAError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return _done(consent, "Rejected", "Nothing will be shared.")


def _done(consent: MockConsent, title: str, message: str) -> HTMLResponse:
    # The return link was checked against SAATHI_WEB_ORIGINS when the consent was created.
    back = escape(consent.request.redirect_url or get_settings().aa_redirect_url)
    return _page(title, f"<h2>{escape(title)}</h2><p>{escape(message)}</p><p><a href='{back}'>Back to Saathi</a></p>")
