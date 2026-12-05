"""NHCX on a Money SOS case (G3): the claim details, the two gateway tools, every message recorded and audited, and
the payer's answers mapped into the case.

- `nhcx.check_eligibility` (read) asks the payer whether the policy is in force and what the package needs.
- `nhcx.submit_preauth` (write) sends the cashless pre-authorisation. It runs only from an approved Money SOS option,
  under the gateway's approval and idempotency checks, for the estimate the decision engine planned with.
- The payer answers asynchronously on our callbacks. An approval or rejection becomes the case's `cashless_approved`
  fact (NHCX evidence) and, when the amount differs from the plan's, Money SOS re-plans pay-now and the gap through
  `core.decision`. Nothing here computes money.

Each message is an `NHCXMessage` row whose identifiers and status are covered by an `nhcx.sent`/`nhcx.received`
audit entry. Clinical content is stored only encrypted.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.gateway.audit import append_audit
from core.gateway.gateway import ToolGateway
from core.gateway.tools import IntentTerms, ToolCall, ToolEvidence, ToolInput, ToolOutput, ToolSpec
from core.money import format_inr
from core.orchestrator.common import add_timeline, record_fact
from db.models import Case, CaseFact, NHCXCaseDetails, NHCXMessage, User
from integrations.nhcx import fhir
from integrations.nhcx.client import NHCXError
from integrations.nhcx.exchange import ClaimsExchange, get_exchange
from integrations.nhcx.jwe import JWEError
from integrations.nhcx.protocol import (
    ELIGIBILITY_CHECK,
    PREAUTH_SUBMIT,
    WORKFLOW_PREAUTH_NEW,
    Callback,
    Envelope,
    new_request,
)

logger = logging.getLogger(__name__)

SERVER = "nhcx"
ELIGIBILITY_TOOL = "nhcx.check_eligibility"
PREAUTH_TOOL = "nhcx.submit_preauth"
_KINDS = {"coverageeligibility": "eligibility", "preauth": "preauth"}


class ClaimsError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


class ClaimDetails(BaseModel):
    """What the hospital desk gives for the bundles. Amounts are not among them: they come from the plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    beneficiary: fhir.Beneficiary
    policy: fhir.PolicyRef
    facility: fhir.Facility
    doctor: fhir.Doctor
    treatment: fhir.Treatment


def case_number(case: Case) -> str:
    """Our case number on the exchange (Claim.identifier typed CLN, also Bundle.id)."""
    return f"SAATHI-{case.id.hex[:20].upper()}"


def load_details(session: Session, case_id: uuid.UUID) -> ClaimDetails | None:
    row = session.execute(select(NHCXCaseDetails).where(NHCXCaseDetails.case_id == case_id)).scalar_one_or_none()
    return ClaimDetails.model_validate(row.details) if row is not None else None


def nhcx_ready(session: Session, case: Case) -> bool:
    """True when claims for this case go through NHCX: an exchange is configured and the desk's details are in."""
    return load_details(session, case.id) is not None and get_exchange() is not None


def save_details(
    session: Session, *, actor: User | None, case: Case, details: ClaimDetails, staff: dict[str, str] | None = None
) -> None:
    """Save the desk's details, given by the person who raised the case (`actor`) or by frontline staff (`staff`:
    their email and role, G6)."""
    row = session.execute(select(NHCXCaseDetails).where(NHCXCaseDetails.case_id == case.id)).scalar_one_or_none()
    if row is None:
        row = NHCXCaseDetails(id=uuid.uuid4(), case_id=case.id)
        session.add(row)
    row.details = details.model_dump(mode="json")
    row.saved_by_user_id = actor.id if actor else None
    by = f" · by the {staff['label'].lower()}" if staff else ""
    add_timeline(
        session,
        case,
        "nhcx:details_saved",
        "Hospital details saved for the cashless request",
        f"{details.facility.name} · {details.treatment.package_name}{by}",
    )
    append_audit(
        session,
        action="nhcx.details_saved",
        actor_user_id=actor.id if actor else None,
        on_behalf_of_user_id=case.acting_for_user_id,
        case_id=case.id,
        payload={"case_number": case_number(case), "details": row.details, "staff": staff},
    )
    session.flush()


# --- messages and the ledger ------------------------------------------------------------------------------------


