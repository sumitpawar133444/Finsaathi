"""Account Aggregator consent lifecycle (spec §5.4): create, follow webhooks, fetch, normalise, revoke, expire.

Rules this module enforces:
- Data is requested, fetched and stored only under a consent whose ACTIVE status the provider has confirmed. A
  webhook only prompts Saathi to ask the provider; its body is never trusted on its own.
- A fetch replaces everything held under that consent (snapshots and derived rows).
- Revoking, expiry and the end of data life delete every row fetched under the consent, even if telling the
  provider fails (that failure is audited for follow-up).
- Every step is written to the hash-chained audit log with the consent id.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from core.clock import get_clock, utcnow
from core.consent.templates import get_template
from core.demo.sandbox import sandbox_account
from core.durations import parse_duration
from core.gateway.audit import append_audit
from core.signals.normalise import CategoryFallback, IngestResult, normalise_fi_data
from db.models import AAConsent, Account, FISnapshot, Holding, Policy, Transaction, User
from integrations.aa.provider import AAError, AAProvider, FIData, SessionRef, WebhookEvent

# States in which data may be held. Anything else means it must be gone.
_HOLDS_DATA = frozenset({"ACTIVE", "PAUSED"})
_PURGE_ON = frozenset({"REVOKED", "EXPIRED", "REJECTED"})


class ConsentNotFound(LookupError):
    pass


class ConsentStateError(RuntimeError):
    pass


@dataclass(frozen=True)
class CreatedConsent:
    consent: AAConsent
    redirect_url: str


@dataclass
class WebhookOutcome:
    action: str
    consent_id: uuid.UUID | None = None
    detail: dict[str, Any] = field(default_factory=dict)


def _db_state(state: str) -> str:
    # Setu's FIP-selector flow starts at INITIATED, which means the same as PENDING for us: awaiting the customer.
    return "PENDING" if state == "INITIATED" else state


def create_consent(
    session: Session,
    provider: AAProvider,
    *,
    user: User,
    template_name: str,
    playbook: str | None = None,
    redirect_url: str | None = None,
) -> CreatedConsent:
    template = get_template(template_name)
    user_ref, fip_ids = user.phone, tuple[str, ...]()
    if provider.name == "setu" and (link := sandbox_account(user.phone)) is not None:
        # A synthetic person has no real mobile: their consent goes to their AA sandbox test account (core/demo).
        user_ref, fip_ids = link.mobile, link.fip_ids
    request = template.build_request(get_clock().today(), redirect_url, fip_ids)
    handle = provider.create_consent(user_ref, request)
    now = utcnow()
    consent = AAConsent(
        id=uuid.uuid4(),
        user_id=user.id,
        provider=provider.name,
        template=template.name,
        consent_handle=handle.handle,
        consent_id=handle.consent_id,
        status=_db_state(handle.status),
        purpose_code=template.purpose_code,
        fi_types=list(template.fi_types),
        data_range_from=request.data_from,
        data_range_to=request.data_to,
        data_life=template.data_life,
        frequency=template.frequency,
        expires_at=now + parse_duration(template.consent_validity),
        playbook=playbook,
    )
    session.add(consent)
    session.flush()
    append_audit(
        session,
        action="aa.consent_requested",
        actor_user_id=user.id,
        consent_id=consent.id,
        tool=f"aa.{provider.name}.create_consent",
        payload={
            "template": template.name,
            "fi_types": template.fi_types,
            "from": request.data_from,
            "to": request.data_to,
            "handle": handle.handle,
        },
    )
    return CreatedConsent(consent=consent, redirect_url=handle.redirect_url)


def find_by_provider_ref(session: Session, ref: str) -> AAConsent | None:
    return session.execute(
        select(AAConsent).where(or_(AAConsent.consent_handle == ref, AAConsent.consent_id == ref))
    ).scalar_one_or_none()


def handle_webhook(
    session: Session, provider: AAProvider, event: WebhookEvent, *, fallback: CategoryFallback | None = None
) -> WebhookOutcome:
    if event.kind == "ignored":
        return WebhookOutcome("ignored")
    consent = find_by_provider_ref(session, event.consent_ref)
    if consent is None:
        append_audit(session, action="aa.webhook_unknown_consent", payload={"ref": event.consent_ref})
        return WebhookOutcome("unknown_consent")
    if consent.provider != provider.name:
        return WebhookOutcome("wrong_provider", consent.id)
    if event.kind == "consent_status":
        return sync_consent_status(session, provider, consent)
    return _on_session_update(session, provider, consent, event, fallback)


def sync_consent_status(session: Session, provider: AAProvider, consent: AAConsent) -> WebhookOutcome:
    confirmed = provider.get_consent_status(consent.consent_handle)
    previous, current = consent.status, _db_state(confirmed.status)
    consent.status = current
    if confirmed.consent_id:
        consent.consent_id = confirmed.consent_id
    append_audit(
        session,
        action="aa.consent_status",
        actor_user_id=consent.user_id,
        consent_id=consent.id,
        tool=f"aa.{provider.name}.get_consent_status",
        payload={"from": previous, "to": current},
    )
    if current == "ACTIVE" and previous != "ACTIVE":
        session_ref = provider.request_data(_provider_id(consent), consent.data_range_from, consent.data_range_to)
        append_audit(
            session,
            action="aa.data_requested",
            actor_user_id=consent.user_id,
            consent_id=consent.id,
            tool=f"aa.{provider.name}.request_data",
            payload={"session": session_ref.session_id},
        )
        return WebhookOutcome("data_requested", consent.id, {"session": session_ref.session_id})
    if current in _PURGE_ON:
        deleted = purge_consent_data(session, consent)
        return WebhookOutcome(f"consent_{current.lower()}", consent.id, {"deleted": deleted})
    return WebhookOutcome("status_updated", consent.id, {"status": current})


def _on_session_update(
    session: Session,
    provider: AAProvider,
    consent: AAConsent,
    event: WebhookEvent,
    fallback: CategoryFallback | None,
) -> WebhookOutcome:
    if consent.status != "ACTIVE":
        append_audit(
            session,
            action="aa.fetch_refused",
            consent_id=consent.id,
            payload={"reason": f"consent is {consent.status}", "session": event.session_id},
        )
        return WebhookOutcome("consent_not_active", consent.id)
    if event.status not in ("COMPLETED", "PARTIAL") or not event.session_id:
        return WebhookOutcome("session_not_ready", consent.id, {"status": event.status})
    fi = provider.fetch_data(SessionRef(session_id=event.session_id, consent_id=_provider_id(consent)))
    result = ingest_fi_data(session, consent, fi, fetched_at=utcnow(), source=f"aa:{provider.name}", fallback=fallback)
    append_audit(
        session,
        action="aa.data_fetched",
        actor_user_id=consent.user_id,
        consent_id=consent.id,
        tool=f"aa.{provider.name}.fetch_data",
        payload={"session": event.session_id, **result.as_counts()},
    )
    return WebhookOutcome("data_fetched", consent.id, result.as_counts())


def ingest_fi_data(
    session: Session,
    consent: AAConsent,
    fi_data: Sequence[FIData],
    *,
    fetched_at: datetime,
    source: str,
    fallback: CategoryFallback | None = None,
) -> IngestResult:
    """Store FI data fetched under `consent`, replacing what was held before, then normalise it."""
    if consent.status != "ACTIVE":
        raise ConsentStateError(f"refusing to store data under a {consent.status} consent")
    purge_consent_data(session, consent)
    delete_after = fetched_at + parse_duration(consent.data_life)
    total = IngestResult()
    for fi in fi_data:
        snapshot = FISnapshot(
            id=uuid.uuid4(),
            consent_id=consent.id,
            fip_id=fi.fip_id,
            fi_type=fi.fi_type,
            payload=fi.raw,
            fetched_at=fetched_at,
            delete_after=delete_after,
        )
        session.add(snapshot)
        session.flush()
        total.snapshots += 1
        part = normalise_fi_data(
            session,
            user_id=consent.user_id,
            consent_id=consent.id,
            snapshot=snapshot,
            fi=fi,
            source=source,
            fallback=fallback,
        )
        total.accounts += part.accounts
        total.transactions += part.transactions
        total.recurring_groups += part.recurring_groups
        total.policies += part.policies
        total.holdings += part.holdings
        total.skipped.extend(part.skipped)
    return total


def data_held(session: Session, consent_id: uuid.UUID) -> dict[str, int]:
    def count(statement: Any) -> int:
        return int(session.execute(statement).scalar_one())

    return {
        "snapshots": count(select(func.count()).select_from(FISnapshot).where(FISnapshot.consent_id == consent_id)),
        "accounts": count(select(func.count()).select_from(Account).where(Account.consent_id == consent_id)),
        "transactions": count(
            select(func.count()).select_from(Transaction).join(Account).where(Account.consent_id == consent_id)
        ),
        "policies": count(select(func.count()).select_from(Policy).where(Policy.consent_id == consent_id)),
        "holdings": count(select(func.count()).select_from(Holding).where(Holding.consent_id == consent_id)),
    }


def purge_consent_data(session: Session, consent: AAConsent) -> dict[str, int]:
    """Delete every row fetched under the consent. Transactions and clauses go with their account/policy."""
    held = data_held(session, consent.id)
    session.execute(delete(FISnapshot).where(FISnapshot.consent_id == consent.id))
    session.execute(delete(Account).where(Account.consent_id == consent.id))
    session.execute(delete(Policy).where(Policy.consent_id == consent.id))
    session.execute(delete(Holding).where(Holding.consent_id == consent.id))
    session.flush()
    session.expire_all()
    return held


def revoke_consent(
    session: Session, provider: AAProvider, consent: AAConsent, *, actor_user_id: uuid.UUID
) -> dict[str, Any]:
    provider_notified: bool | None = None
    error: str | None = None
    if consent.status in _HOLDS_DATA:
        try:
            provider.revoke_consent(_provider_id(consent))
            provider_notified = True
        except AAError as failure:
            # Local deletion must not wait on the provider; the audit entry flags it for a retry.
            provider_notified, error = False, f"{failure.code or 'error'}: {failure}"
    previous = consent.status
    consent.status = "REVOKED" if previous not in ("EXPIRED", "REJECTED") else previous
    deleted = purge_consent_data(session, consent)
    append_audit(
        session,
        action="aa.consent_revoked",
        actor_user_id=actor_user_id,
        consent_id=consent.id,
        tool=f"aa.{provider.name}.revoke_consent",
        payload={"from": previous, "deleted": deleted, "provider_notified": provider_notified, "error": error},
    )
    return {"deleted": deleted, "provider_notified": provider_notified, "provider_error": error}


def expire_and_purge(session: Session, now: datetime | None = None) -> list[uuid.UUID]:
    """Expire consents past their validity and delete data past its data life. Run daily (scheduler, M3)."""
    moment = now or utcnow()
    touched: list[uuid.UUID] = []
    expired = (
        session.execute(
            select(AAConsent).where(
                AAConsent.expires_at <= moment, AAConsent.status.in_(("PENDING", "ACTIVE", "PAUSED"))
            )
        )
        .scalars()
        .all()
    )
    for consent in expired:
        consent.status = "EXPIRED"
        deleted = purge_consent_data(session, consent)
        append_audit(session, action="aa.consent_expired", consent_id=consent.id, payload={"deleted": deleted})
        touched.append(consent.id)
    stale_ids = (
        session.execute(select(FISnapshot.consent_id).where(FISnapshot.delete_after <= moment).distinct())
        .scalars()
        .all()
    )
    for consent_id in stale_ids:
        stale = session.get(AAConsent, consent_id)
        if stale is None or stale.id in touched:
            continue
        deleted = purge_consent_data(session, stale)
        append_audit(session, action="aa.data_life_ended", consent_id=stale.id, payload={"deleted": deleted})
        touched.append(stale.id)
    return touched


def get_user_consent(session: Session, user_id: uuid.UUID, consent_id: uuid.UUID) -> AAConsent:
    consent = session.get(AAConsent, consent_id)
    if consent is None or consent.user_id != user_id:
        raise ConsentNotFound(str(consent_id))
    return consent


def _provider_id(consent: AAConsent) -> str:
    return consent.consent_id or consent.consent_handle
