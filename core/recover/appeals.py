"""Claim appeal assistant (spec §6.13).

1. Read the settlement letter (core.recover.extraction): fields located by the LLM, verified and parsed by Saathi.
2. Fetch the cited clauses and the hospital's records through the gateway (Family Circle scopes apply).
3. Find grounds (core.recover.grounds, config rules).
4. Draft with cited facts (core.recover.drafting); drafts with uncited numbers are rejected.
5. Escalation ladder from config/rules/grievance.yaml with reminders (core.recover.reminders).
6. Nothing is sent without the user's approval.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.clock import utcnow
from core.family.service import actor_label
from core.gateway.audit import append_audit
from core.gateway.gateway import CallContext, ToolGateway
from core.gateway.tools import ToolEvidence
from core.money import format_day, format_inr
from core.orchestrator.common import (
    add_timeline,
    owner_name,
    record_approval,
    record_fact,
    require_family_scopes,
)
from core.orchestrator.playbooks import load_playbooks
from core.recover.drafting import Draft, compose
from core.recover.extraction import ExtractionError, read_letter
from core.recover.grounds import find_grounds
from core.rules import load_rule_file
from db.models import Appeal, ApprovalRequest, Case, CaseFact, CaseOption, User
from integrations.llm.provider import LLMProvider
from integrations.llm.scope import llm_scope

APPEAL_PLAYBOOK = "claim_appeal"
STAGES = ("insurer", "bima_bharosa", "ombudsman")
LETTER_SOURCE = "document:settlement_letter"


class AppealError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@lru_cache
def grievance_rules() -> dict[str, Any]:
    return load_rule_file("grievance")


def stage_rule(stage: str) -> dict[str, Any]:
    rule: dict[str, Any] = grievance_rules()["stages"][stage]
    return rule


def next_stage(stage: str) -> str | None:
    index = STAGES.index(stage)
    return STAGES[index + 1] if index + 1 < len(STAGES) else None


def open_appeal(
    session: Session,
    gateway: ToolGateway,
    llm: LLMProvider,
    *,
    actor: User,
    letter_text: str,
    acting_for_user_id: uuid.UUID | None = None,
) -> Appeal:
    playbook = load_playbooks()[APPEAL_PLAYBOOK]
    owner = actor
    if acting_for_user_id is not None and acting_for_user_id != actor.id:
        found = session.get(User, acting_for_user_id)
        if found is None:
            raise AppealError("That person was not found.", 404)
        owner = found
        require_family_scopes(session, actor, owner, playbook)
    case_id = uuid.uuid4()
    # The LLM spends this case's budget and never sees the family's names or phone numbers.
    budget_key, sensitive = f"case:{case_id}", [owner.name, actor.name, owner.phone, actor.phone]
    try:
        with llm_scope(budget_key, sensitive):
            letter = read_letter(llm, letter_text)
    except ExtractionError as error:
        raise AppealError(str(error), 422) from None

    acting = owner.id != actor.id
    case = Case(
        id=case_id,
        user_id=actor.id,
        acting_for_user_id=owner.id if acting else None,
        playbook=playbook.playbook,
        status="drafting",
        urgency="medium",
        summary="Claim appeal" + (f" for {owner_name(session, actor.id, owner)}" if acting else ""),
    )
    session.add(case)
    session.flush()
    who = actor_label(session, actor.id, owner.id) if acting else "You"
    whose = f"{owner_name(session, actor.id, owner)}'s" if acting else "your"
    add_timeline(session, case, "appeal_started", f"{who} started an appeal against {whose} claim deduction")

    ctx = CallContext(session, actor, case, playbook.allowed_tools)
    policy = gateway.invoke("insurer.get_policy", {}, ctx)
    records = gateway.invoke("provider.get_discharge_records", {}, ctx)
    clauses = {item["ref"]: item["text"] for item in policy.data.get("clauses", [])}
    cited = {ref: clauses.get(ref) for ref in letter.clause_refs}
    notes = records.data.get("notes", []) if records.data.get("found") else []

    now = utcnow()
    insurer_name = str(policy.data.get("insurer") or "the insurer")

    def from_letter(field: str) -> ToolEvidence:
        start, end = letter.spans[field]
        return ToolEvidence(LETTER_SOURCE, f"case:{case.id}/letter#{start}-{end}", now)

    facts: list[CaseFact] = [
        record_fact(session, case, "claim_number", {"text": letter.claim_number}, from_letter("claim_number")),
        record_fact(
            session,
            case,
            "letter_date",
            {"text": format_day(letter.letter_date), "iso": letter.letter_date.isoformat()},
            from_letter("date"),
        ),
        record_fact(
            session,
            case,
            "deducted_amount",
            {
                "amount": str(letter.deducted_amount.quantize(Decimal("0.01"))),
                "text": format_inr(letter.deducted_amount),
            },
            from_letter("deducted_amount"),
        ),
        record_fact(session, case, "reason_text", {"text": letter.reason_text}, from_letter("reason_text")),
        record_fact(session, case, "insurer", {"text": insurer_name}, policy.evidence),
    ]
    for ref, text in cited.items():
        if text:
            evidence = replace(policy.evidence, source_ref=f"{policy.evidence.source_ref}#clause:{ref}")
            facts.append(
                record_fact(session, case, f"clause_{ref.replace('.', '_')}", {"ref": ref, "text": text}, evidence)
            )
    if notes:
        evidence = replace(records.evidence, source_ref=f"{records.evidence.source_ref}#{notes[0]['ref']}")
        facts.append(
            record_fact(session, case, "hospital_record", {"text": notes[0]["text"], "ref": notes[0]["ref"]}, evidence)
        )
    if records.data.get("found"):
        final_bill = Decimal(records.data["final_bill"])
        facts.append(
            record_fact(
                session,
                case,
                "final_bill",
                {"amount": str(final_bill.quantize(Decimal("0.01"))), "text": format_inr(final_bill)},
                records.evidence,
            )
        )

    grounds = find_grounds(letter.reason_text, cited, [note["text"] for note in notes])
    numbered = [
        {"n": n, "id": str(fact.id), "key": fact.key, "value": fact.value} for n, fact in enumerate(facts, start=1)
    ]
    with llm_scope(budget_key, sensitive):
        draft: Draft = compose(
            llm, numbered, {"insurer": insurer_name, "policyholder": owner.name, "grounds": [g.key for g in grounds]}
        )
    appeal = Appeal(
        id=uuid.uuid4(),
        case_id=case.id,
        deducted_amount=letter.deducted_amount.quantize(Decimal("0.01")),
        reason_extracted=letter.reason_text,
        clause_refs=list(letter.clause_refs),
        grounds=[{"key": g.key, "title": g.title, "supported_by": list(g.supported_by)} for g in grounds],
        draft_text=draft.text,
        citations=list(draft.citations),
        drafted_by=draft.drafted_by,
        letter_text=letter_text,
        stage="insurer",
        status="draft",
        next_action_at=now + timedelta(days=int(grievance_rules()["draft_review_reminder_days"])),
    )
    session.add(appeal)
    _stage_option(session, case, "insurer", "Send the appeal to the insurer", ["grievance.submit_insurer_grievance"])
    case.status = "awaiting_approval"
    add_timeline(
        session,
        case,
        "appeal_drafted",
        "Appeal drafted",
        f"{format_inr(letter.deducted_amount)} deducted · clause {', '.join(letter.clause_refs) or '-'} · "
        f"{len(grounds)} ground(s)",
    )
    append_audit(
        session,
        action="appeal.drafted",
        actor_user_id=actor.id,
        on_behalf_of_user_id=case.acting_for_user_id,
        case_id=case.id,
        payload={
            "appeal": appeal.id,
            "grounds": [g.key for g in grounds],
            "drafted_by": draft.drafted_by,
            "rejected_drafts": list(draft.rejected),
        },
    )
    session.flush()
    return appeal


def _stage_option(session: Session, case: Case, stage: str, label: str, writes: list[str]) -> CaseOption:
    option = CaseOption(
        case_id=case.id,
        label=label,
        score=Decimal(0),
        components={
            "key": f"appeal:{stage}",
            "stage": stage,
            "feasible": True,
            "recommended": True,
            "writes": writes,
            "data": {},
        },
        flags=[],
        evidence_refs=[],
    )
    session.add(option)
    session.flush()
    return option


APPROVAL_KIND = "appeal"


def approve_send(
    session: Session, gateway: ToolGateway, *, actor: User, appeal_id: uuid.UUID
) -> ApprovalRequest | Appeal:
    """Filing with the insurer is a write: it needs the approval protocol (plan §5) and returns the approval to
    complete. Later stages only prepare the forum's complaint for the user to submit, so they are sent at once."""
    appeal, case, option = _sendable(session, actor, appeal_id)
    if appeal.stage != "insurer":
        return _send(session, gateway, actor, appeal, case, option, None, {})
    facts = {f.key: f.value for f in session.execute(select(CaseFact).where(CaseFact.case_id == case.id)).scalars()}
    playbook = load_playbooks()[case.playbook]
    writes = [
        approvals.PlannedWrite(
            "grievance.submit_insurer_grievance",
            {
                "claim_number": facts["claim_number"]["text"],
                "insurer": facts["insurer"]["text"],
                "disputed_amount": str(appeal.deducted_amount),
                "letter": rendered(appeal),
            },
            f"{appeal.id}:insurer",
        )
    ]
    tools = {name: spec for name in playbook.actions if (spec := gateway.spec(name))}
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else None
    return approvals.prepare(
        session,
        tools,
        actor=actor,
        case=case,
        kind=APPROVAL_KIND,
        writes=writes,
        option=option,
        target_id=appeal.id,
        for_whom=owner.name.split()[0] if owner else None,
    )