def _record(
    session: Session,
    *,
    exchange: ClaimsExchange,
    case_id: uuid.UUID | None,
    direction: Literal["outbound", "inbound"],
    kind: str,
    path: str,
    header: dict[str, Any],
    outcome: str,
    content: Any,
    authenticated: bool = False,
    error_code: str | None = None,
    error_message: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    on_behalf_of_user_id: uuid.UUID | None = None,
    api_call_id: str | None = None,
) -> NHCXMessage:
    def field(name: str) -> str | None:
        value = header.get(f"x-hcx-{name}")
        return str(value) if value not in (None, "") else None

    ids = {
        "api_call_id": api_call_id or field("api_call_id") or f"unidentified-{uuid.uuid4()}",
        "correlation_id": field("correlation_id"),
        "request_id": field("request_id"),
        "workflow_id": field("workflow_id"),
        "protocol_status": field("status"),
        "sender_code": field("sender_code"),
        "recipient_code": field("recipient_code"),
    }
    audit = append_audit(
        session,
        action="nhcx.sent" if direction == "outbound" else "nhcx.received",
        actor_user_id=actor_user_id,
        on_behalf_of_user_id=on_behalf_of_user_id,
        tool=f"nhcx:{path}",
        case_id=case_id,
        payload={
            **ids,
            "exchange": exchange.name,
            "kind": kind,
            "outcome": outcome,
            "error_code": error_code,
            "authenticated": authenticated,
        },
    )
    message = NHCXMessage(
        id=uuid.uuid4(),
        case_id=case_id,
        direction=direction,
        kind=kind,
        path=path,
        exchange=exchange.name,
        outcome=outcome,
        error_code=error_code,
        error_message=error_message,
        authenticated=authenticated,
        content=content,
        audit_id=audit.id,
        **ids,
    )
    session.add(message)
    session.flush()
    return message


def _exchange() -> ClaimsExchange:
    exchange = get_exchange()
    if exchange is None:
        raise ClaimsError("NHCX is not configured (see ABDM_CLIENT_ID and NHCX_* in .env.example).", 409)
    return exchange


def _details(session: Session, case: Case | None) -> tuple[Case, ClaimDetails]:
    if case is None:
        raise ClaimsError("NHCX calls belong to a case.", 422)
    details = load_details(session, case.id)
    if details is None:
        raise ClaimsError("Add the hospital's details for this case before contacting the insurer.", 409)
    return case, details


def _send(
    call: ToolCall,
    case: Case,
    exchange: ClaimsExchange,
    path: str,
    kind: str,
    bundle: dict[str, Any],
    envelope: Envelope,
) -> str | None:
    try:
        sent = exchange.submit(path, bundle, envelope)
    except (NHCXError, JWEError) as error:
        # The request rolls back with this error, audit included; the log keeps the attempt.
        logger.warning("NHCX %s for case %s failed: %s", path, case.id, error)
        raise ClaimsError(f"The claims exchange did not accept the request: {error}", 502) from None
    _record(
        call.session,
        exchange=exchange,
        case_id=case.id,
        direction="outbound",
        kind=kind,
        path=path,
        header=envelope.header(),
        outcome=sent.acknowledgement.protocol_status or "accepted",
        content={"bundle": bundle, "acknowledgement": sent.acknowledgement.body},
        actor_user_id=call.actor.id,
        on_behalf_of_user_id=case.acting_for_user_id,
    )
    return sent.acknowledgement.protocol_status


# --- gateway tools ----------------------------------------------------------------------------------------------


class EligibilityInput(ToolInput):
    purpose: fhir.EligibilityPurpose = "benefits"
    # TODO(verify): the use-case table says eligibility carries no workflow code, the sample headers send 11
    # (patient admitted). Omitted unless asked for.
    workflow_id: Literal["10", "11"] | None = None


class PreauthInput(ToolInput):
    amount: Decimal = Field(gt=0, le=Decimal("10000000"))
    hospital: str = Field(min_length=2, max_length=160)


