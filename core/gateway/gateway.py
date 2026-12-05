"""The tool gateway (spec §3, §8): the only way Saathi reaches partner or data tools.

Checks, in order, on every call; any failure is denied and audited:
1. the tool exists and the case's playbook lists it (allowlist);
2. the input matches the tool's strict schema;
3. family scope: when the case is acting for someone else and the tool touches the owner's data or money, the
   caller must be an active Family Circle member holding the tool's scope, unexpired (move_owner_money never);
4. consent: the subject has an ACTIVE Account Aggregator consent covering the tool's FI types, given for one of the
   call's purposes (narrowed to the tool's own `consent_purposes` when it declares them); the handler reads only
   data fetched for those purposes. Tools marked `accepts_statement_imports` may instead run on the subject's own
   statement uploads whose `statement_import` consent lists the purpose (C1);
5. writes: a single-use approval token (core/approvals, plan §5) bound to exactly this write — same tool,
   arguments, case, caller and idempotency key, signed off by the right person's device — consumed here, plus the
   idempotency key (a repeated key returns the first result instead of acting twice).
Every audit entry carries the owner the case acts for (`on_behalf_of_user_id`).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.consent.templates import UnknownTemplate, get_template
from core.family.scopes import NEVER_GRANTABLE_SCOPES
from core.family.service import scopes_for
from core.gateway.audit import append_audit
from core.gateway.tools import ToolCall, ToolEvidence, ToolResult, ToolSpec
from core.observability.tracing import tracer
from core.signals.context import statement_consent_for
from db.models import AAConsent, Action, Approval, Case, User

_STATUS = {
    "unknown_tool": 404,
    "playbook_scope": 403,
    "invalid_input": 422,
    "not_acting_for": 403,
    "family_scope": 403,
    "consent_required": 409,
    "approval_required": 403,
    "approval_mismatch": 403,
    "approval_token_invalid": 403,
    "approval_token_used": 403,
    "approval_token_expired": 403,
    "approval_intent_mismatch": 403,
    "idempotency_key_required": 422,
    "in_progress": 409,
}


class GatewayDenied(Exception):
    """A refused call. `audit` holds the deny entry's fields so an API handler that rolls back the request can
    write the entry again in a clean transaction (see record_denial)."""

    def __init__(self, code: str, message: str, audit: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.status = _STATUS.get(code, 403)
        self.audit = audit or {}


def record_denial(session: Session, denied: GatewayDenied) -> None:
    """Roll back the half-done request, keep the audit entry for the denial, and commit."""
    session.rollback()
    if denied.audit:
        append_audit(session, **denied.audit)
    session.commit()


@dataclass(frozen=True)
class CallContext:
    session: Session
    actor: User
    case: Case | None
    allowed_tools: frozenset[str]
    approval: Approval | None = None
    idempotency_key: str | None = None
    # The single-use approval token for this write (G4, plan §5 step 6). No token, no write.
    approval_token: str | None = None
    # "user" for a request the user made; "signals_job" when the daily job reads on the user's behalf.
    initiated_by: str = "user"
    # Whom a case-less read is for (a hospital search on Baba's policy). With a case, the case decides.
    acting_for_user_id: uuid.UUID | None = None
    # Consent purposes the playbook may use (spec §11 purpose limitation). Consent-bound tools need one of them.
    purposes: frozenset[str] = frozenset()


class ToolGateway:
    def __init__(self, tools: Mapping[str, ToolSpec]) -> None:
        self._tools = dict(tools)

    def spec(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def invoke(self, name: str, raw_args: Mapping[str, Any], ctx: CallContext) -> ToolResult:
        spec = self._tools.get(name)
        with tracer.start_as_current_span("gateway.invoke") as span:
            span.set_attribute("saathi.tool", name)
            span.set_attribute("saathi.tool_kind", spec.kind if spec else "unknown")
            span.set_attribute("saathi.initiated_by", ctx.initiated_by)
            span.set_attribute("saathi.on_behalf", bool(ctx.case and ctx.case.acting_for_user_id))
            try:
                result = self._invoke(name, raw_args, ctx)
            except GatewayDenied as denied:
                span.set_attribute("saathi.decision", f"deny:{denied.code}")
                raise
            span.set_attribute("saathi.decision", "replay" if result.replayed else "allow")
            return result

    def _invoke(self, name: str, raw_args: Mapping[str, Any], ctx: CallContext) -> ToolResult:
        session, actor, case = ctx.session, ctx.actor, ctx.case
        on_behalf = case.acting_for_user_id if case is not None else ctx.acting_for_user_id
        now = utcnow()
        consent_id: uuid.UUID | None = None

        def deny(code: str, message: str) -> GatewayDenied:
            entry: dict[str, Any] = {
                "action": "gateway.deny",
                "actor_user_id": actor.id,
                "on_behalf_of_user_id": on_behalf,
                "tool": name,
                "case_id": case.id if case else None,
                "consent_id": consent_id,
                "payload": {"code": code, "reason": message, "initiated_by": ctx.initiated_by},
            }
            append_audit(session, **entry)
            return GatewayDenied(code, message, entry)

        spec = self._tools.get(name)
        if spec is None:
            raise deny("unknown_tool", f"{name} is not on the gateway allowlist.")
        if name not in ctx.allowed_tools:
            raise deny("playbook_scope", f"The playbook does not allow {name}.")
        try:
            args = spec.input_model.model_validate(dict(raw_args))
        except ValidationError as error:
            raise deny("invalid_input", "; ".join(item["msg"] for item in error.errors())) from None

        subject = actor
        if spec.subject == "owner" and on_behalf is not None and on_behalf != actor.id:
            owner = session.get(User, on_behalf)
            if owner is None:
                raise deny("not_acting_for", "The person this case is for no longer exists.")
            scope = spec.family_scope or ""
            if scope in NEVER_GRANTABLE_SCOPES:
                raise deny("family_scope", f"{name} moves the owner's money; only the owner can do that.")
            if scope not in scopes_for(session, actor.id, owner.id, now):
                raise deny("family_scope", f"You need the '{scope}' permission from the owner to use {name}.")
            subject = owner

        purposes = ctx.purposes & spec.consent_purposes if spec.consent_purposes else ctx.purposes
        if spec.consent_fi_types:
            consent = _active_consent(session, subject.id, spec.consent_fi_types, purposes)
            uploads = (
                statement_consent_for(session, subject.id, purposes)
                if consent is None and spec.accepts_statement_imports
                else None
            )
            if consent is None and uploads is None:
                raise deny(
                    "consent_required",
                    f"{name} needs an active Account Aggregator consent for {', '.join(spec.consent_fi_types)}"
                    " given for this purpose.",
                )
            consent_id = consent.id if consent is not None else uploads

        action: Action | None = None
        if spec.kind == "write":
            replay, token_id = self._check_write(ctx, spec, args, now, deny)
            if replay is not None:
                return replay
            assert case is not None and ctx.idempotency_key is not None
            action = Action(
                id=uuid.uuid4(),
                case_id=case.id,
                approval_id=ctx.approval.id if ctx.approval else None,
                approval_token_id=token_id,
                tool=name,
                args_redacted=args.model_dump(mode="json"),
                status="submitted",
                idempotency_key=ctx.idempotency_key,
            )
            session.add(action)
            session.flush()

        request_id = uuid.uuid4().hex[:12]
        output = spec.handler(ToolCall(session, subject, actor, case, now, request_id, purposes), args)
        if action is not None:
            action.status, action.result_ref = "completed", output.ref
        evidence = ToolEvidence(source=f"mcp:{spec.server}", source_ref=f"{name}#{output.ref}", observed_at=now)
        append_audit(
            session,
            action="gateway.allow",
            actor_user_id=actor.id,
            on_behalf_of_user_id=on_behalf,
            tool=name,
            case_id=case.id if case else None,
            consent_id=consent_id,
            payload={
                "args": args.model_dump(mode="json"),
                "ref": output.ref,
                "subject": subject.id,
                "initiated_by": ctx.initiated_by,
            },
        )
        session.flush()
        return ToolResult(name, output.data, evidence, action.id if action else None)

    def _check_write(
        self, ctx: CallContext, spec: ToolSpec, args: Any, now: Any, deny: Any
    ) -> tuple[ToolResult | None, uuid.UUID | None]:
        from core.approvals.service import TokenRefused, consume_token

        case = ctx.case
        if case is None or not ctx.approval_token:
            raise deny("approval_required", f"{spec.name} changes something; it needs a valid approval token first.")
        if not ctx.idempotency_key:
            raise deny("idempotency_key_required", "Write tools need an idempotency key.")
        existing = ctx.session.execute(
            select(Action).where(Action.idempotency_key == ctx.idempotency_key)
        ).scalar_one_or_none()
        if existing is not None and (existing.tool != spec.name or existing.case_id != case.id):
            raise deny("approval_mismatch", "This idempotency key belongs to a different action.")
        if existing is not None and existing.status != "completed":
            raise deny("in_progress", "This action is already being carried out.")
        try:
            token = consume_token(
                ctx.session,
                ctx.approval_token,
                spec=spec,
                args=args,
                case=case,
                actor=ctx.actor,
                idempotency_key=ctx.idempotency_key,
                now=now,
            )
        except TokenRefused as refused:
            raise deny(refused.code, str(refused)) from None
        if existing is not None:
            # Approved again, already done: the first result, not a second action.
            replay = ToolResult(
                spec.name,
                {"reference": existing.result_ref, "status": "completed"},
                ToolEvidence(f"mcp:{spec.server}", f"{spec.name}#{existing.result_ref}", now),
                existing.id,
                replayed=True,
            )
            return replay, token.id
        return None, token.id


def _active_consent(
    session: Session, user_id: uuid.UUID, fi_types: tuple[str, ...], purposes: frozenset[str]
) -> AAConsent | None:
    for consent in session.execute(
        select(AAConsent)
        .where(AAConsent.user_id == user_id, AAConsent.status == "ACTIVE")
        .order_by(AAConsent.created_at.desc())
    ).scalars():
        if (
            set(fi_types) <= set(consent.fi_types)
            and consent.expires_at > utcnow()
            and purposes & consent_uses(consent)
        ):
            return consent
    return None


def consent_uses(consent: AAConsent) -> set[str]:
    """What the user consented this data may be used for: the template's `used_by` (spec §11 purpose limitation)."""
    try:
        return set(get_template(consent.template).used_by) if consent.template else set()
    except UnknownTemplate:
        return set()