def execute_approval(
    session: Session, gateway: ToolGateway, request: ApprovalRequest, tokens: dict[uuid.UUID, str]
) -> dict[str, Any]:
    actor = session.get(User, request.actor_user_id)
    if actor is None or request.target_id is None:
        raise AppealError("This approval's appeal no longer exists.", 409)
    appeal, case, option = _sendable(session, actor, request.target_id)
    sent = _send(session, gateway, actor, appeal, case, option, request, tokens)
    return appeal_view(session, sent)


def _sendable(session: Session, actor: User, appeal_id: uuid.UUID) -> tuple[Appeal, Case, CaseOption]:
    appeal = session.get(Appeal, appeal_id)
    case = session.get(Case, appeal.case_id) if appeal else None
    if appeal is None or case is None or case.user_id != actor.id:
        raise AppealError("Only the person who started this appeal can send it.", 404)
    if appeal.status not in ("draft", "escalation_due"):
        raise AppealError(f"This appeal is {appeal.status}; there is nothing to send.", 409)
    option = (
        session.execute(select(CaseOption).where(CaseOption.case_id == case.id).order_by(CaseOption.created_at.desc()))
        .scalars()
        .first()
    )
    if option is None or option.components.get("stage") != appeal.stage:
        raise AppealError("Nothing is ready to send at this stage.", 409)
    return appeal, case, option