def check_eligibility(call: ToolCall, args: EligibilityInput) -> ToolOutput:
    case, details = _details(call.session, call.case)
    exchange = _exchange()
    wants_item = args.purpose in ("benefits", "auth-requirements")
    request = fhir.EligibilityRequest(
        case_number=case_number(case),
        purpose=args.purpose,
        beneficiary=details.beneficiary,
        policy=details.policy,
        facility=details.facility,
        doctor=details.doctor,
        serviced_date=details.treatment.admission.date(),
        package_code=details.treatment.package_code if wants_item else None,
        package_name=details.treatment.package_name if wants_item else None,
    )
    envelope = new_request(
        exchange.participant_code,
        exchange.payer_code,
        call.now,
        workflow_id=args.workflow_id,
        ben_abha_id=details.beneficiary.abha_number,
    )
    status = _send(
        call, case, exchange, ELIGIBILITY_CHECK, "eligibility", fhir.eligibility_bundle(request, call.now), envelope
    )
    return ToolOutput(
        {
            "status": "sent",
            "purpose": args.purpose,
            "correlation_id": envelope.correlation_id,
            "api_call_id": envelope.api_call_id,
            "protocol_status": status,
            "exchange": exchange.source_label,
        },
        envelope.correlation_id,
    )


def submit_preauth(call: ToolCall, args: PreauthInput) -> ToolOutput:
    case, details = _details(call.session, call.case)
    exchange = _exchange()
    request = fhir.PreauthRequest(
        case_number=case_number(case),
        beneficiary=details.beneficiary,
        policy=details.policy,
        facility=details.facility,
        doctor=details.doctor,
        treatment=details.treatment,
        amount=args.amount,
    )
    envelope = new_request(
        exchange.participant_code,
        exchange.payer_code,
        call.now,
        workflow_id=WORKFLOW_PREAUTH_NEW,
        use_case="New",
        ben_abha_id=details.beneficiary.abha_number,
    )
    status = _send(call, case, exchange, PREAUTH_SUBMIT, "preauth", fhir.preauth_bundle(request, call.now), envelope)
    return ToolOutput(
        {
            "reference": envelope.correlation_id,
            "status": "submitted",
            "api_call_id": envelope.api_call_id,
            "protocol_status": status,
            "case_number": request.case_number,
            "amount": str(args.amount),
            "exchange": exchange.source_label,
        },
        envelope.correlation_id,
    )


TOOLS = [
    ToolSpec(
        ELIGIBILITY_TOOL,
        SERVER,
        "read",
        "owner",
        EligibilityInput,
        check_eligibility,
        "Ask the insurer over NHCX whether the policy is in force and what the package needs.",
        family_scope="view_policy",
    ),
    ToolSpec(
        PREAUTH_TOOL,
        SERVER,
        "write",
        "owner",
        PreauthInput,
        submit_preauth,
        "Send the cashless pre-authorisation to the insurer over NHCX.",
        family_scope="raise_claim",
        intent=lambda a: IntentTerms("submit_preauth", a.amount, a.hospital),
    ),
]


# --- callbacks --------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CallbackOutcome:
    outcome: str
    duplicate: bool = False
    case_id: uuid.UUID | None = None


