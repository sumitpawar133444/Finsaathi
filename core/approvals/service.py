"""The approval protocol (plan §5), from intent to the token the gateway consumes.

1. prepare: the writes an approved option would make become action intents with canonical hashes; the request
   carries the read-back (built by code, amounts formatted by code) and the amounts the user must say.
2. Loans: the Key Fact Statement must be acknowledged first (§5 rule 7).
3. confirm_spoken: the transcript is checked by core.approvals.spoken, never by a model; transcript (encrypted) and
   its hash, and the audio's hash, are stored.
4. begin_signature / complete_signature: a fresh challenge, signed over the bundle hash by the required approver's
   registered device key (biometric) or passkey; verified against the stored public key.
5. Tokens: one per intent, random, single-use, valid 120 seconds, stored only as a hash.
6. consume_token: the gateway's check on every write, binding the token to this exact intent, case, caller,
   arguments and idempotency key.

Money from the case owner's own account needs the owner's own approval on their device; a Family Circle member can
approve claims within their scope but never that. Voice alone is never enough: every approval needs the signature.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import replace as dc_replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.approvals import devices
from core.approvals.intents import bundle_hash, canonical, intent_hash, intent_record, rules, signing_payload
from core.approvals.spoken import SpokenCheck, check_confirmation
from core.clock import utcnow
from core.family.service import scopes_for
from core.gateway.audit import append_audit
from core.gateway.gateway import CallContext, GatewayDenied, ToolGateway
from core.gateway.tools import IntentTerms, ToolResult, ToolSpec
from core.money import format_inr
from core.security.canonical import sha256_hex
from db.models import (
    ActionIntent,
    ApprovalChallenge,
    ApprovalDevice,
    ApprovalRequest,
    ApprovalToken,
    Case,
    CaseOption,
    User,
)

PENDING = ("awaiting_kfs", "awaiting_spoken", "awaiting_signature")
PHRASE_HINT = "Say 'haan, approve' and the amount"


class ApprovalError(Exception):
    def __init__(self, message: str, status: int = 400, code: str = "approval_error") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


class TokenRefused(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PlannedWrite:
    tool: str
    args: Mapping[str, Any]
    idempotency_key: str


def _ttl(name: str) -> timedelta:
    return timedelta(seconds=int(rules()[name]))


def _describe(terms: IntentTerms) -> str:
    amount = format_inr(terms.amount) if terms.amount is not None else ""
    ref = f" (ref {terms.account_or_policy_ref})" if terms.account_or_policy_ref else ""
    return {
        "file_claim": f"send a cashless claim of {amount} to the insurer for {terms.counterparty}",
        "submit_preauth": f"send the cashless pre-authorisation of {amount} for {terms.counterparty}",
        "accept_loan": f"take a loan of {amount}, paid to the {terms.counterparty}{ref}",
        "send_payment_link": f"create a payment link of {amount} to the {terms.counterparty}",
        "pay_from_owner_account": f"pay {amount} to the {terms.counterparty} from the owner's own account",
        "raise_dispute": f"raise a dispute for {amount} with {terms.counterparty}{ref}",
        "file_grievance": f"file a grievance with {terms.counterparty} over {amount}{ref}",
        "block_channels": f"block UPI and cards on account {terms.account_or_policy_ref} at {terms.counterparty}",
    }[terms.action]


def _read_back(terms: list[IntentTerms], for_whom: str | None, amounts: list[Decimal]) -> str:
    steps = [_describe(t) for t in terms]
    joined = steps[0] if len(steps) == 1 else ", ".join(steps[:-1]) + f", and {steps[-1]}"
    who = f" for {for_whom}" if for_whom else ""
    if amounts:
        said = " and ".join(format_inr(a) for a in amounts)
        return f"To confirm{who}: {joined}. {PHRASE_HINT}{'s' if len(amounts) > 1 else ''}: {said}."
    return f"To confirm{who}: {joined}. Say 'haan, approve'."


def prepare(
    session: Session,
    tools: Mapping[str, ToolSpec],
    *,
    actor: User,
    case: Case,
    kind: str,
    writes: list[PlannedWrite],
    option: CaseOption | None = None,
    target_id: uuid.UUID | None = None,
    for_whom: str | None = None,
    kfs: dict[str, Any] | None = None,
) -> ApprovalRequest:
    """An approval request for exactly these writes. Earlier pending approvals on the case are cancelled."""
    if not writes:
        raise ApprovalError("There is nothing to approve.", 409)
    now = utcnow()
    specs: list[tuple[ToolSpec, dict[str, Any], IntentTerms]] = []
    for write in writes:
        spec = tools.get(write.tool)
        if spec is None or spec.kind != "write" or spec.intent is None:
            raise ApprovalError(f"{write.tool} is not a write tool the gateway knows.", 500)
        parsed = spec.input_model.model_validate(dict(write.args))
        specs.append((spec, parsed.model_dump(mode="json"), spec.intent(parsed)))
    owner_id = case.acting_for_user_id or case.user_id
    _require_scopes(session, actor, case, [spec for spec, _, _ in specs])
    approver = owner_id if any(spec.moves_owner_money for spec, _, _ in specs) else actor.id
    for stale in session.execute(
        select(ApprovalRequest).where(ApprovalRequest.case_id == case.id, ApprovalRequest.status.in_(PENDING))
    ).scalars():
        stale.status = "cancelled"
    request = ApprovalRequest(
        id=uuid.uuid4(),
        case_id=case.id,
        option_id=option.id if option else None,
        kind=kind,
        target_id=target_id,
        actor_user_id=actor.id,
        required_approver_user_id=approver,
        bundle_hash="",
        status="awaiting_kfs" if kfs else "awaiting_spoken",
        read_back="",
        amounts=[],
        kfs=kfs,
        spoken_attempts=0,
        expires_at=now + _ttl("request_ttl_seconds"),
    )
    session.add(request)
    session.flush()
    hashes: list[str] = []
    for position, ((spec, args, terms), write) in enumerate(zip(specs, writes, strict=True)):
        nonce = secrets.token_hex(16)
        record = intent_record(case.id, terms, case.acting_for_user_id, now, nonce)
        digest = intent_hash(record)
        hashes.append(digest)
        session.add(
            ActionIntent(
                id=uuid.uuid4(),
                request_id=request.id,
                case_id=case.id,
                position=position,
                tool=spec.name,
                action=terms.action,
                amount=terms.amount,
                counterparty=terms.counterparty,
                account_or_policy_ref=terms.account_or_policy_ref,
                acting_for_user_id=case.acting_for_user_id,
                nonce=nonce,
                intent_created_at=now,
                args=args,
                idempotency_key=write.idempotency_key,
                canonical=canonical(record),
                intent_hash=digest,
            )
        )
    amounts = sorted({t.amount.quantize(Decimal("0.01")) for _, _, t in specs if t.amount is not None})
    request.amounts = [str(a) for a in amounts]
    request.bundle_hash = bundle_hash(request.id, hashes)
    request.read_back = _read_back([t for _, _, t in specs], for_whom, amounts)
    session.flush()
    append_audit(
        session,
        action="approval.prepared",
        actor_user_id=actor.id,
        on_behalf_of_user_id=case.acting_for_user_id,
        case_id=case.id,
        payload={
            "request": request.id,
            "kind": kind,
            "bundle_hash": request.bundle_hash,
            "intents": hashes,
            "required_approver": approver,
        },
    )
    return request


def _require_scopes(session: Session, actor: User, case: Case, specs: list[ToolSpec]) -> None:
    """A member acting for the owner is refused before any confirmation if they lack a write's scope (the gateway
    checks again at the write). Moving the owner's money is not a member's to approve at all: that approval goes to
    the owner instead (`required_approver_user_id`)."""
    owner_id = case.acting_for_user_id
    if owner_id is None or owner_id == actor.id:
        return
    held = scopes_for(session, actor.id, owner_id)
    for spec in specs:
        if spec.subject != "owner" or spec.moves_owner_money or spec.family_scope in held:
            continue
        entry: dict[str, Any] = {
            "action": "gateway.deny",
            "actor_user_id": actor.id,
            "on_behalf_of_user_id": owner_id,
            "tool": spec.name,
            "case_id": case.id,
            "payload": {"code": "family_scope", "reason": "approval prepared without the scope"},
        }
        append_audit(session, **entry)
        raise GatewayDenied(
            "family_scope", f"You need the '{spec.family_scope}' permission from the owner to use {spec.name}.", entry
        )


def intents_of(session: Session, request: ApprovalRequest) -> list[ActionIntent]:
    return list(
        session.execute(
            select(ActionIntent).where(ActionIntent.request_id == request.id).order_by(ActionIntent.position)
        ).scalars()
    )


def _live(request: ApprovalRequest, user: User, *, allowed: tuple[str, ...]) -> None:
    if user.id != request.required_approver_user_id:
        raise ApprovalError(
            "This approval must come from the account owner, on their own device."
            if request.required_approver_user_id != request.actor_user_id
            else "Only the person who asked for this can approve it.",
            403,
            "approver_mismatch",
        )
    if request.status in PENDING and request.expires_at <= utcnow():
        request.status = "expired"
    if request.status not in allowed:
        raise ApprovalError(f"This approval is {request.status.replace('_', ' ')}.", 409, "approval_state")


def acknowledge_kfs(session: Session, request: ApprovalRequest, user: User) -> ApprovalRequest:
    _live(request, user, allowed=("awaiting_kfs",))
    request.kfs_acknowledged_at = utcnow()
    request.status = "awaiting_spoken"
    append_audit(
        session,
        action="approval.kfs_acknowledged",
        actor_user_id=user.id,
        case_id=request.case_id,
        payload={"request": request.id, "kfs": request.kfs},
    )
    return request


def confirm_spoken(
    session: Session,
    request: ApprovalRequest,
    user: User,
    transcript: str,
    *,
    audio_sha256: str | None = None,
    source: str = "client",
) -> SpokenCheck:
    if request.status == "awaiting_kfs" and user.id == request.required_approver_user_id:
        raise ApprovalError("Read and accept the Key Fact Statement first.", 409, "kfs_required")
    _live(request, user, allowed=("awaiting_spoken",))
    result = check_confirmation(transcript, [Decimal(a) for a in request.amounts])
    now = utcnow()
    request.spoken_attempts += 1
    request.transcript = transcript[:2000]
    request.transcript_sha256 = sha256_hex(transcript)
    request.audio_sha256 = audio_sha256
    request.spoken_source = source
    if result.ok:
        request.status, request.spoken_at = "awaiting_signature", now
    elif request.spoken_attempts >= int(rules()["max_spoken_attempts"]):
        request.status = "cancelled"
    append_audit(
        session,
        action="approval.spoken",
        actor_user_id=user.id,
        case_id=request.case_id,
        payload={
            "request": request.id,
            "ok": result.ok,
            "reason": result.reason,
            "heard": [str(a) for a in result.heard],
            "transcript_sha256": request.transcript_sha256,
            "audio_sha256": audio_sha256,
            "source": source,
            "attempt": request.spoken_attempts,
        },
    )
    return result


def _device(session: Session, user: User, device_id: uuid.UUID) -> ApprovalDevice:
    device = session.get(ApprovalDevice, device_id)
    if device is None or device.user_id != user.id or device.status != "active":
        raise ApprovalError("That device is not registered to you for approvals.", 403, "device_mismatch")
    return device


def begin_signature(session: Session, request: ApprovalRequest, user: User, device_id: uuid.UUID) -> dict[str, Any]:
    _live(request, user, allowed=("awaiting_signature",))
    device = _device(session, user, device_id)
    row = ApprovalChallenge(
        id=uuid.uuid4(),
        user_id=user.id,
        purpose="sign",
        request_id=request.id,
        device_id=device.id,
        platform=device.platform,
        challenge=base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("="),
        expires_at=utcnow() + _ttl("challenge_ttl_seconds"),
    )
    session.add(row)
    session.flush()
    payload = signing_payload(request.bundle_hash, row.challenge)
    return {
        "challenge": row.challenge,
        "bundle_hash": request.bundle_hash,
        "payload": base64.b64encode(payload).decode(),
        "webauthn": devices.sign_options(device, payload),
        "expires_at": row.expires_at,
    }


def complete_signature(
    session: Session,
    request: ApprovalRequest,
    user: User,
    *,
    challenge: str,
    device_id: uuid.UUID,
    signature: str | None = None,
    credential: dict[str, Any] | None = None,
) -> dict[uuid.UUID, str]:
    """Verify the signature and issue one single-use token per intent. Raw tokens are returned, never stored."""
    _live(request, user, allowed=("awaiting_signature",))
    device = _device(session, user, device_id)
    try:
        row = devices.take_challenge(session, user, challenge, "sign")
    except devices.DeviceError as error:
        raise ApprovalError(str(error), error.status, "challenge") from None
    if row.request_id != request.id or row.device_id != device.id:
        raise ApprovalError("This challenge belongs to another approval or device.", 400, "challenge")
    try:
        raw = devices.verify(
            device, signing_payload(request.bundle_hash, challenge), signature=signature, credential=credential
        )
    except devices.DeviceError as error:
        raise ApprovalError(str(error), error.status, "signature") from None
    now = utcnow()
    device.last_used_at = now
    request.status, request.device_id, request.signed_by_user_id, request.signed_at = (
        "approved",
        device.id,
        user.id,
        now,
    )
    request.signature_sha256 = hashlib.sha256(raw).hexdigest()
    tokens: dict[uuid.UUID, str] = {}
    issued: list[uuid.UUID] = []
    for intent in intents_of(session, request):
        token = secrets.token_urlsafe(32)
        row_id = uuid.uuid4()
        session.add(
            ApprovalToken(
                id=row_id,
                intent_id=intent.id,
                intent_hash=intent.intent_hash,
                token_hash=sha256_hex(token),
                expires_at=now + _ttl("token_ttl_seconds"),
            )
        )
        tokens[intent.id] = token
        issued.append(row_id)
    session.flush()
    append_audit(
        session,
        action="approval.signed",
        actor_user_id=user.id,
        case_id=request.case_id,
        payload={
            "request": request.id,
            "bundle_hash": request.bundle_hash,
            "intents": [i.intent_hash for i in intents_of(session, request)],
            "device_id": device.id,
            "platform": device.platform,
            "signature_sha256": request.signature_sha256,
            "transcript_sha256": request.transcript_sha256,
            "audio_sha256": request.audio_sha256,
            "tokens": issued,
        },
    )
    return tokens


def invoke_intent(
    gateway: ToolGateway, ctx: CallContext, intent: ActionIntent, tokens: Mapping[uuid.UUID, str]
) -> ToolResult:
    """Run one approved write exactly as approved: its stored arguments, its idempotency key, its own token."""
    return gateway.invoke(
        intent.tool,
        intent.args,
        dc_replace(ctx, idempotency_key=intent.idempotency_key, approval_token=tokens.get(intent.id)),
    )


def mark_executed(session: Session, request: ApprovalRequest, results: list[ToolResult]) -> None:
    request.status, request.executed_at = "executed", utcnow()
    append_audit(
        session,
        action="approval.executed",
        actor_user_id=request.actor_user_id,
        case_id=request.case_id,
        payload={
            "request": request.id,
            "actions": [r.action_id for r in results],
            "refs": [r.evidence.source_ref for r in results],
        },
    )


# --- the gateway's check ----------------------------------------------------------------------------------------


def consume_token(
    session: Session,
    raw: str,
    *,
    spec: ToolSpec,
    args: Any,
    case: Case,
    actor: User,
    idempotency_key: str,
    now: datetime,
) -> ApprovalToken:
    """The token, consumed, if it authorises exactly this write; TokenRefused otherwise."""
    token = session.execute(
        select(ApprovalToken).where(ApprovalToken.token_hash == sha256_hex(raw))
    ).scalar_one_or_none()
    if token is None:
        raise TokenRefused("approval_token_invalid", "This approval token is not valid.")
    if token.used_at is not None:
        raise TokenRefused("approval_token_used", "This approval token was already used. Approve again.")
    if token.expires_at <= now:
        raise TokenRefused("approval_token_expired", "This approval token has expired. Approve again.")
    intent = session.get(ActionIntent, token.intent_id)
    request = session.get(ApprovalRequest, intent.request_id) if intent else None
    if intent is None or request is None or request.status not in ("approved", "executed"):
        raise TokenRefused("approval_mismatch", "This token does not come from a completed approval.")
    if intent.case_id != case.id or request.actor_user_id != actor.id:
        raise TokenRefused("approval_mismatch", "This approval belongs to another case or person.")
    if intent.tool != spec.name or intent.idempotency_key != idempotency_key:
        raise TokenRefused("approval_intent_mismatch", f"This approval was for a different action, not {spec.name}.")
    if args.model_dump(mode="json") != intent.args:
        raise TokenRefused("approval_intent_mismatch", "The request differs from what was approved.")
    assert spec.intent is not None
    record = intent_record(case.id, spec.intent(args), case.acting_for_user_id, intent.intent_created_at, intent.nonce)
    if intent_hash(record) != intent.intent_hash or token.intent_hash != intent.intent_hash:
        raise TokenRefused("approval_intent_mismatch", "The request does not match the approved intent.")
    if spec.moves_owner_money and request.signed_by_user_id != (case.acting_for_user_id or case.user_id):
        raise TokenRefused("approval_mismatch", "Money from the owner's account needs the owner's own approval.")
    claimed = session.execute(
        update(ApprovalToken)
        .where(ApprovalToken.id == token.id, ApprovalToken.used_at.is_(None))
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:  # type: ignore[attr-defined]
        raise TokenRefused("approval_token_used", "This approval token was already used. Approve again.")
    session.refresh(token)
    return token


def view(session: Session, request: ApprovalRequest) -> dict[str, Any]:
    intents = intents_of(session, request)
    return {
        "id": request.id,
        "case_id": request.case_id,
        "kind": request.kind,
        "status": request.status,
        "read_back": request.read_back,
        "amounts": request.amounts,
        "needs_kfs": request.kfs is not None,
        "kfs": request.kfs,
        "kfs_acknowledged": request.kfs_acknowledged_at is not None,
        "required_approver_user_id": request.required_approver_user_id,
        "actor_user_id": request.actor_user_id,
        "spoken_attempts": request.spoken_attempts,
        "max_spoken_attempts": int(rules()["max_spoken_attempts"]),
        "bundle_hash": request.bundle_hash,
        "expires_at": request.expires_at,
        "intents": [
            {
                "id": i.id,
                "tool": i.tool,
                "action": i.action,
                "amount": str(i.amount) if i.amount is not None else None,
                "counterparty": i.counterparty,
                "account_or_policy_ref": i.account_or_policy_ref,
                "intent_hash": i.intent_hash,
            }
            for i in intents
        ],
    }


def pending_spoken_for(session: Session, user_id: uuid.UUID) -> ApprovalRequest | None:
    """The newest approval waiting for this user's spoken confirmation (the voice gateway routes speech to it)."""
    found = session.execute(
        select(ApprovalRequest)
        .where(ApprovalRequest.required_approver_user_id == user_id, ApprovalRequest.status == "awaiting_spoken")
        .order_by(ApprovalRequest.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return found if found is not None and found.expires_at > utcnow() else None