def _send(
    session: Session,
    gateway: ToolGateway,
    actor: User,
    appeal: Appeal,
    case: Case,
    option: CaseOption,
    request: ApprovalRequest | None,
    tokens: dict[uuid.UUID, str],
) -> Appeal:
    playbook = load_playbooks()[case.playbook]
    method = "biometric" if request is not None else "tap"
    approval = record_approval(session, case, option, actor, method)
    ctx = CallContext(session, actor, case, playbook.allowed_tools, approval=approval)
    rule = stage_rule(appeal.stage)
    if request is not None:
        (intent,) = approvals.intents_of(session, request)
        sent = approvals.invoke_intent(gateway, ctx, intent, tokens)
        appeal.grievance_ref = sent.data["reference"]
        approvals.mark_executed(session, request, [sent])
        detail = f"Sent to the insurer's Grievance Redressal Officer · ref {appeal.grievance_ref}"
    else:
        where = gateway.invoke("grievance.get_escalation_options", {"stage": appeal.stage}, ctx)
        detail = f"Ready to file on {where.data['portal']}: Saathi prepared the complaint; you submit it there."
    now = utcnow()
    appeal.status = "sent"
    appeal.next_action_at = now + timedelta(days=int(rule["wait_days"]))
    case.status = f"appeal_sent:{appeal.stage}"
    add_timeline(
        session,
        case,
        f"appeal_sent:{appeal.stage}",
        f"Appeal sent: {rule['title']}",
        f"{detail} · reply expected by {format_day(appeal.next_action_at.date())}",
    )
    append_audit(
        session,
        action="appeal.sent",
        actor_user_id=actor.id,
        on_behalf_of_user_id=case.acting_for_user_id,
        case_id=case.id,
        payload={
            "appeal": appeal.id,
            "stage": appeal.stage,
            "method": method,
            "approval": request.id if request else None,
        },
    )
    session.flush()
    return appeal


def escalate_if_due(session: Session, appeal: Appeal, now: Any) -> bool:
    """Called by the reminder job when an insurer or forum has not replied in time."""
    if appeal.status != "sent" or appeal.next_action_at is None or appeal.next_action_at > now:
        return False
    following = next_stage(appeal.stage)
    if following is None:
        return False
    case = session.get(Case, appeal.case_id)
    assert case is not None
    appeal.stage, appeal.status = following, "escalation_due"
    title = stage_rule(following)["title"]
    _stage_option(session, case, following, f"Escalate to {title}", [])
    add_timeline(session, case, "escalation_due", f"No resolution in time: escalate to {title}")
    append_audit(
        session, action="appeal.escalation_due", case_id=case.id, payload={"appeal": appeal.id, "stage": following}
    )
    return True


def rendered(appeal: Appeal) -> str:
    return Draft(appeal.draft_text or "", tuple(appeal.citations), appeal.drafted_by or "").rendered()


def appeal_view(session: Session, appeal: Appeal) -> dict[str, Any]:
    case = session.get(Case, appeal.case_id)
    facts = session.execute(select(CaseFact).where(CaseFact.case_id == appeal.case_id)).scalars().all()
    return {
        "id": appeal.id,
        "case_id": appeal.case_id,
        "status": appeal.status,
        "stage": appeal.stage,
        "stage_title": stage_rule(appeal.stage)["title"],
        "deducted_amount": str(appeal.deducted_amount),
        "reason": appeal.reason_extracted,
        "clause_refs": appeal.clause_refs,
        "grounds": appeal.grounds,
        "draft": appeal.draft_text,
        "draft_rendered": rendered(appeal),
        "citations": appeal.citations,
        "drafted_by": appeal.drafted_by,
        "grievance_ref": appeal.grievance_ref,
        "next_action_at": appeal.next_action_at,
        "acting_for_user_id": case.acting_for_user_id if case else None,
        "facts": [
            {
                "id": f.id,
                "key": f.key,
                "value": f.value,
                "source": f.source,
                "source_ref": f.source_ref,
                "observed_at": f.observed_at,
            }
            for f in facts
        ],
    }