def handle_callback(
    session: Session, gateway: ToolGateway, exchange: ClaimsExchange, callback: Callback, *, authenticated: bool
) -> CallbackOutcome:
    """Record one delivery and apply it to its case. Idempotent on x-hcx-api_call_id."""
    api_call_id = callback.api_call_id
    if (
        api_call_id is not None
        and session.execute(select(NHCXMessage.id).where(NHCXMessage.api_call_id == api_call_id)).first()
    ):
        return CallbackOutcome("duplicate", duplicate=True)
    kind = "error" if callback.kind == "error_report" else _KINDS.get(callback.entity_type, "error")
    request = _request_for(session, callback.correlation_id)
    case_id = request.case_id if request is not None else None
    path = f"/v1/{callback.entity_type}" if callback.kind == "error_report" else _callback_path(callback.entity_type)

    def record(outcome: str, content: Any, **extra: Any) -> CallbackOutcome:
        _record(
            session,
            exchange=exchange,
            case_id=case_id,
            direction="inbound",
            kind=kind,
            path=path,
            header=callback.header,
            outcome=outcome,
            content=content,
            authenticated=authenticated,
            api_call_id=api_call_id,
            **extra,
        )
        return CallbackOutcome(outcome, case_id=case_id)

    if callback.kind == "error_report":
        result = record("error_report", {"body": callback.raw})
        if case_id is not None:
            _timeline(session, case_id, "nhcx:error_report", "The claims exchange reported a problem", None)
        return result
    recipient = callback.field("recipient_code")
    if recipient != exchange.participant_code:
        case_id = None
        return record("wrong_recipient", {"body": callback.raw}, error_message=f"addressed to {recipient}")
    if callback.kind == "protocol_response":
        code, message = _error_details(callback.header.get("x-hcx-error_details"))
        result = record("error", {"body": callback.raw}, error_code=code, error_message=message)
        if case_id is not None:
            _timeline(
                session,
                case_id,
                "nhcx:error",
                "The insurer could not process the request",
                f"{code}: {message}" if code else message,
            )
        return result
    if request is None:
        return record("unmatched", {"body": callback.raw}, error_message="no request with this correlation id")
    assert callback.payload is not None
    try:
        header, bundle = exchange.open(callback.payload)
    except JWEError as error:
        return record("undecryptable", None, error_message=str(error))
    content = {"header": header, "bundle": bundle}
    case = session.get(Case, case_id)
    evidence = ToolEvidence(exchange.name, f"{callback.correlation_id}/{api_call_id}", utcnow())
    if kind == "eligibility":
        try:
            eligibility = fhir.read_eligibility_response(bundle)
        except fhir.FHIRError as error:
            return record("unreadable", content, error_message=str(error))
        result = record("in_force" if eligibility.inforce else (eligibility.outcome or "complete"), content)
        if case is not None:
            apply_eligibility(session, case, eligibility, evidence, exchange.source_label, verified=authenticated)
        return result
    try:
        decision = fhir.read_claim_response(bundle, callback.workflow_id)
    except fhir.FHIRError as error:
        return record("unreadable", content, error_message=str(error))
    result = record(decision.status, content)
    if case is not None:
        apply_preauth(
            session,
            gateway,
            case,
            decision,
            evidence,
            exchange.source_label,
            callback.workflow_id,
            verified=authenticated,
        )
    return result


def record_failed_callback(
    session: Session, exchange: ClaimsExchange, callback: Callback, *, authenticated: bool
) -> None:
    """Keep a delivery whose processing failed, raw, so it can be replayed; it is still receipted."""
    if (
        callback.api_call_id
        and session.execute(select(NHCXMessage.id).where(NHCXMessage.api_call_id == callback.api_call_id)).first()
    ):
        return
    request = _request_for(session, callback.correlation_id)
    _record(
        session,
        exchange=exchange,
        case_id=request.case_id if request is not None else None,
        direction="inbound",
        kind="error" if callback.kind == "error_report" else _KINDS.get(callback.entity_type, "error"),
        path=_callback_path(callback.entity_type),
        header=callback.header,
        outcome="processing_failed",
        content={"body": callback.raw},
        authenticated=authenticated,
        api_call_id=callback.api_call_id,
    )


def _callback_path(entity: str) -> str:
    return {"coverageeligibility": "/v1/coverageeligibility/on_check", "preauth": "/v1/preauth/on_submit"}.get(
        entity, f"/v1/{entity}"
    )


def _request_for(session: Session, correlation_id: str | None) -> NHCXMessage | None:
    if not correlation_id:
        return None
    return session.execute(
        select(NHCXMessage)
        .where(NHCXMessage.correlation_id == correlation_id, NHCXMessage.direction == "outbound")
        .order_by(NHCXMessage.created_at)
        .limit(1)
    ).scalar_one_or_none()


def _error_details(details: Any) -> tuple[str | None, str]:
    # TODO(verify): x-hcx-error_details is documented by name only; we accept an object with code/message or text.
    if isinstance(details, dict):
        return (str(details["code"]) if details.get("code") else None, str(details.get("message") or "no detail"))
    return None, str(details) if details else "no detail"


def _timeline(session: Session, case_id: uuid.UUID, kind: str, title: str, detail: str | None) -> None:
    case = session.get(Case, case_id)
    if case is not None:
        add_timeline(session, case, kind, title, detail)


def _money(amount: Decimal) -> str:
    return str(amount.quantize(Decimal("0.01")))


def apply_eligibility(
    session: Session,
    case: Case,
    answer: fhir.EligibilityDecision,
    evidence: ToolEvidence,
    label: str,
    *,
    verified: bool,
) -> None:
    balance = answer.balance_left
    documents = sorted({code for item in answer.items for code in item.documents})
    value: dict[str, Any] = {
        "inforce": answer.inforce,
        "outcome": answer.outcome,
        "benefit_period": {"start": answer.benefit_period[0], "end": answer.benefit_period[1]},
        "documents": documents,
        "authorization_required": any(item.authorization_required for item in answer.items),
        "disposition": answer.disposition,
        "source_label": label,
        "caller_verified": verified,
    }
    if balance is not None:
        value |= {"amount": _money(balance), "text": format_inr(balance)}
    record_fact(session, case, "coverage_eligibility", value, evidence, supersedes=True)
    if answer.inforce is False:
        title = "Insurer says the policy is not in force"
    elif answer.inforce:
        title = "Insurer confirmed the policy is in force"
    else:
        title = "Insurer answered the eligibility check"
    parts = [f"{format_inr(balance)} of cover left" if balance is not None else None]
    if documents:
        parts.append("Needs " + ", ".join(documents))
    add_timeline(session, case, "nhcx:eligibility", title, " · ".join(p for p in parts if p) or answer.disposition)


def apply_preauth(
    session: Session,
    gateway: ToolGateway,
    case: Case,
    decision: fhir.PreauthDecision,
    evidence: ToolEvidence,
    label: str,
    workflow_id: str | None,
    *,
    verified: bool,
) -> None:
    record_fact(
        session,
        case,
        "preauth_status",
        {
            "status": decision.status,
            "preauth_ref": decision.preauth_ref,
            "case_number": decision.case_number,
            "approved_amount": _money(decision.approved_amount) if decision.approved_amount is not None else None,
            "conditions": list(decision.conditions),
            "disposition": decision.disposition,
            "workflow_id": workflow_id,
            "source_label": label,
            "caller_verified": verified,
        },
        evidence,
        supersedes=True,
    )
    conditions = "; ".join(decision.conditions) or None
    ref = f"Insurer ref {decision.preauth_ref}" if decision.preauth_ref else None
    if decision.status == "acknowledged":
        add_timeline(session, case, "nhcx:preauth_acknowledged", "Insurer received the cashless request", ref)
        return
    if decision.status == "queried":
        case.status = "needs_info"
        add_timeline(
            session,
            case,
            "nhcx:preauth_queried",
            "Insurer has a question about the cashless request",
            conditions or decision.disposition,
        )
        return
    amount = decision.approved_amount
    if amount is None:
        case.status = "needs_review"
        add_timeline(
            session,
            case,
            "nhcx:preauth_approved",
            "Insurer approved the cashless request without stating an amount",
            "Ask the hospital desk for the sanctioned amount.",
        )
        return
    if decision.status == "approved":
        add_timeline(
            session, case, "nhcx:preauth_approved", f"Insurer approved {format_inr(amount)}", conditions or ref
        )
    else:
        add_timeline(
            session, case, "nhcx:preauth_rejected", "Insurer rejected the cashless request", decision.disposition
        )
    from core.orchestrator import money_sos

    money_sos.apply_cover_decision(
        session,
        gateway,
        case,
        money_sos.CoverDecision(
            amount=amount,
            evidence=evidence,
            status=decision.status,
            preauth_ref=decision.preauth_ref,
            conditions=decision.conditions,
            source_label=label,
            caller_verified=verified,
        ),
    )


def latest_fact(session: Session, case_id: uuid.UUID, key: str) -> CaseFact | None:
    """The current fact under `key`: the one no later fact superseded."""
    facts = session.execute(select(CaseFact).where(CaseFact.case_id == case_id, CaseFact.key == key)).scalars()
    return next((fact for fact in facts if "superseded_by" not in fact.value), None)


def messages_view(session: Session, case: Case) -> list[dict[str, Any]]:
    rows = session.execute(
        select(NHCXMessage).where(NHCXMessage.case_id == case.id).order_by(NHCXMessage.created_at)
    ).scalars()
    return [
        {
            "id": row.id,
            "direction": row.direction,
            "kind": row.kind,
            "path": row.path,
            "exchange": row.exchange,
            "api_call_id": row.api_call_id,
            "correlation_id": row.correlation_id,
            "workflow_id": row.workflow_id,
            "protocol_status": row.protocol_status,
            "outcome": row.outcome,
            "error_code": row.error_code,
            "error_message": row.error_message,
            "authenticated": row.authenticated,
            "audit_id": row.audit_id,
            "at": row.created_at,
        }
        for row in rows
    ]
