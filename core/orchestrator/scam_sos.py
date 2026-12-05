"""Scam SOS (spec §6.6): one tap that
1. asks each bank with a blocking API to block UPI and cards, and shows the bank's own steps for the rest;
2. points to the 1930 helpline and pre-fills a report summary for cybercrime.gov.in;
3. drafts a bank dispute with the transaction references (every figure cited, checked like appeal drafts);
4. opens a case with a timeline.

Honesty rule: Saathi says a channel is blocked only when the partner returned status "blocked" with its own
reference. Anything else (no API, pending, an error) is reported as not blocked, with the steps to do it now.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.clock import IST, utcnow
from core.gateway.audit import append_audit
from core.gateway.gateway import CallContext, GatewayDenied, ToolGateway
from core.gateway.tools import ToolEvidence
from core.money import format_day, format_inr
from core.orchestrator.common import add_timeline, record_approval, record_fact
from core.orchestrator.money_sos import case_view
from core.orchestrator.playbooks import load_playbooks
from core.recover.drafting import CITATION, Draft, check_draft
from core.signals.context import load_finance
from core.signals.fraud import (
    CollectRequest,
    FraudScan,
    Payment,
    clock_text,
    fraud_config,
    fraud_rules,
    scan,
    total_of,
)
from db.models import Account, ApprovalRequest, Case, CaseFact, CaseOption, FISnapshot, User

FRAUD_PLAYBOOK = "fraud_sos"
APPROVAL_KIND = "scam_sos"
CHANNELS = ("upi", "card")
CHANNEL_LABELS = {"upi": "UPI", "card": "Debit card"}


class ScamSosError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


# --- scanning -------------------------------------------------------------------------------------------------


def _evidence(result_evidence: ToolEvidence, ref: str) -> dict[str, Any]:
    return {
        "source": result_evidence.source,
        "source_ref": f"{result_evidence.source_ref}#{ref}",
        "observed_at": result_evidence.observed_at.isoformat(),
    }


def fetch_activity(
    session: Session, gateway: ToolGateway, user: User, now: datetime, *, initiated_by: str = "user"
) -> tuple[list[Payment], list[CollectRequest]]:
    playbook = load_playbooks()[FRAUD_PLAYBOOK]
    ctx = CallContext(session, user, None, frozenset(playbook.context), initiated_by=initiated_by)
    since = (now.astimezone(IST) - timedelta(days=fraud_rules().lookback_days)).date()
    orders = gateway.invoke("paytm.fetch_order_list", {"since": since.isoformat()}, ctx)
    requests = gateway.invoke("paytm.fetch_collect_requests", {}, ctx)
    payments = [
        Payment(
            txn_ref=order["txn_ref"],
            amount=Decimal(order["amount"]),
            payee=order.get("payee") or "",
            at=datetime.fromisoformat(order["txn_at"]) if order.get("txn_at") else None,
            status=order.get("status", ""),
            from_account=order.get("from_account"),
            evidence=_evidence(orders.evidence, order["txn_ref"]),
        )
        for order in orders.data["orders"]
    ]
    collect = [
        CollectRequest(
            request_ref=item["request_ref"],
            amount=Decimal(item["amount"]),
            from_handle=item["from_handle"],
            at=datetime.fromisoformat(item["at"]),
            note=item.get("note"),
            status=item.get("status", "pending"),
            evidence=_evidence(requests.evidence, item["request_ref"]),
        )
        for item in requests.data["requests"]
    ]
    return payments, collect


def scan_user(
    session: Session, gateway: ToolGateway, user: User, now: datetime | None = None, *, initiated_by: str = "user"
) -> FraudScan:
    moment = now or utcnow()
    payments, requests = fetch_activity(session, gateway, user, moment, initiated_by=initiated_by)
    return scan(payments, requests, load_finance(session, user.id, "fraud_shield"), moment)


def payment_view(payment: Payment) -> dict[str, Any]:
    return {
        "txn_ref": payment.txn_ref,
        "amount": str(payment.amount),
        "payee": payment.payee,
        "at": payment.at.isoformat() if payment.at else None,
        "from_account": payment.from_account,
        "evidence": payment.evidence,
    }


def scan_view(result: FraudScan) -> dict[str, Any]:
    return {
        "payments": [
            {**payment_view(f.payment), "flags": [{"code": x.code, "text": x.text} for x in f.flags]}
            for f in result.payments
        ],
        "collect_requests": [
            {
                "request_ref": f.request.request_ref,
                "amount": str(f.request.amount),
                "from_handle": f.request.from_handle,
                "note": f.request.note,
                "at": f.request.at.isoformat(),
                "evidence": f.request.evidence,
                "flags": [{"code": x.code, "text": x.text} for x in f.flags],
            }
            for f in result.requests
        ],
        "flagged_total": str(result.flagged_total),
        "baseline": {
            "percentile_amount": None
            if result.baseline.percentile_amount is None
            else str(result.baseline.percentile_amount),
            "payments": result.baseline.payments,
            "window": [day.isoformat() for day in result.baseline.window],
            "source": "linked bank data (UPI debits)",
        },
    }


# --- blocking -------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BlockTarget:
    account: Account
    fip_id: str


def block_targets(session: Session, user: User) -> list[BlockTarget]:
    """One target per bank account, however many consents fetched a copy of it."""
    targets = []
    seen: set[tuple[str, str]] = set()
    for account in session.execute(
        select(Account).where(Account.user_id == user.id).order_by(Account.masked_number)
    ).scalars():
        snapshot_id = account.source_ref.removeprefix("fi_snapshot:")
        try:
            snapshot = session.get(FISnapshot, uuid.UUID(snapshot_id))
        except ValueError:
            snapshot = None
        if snapshot is not None and (snapshot.fip_id, account.masked_number) not in seen:
            seen.add((snapshot.fip_id, account.masked_number))
            targets.append(BlockTarget(account, snapshot.fip_id))
    return targets


def manual_steps(fip_id: str, masked: str) -> list[str]:
    steps = fraud_config()["manual_block_steps"]
    texts = steps["by_fip"].get(fip_id) or steps["default"]
    return [text.format(masked=masked) for text in texts]


def block_outcome(fip_name: str, masked: str, fip_id: str, result: dict[str, Any] | None) -> dict[str, Any]:
    """What Saathi may say about one channel on one account. "blocked" needs the partner's status and reference."""
    channel = (result or {}).get("channel", "upi")
    label = CHANNEL_LABELS.get(channel, channel)
    status, reference = (result or {}).get("status"), (result or {}).get("reference")
    if status == "blocked" and reference:
        return {
            "channel": channel,
            "state": "blocked",
            "text": f"{label} blocked on {masked}: confirmed by {fip_name}, reference {reference}",
            "reference": reference,
            "steps": [],
        }
    if status in ("pending", "accepted"):
        return {
            "channel": channel,
            "state": "requested",
            "text": f"{label}: block requested on {masked}, but {fip_name} has not confirmed it. Do these steps too.",
            "reference": reference,
            "steps": manual_steps(fip_id, masked),
        }
    return {
        "channel": channel,
        "state": "not_blocked",
        "text": f"{label} on {masked} is NOT blocked: Saathi cannot block it for you. Do these steps now.",
        "reference": None,
        "steps": manual_steps(fip_id, masked),
    }


# --- the SOS --------------------------------------------------------------------------------------------------


def _payment_fact(payment: Payment) -> dict[str, Any]:
    at = payment.at.astimezone(IST) if payment.at else None
    return {
        "amount": str(payment.amount),
        "text": format_inr(payment.amount),
        "txn_ref": payment.txn_ref,
        "payee": payment.payee,
        "from_account": payment.from_account,
        "at": at.isoformat() if at else None,
        "date_text": format_day(at.date()) if at else None,
        "time_text": clock_text(at) if at else None,
    }


def _evidence_of(item: dict[str, Any]) -> ToolEvidence:
    return ToolEvidence(item["source"], item["source_ref"], datetime.fromisoformat(item["observed_at"]))


def raise_scam_sos(
    session: Session,
    gateway: ToolGateway,
    *,
    actor: User,
    txn_refs: Iterable[str] | None = None,
    now: datetime | None = None,
) -> tuple[Case, ApprovalRequest | None]:
    """Open the case with its facts and prepare the approval of the blocks (plan §5). With no account to block
    there is nothing to approve: the report steps are added at once and no approval is returned."""
    moment = now or utcnow()
    playbook = load_playbooks()[FRAUD_PLAYBOOK]
    result = scan_user(session, gateway, actor, moment)
    wanted = set(txn_refs) if txn_refs is not None else None
    payments = [f.payment for f in result.payments if wanted is None or f.payment.txn_ref in wanted]
    if wanted and len(payments) != len(wanted):
        raise ScamSosError("Some of those payments are not among the recent suspicious ones.", 422)

    case = Case(user_id=actor.id, playbook=FRAUD_PLAYBOOK, status="open", urgency="high", summary="Scam SOS")
    session.add(case)
    session.flush()
    add_timeline(session, case, "scam_sos_raised", "Scam SOS raised", f"{len(payments)} suspicious payment(s)")
    for n, payment in enumerate(payments, 1):
        record_fact(session, case, f"payment_{n}", _payment_fact(payment), _evidence_of(payment.evidence))
    if payments:
        total = total_of(payments)
        record_fact(
            session,
            case,
            "total_reported",
            {"amount": str(total), "text": format_inr(total), "count": len(payments)},
            ToolEvidence("core.signals.fraud", "sum of the reported payments", moment),
        )
    for n, flagged in enumerate(result.requests, 1):
        request = flagged.request
        record_fact(
            session,
            case,
            f"collect_{n}",
            {
                "amount": str(request.amount),
                "text": format_inr(request.amount),
                "from_handle": request.from_handle,
                "note": request.note,
                "time_text": clock_text(request.at),
            },
            _evidence_of(request.evidence),
        )
    config = fraud_config()
    record_fact(
        session,
        case,
        "helpline",
        {"number": config["helpline"]["number"], "name": config["helpline"]["name"], "portal": config["report_portal"]},
        ToolEvidence("config/rules/fraud.yaml", "helpline", moment),
    )

    option = CaseOption(
        id=uuid.uuid4(),
        case_id=case.id,
        label="Block and report",
        score=Decimal("100"),
        components={
            "key": "block_and_report",
            "summary": "Block UPI and cards where a bank allows it, report to 1930 and dispute with the bank.",
            "feasible": True,
            "recommended": True,
            "writes": list(playbook.actions),
            "scores": {},
            "metrics": {},
            "guardrails": [],
            "data": {},
        },
        flags=[],
        evidence_refs=[],
    )
    session.add(option)
    session.flush()
    targets = block_targets(session, actor)
    if not targets:
        _finish(session, case, actor, payments=bool(payments), all_blocked=False)
        return case, None
    writes = [
        approvals.PlannedWrite(
            "bank.block_channels",
            {"fip_id": target.fip_id, "masked_number": target.account.masked_number, "channels": list(CHANNELS)},
            f"{case.id}:block:{target.account.id}",
        )
        for target in targets
    ]
    tools = {name: spec for name in playbook.actions if (spec := gateway.spec(name))}
    approval = approvals.prepare(
        session, tools, actor=actor, case=case, kind=APPROVAL_KIND, writes=writes, option=option
    )
    case.status = "awaiting_approval"
    session.flush()
    return case, approval


def execute_approval(
    session: Session, gateway: ToolGateway, request: ApprovalRequest, tokens: dict[uuid.UUID, str]
) -> dict[str, Any]:
    """Ask each bank to block, with the signed approval's tokens; report honestly what each bank confirmed."""
    case = session.get(Case, request.case_id)
    actor = session.get(User, request.actor_user_id)
    option = session.get(CaseOption, request.option_id) if request.option_id else None
    if case is None or actor is None or option is None:
        raise ScamSosError("This approval's case no longer exists.", 409)
    moment = utcnow()
    playbook = load_playbooks()[FRAUD_PLAYBOOK]
    approval = record_approval(session, case, option, actor, "biometric", moment)
    ctx = CallContext(session, actor, case, playbook.allowed_tools, approval=approval)
    accounts = {t.account.masked_number: t for t in block_targets(session, actor)}
    all_blocked = True
    results_done = []
    for intent in approvals.intents_of(session, request):
        target = accounts.get(str(intent.args["masked_number"]))
        fip_id = str(intent.args["fip_id"])
        masked = str(intent.args["masked_number"])
        fip_name = target.account.fip_name if target else fip_id
        try:
            sent = approvals.invoke_intent(gateway, ctx, intent, tokens)
            results, evidence = sent.data.get("results", []), sent.evidence
            results_done.append(sent)
        except GatewayDenied as denied:
            results, evidence = [], ToolEvidence("gateway", f"denied:{denied.code}", moment)
        outcomes = [
            block_outcome(
                fip_name, masked, fip_id, next((r for r in results if r.get("channel") == ch), {"channel": ch})
            )
            for ch in CHANNELS
        ]
        record_fact(
            session,
            case,
            f"block_{masked}",
            {"fip_name": fip_name, "fip_id": fip_id, "masked_number": masked, "outcomes": outcomes},
            evidence,
        )
        if all(o["state"] == "blocked" for o in outcomes):
            refs = ", ".join(str(o["reference"]) for o in outcomes)
            add_timeline(
                session,
                case,
                "blocked",
                f"UPI and debit card blocked on {masked}",
                f"Confirmed by {fip_name} · ref {refs}",
            )
        else:
            all_blocked = False
            add_timeline(
                session,
                case,
                "not_blocked",
                f"Not blocked: {masked}",
                f"{fip_name} did not confirm a block. Steps to block it yourself are on the Scam SOS screen.",
            )
    payments = any(f.key.startswith("payment_") for f in _facts(session, case))
    _finish(session, case, actor, payments=payments, all_blocked=all_blocked)
    approvals.mark_executed(session, request, results_done)
    session.flush()
    return fraud_view(session, case, actor)


def _finish(session: Session, case: Case, actor: User, *, payments: bool, all_blocked: bool) -> None:
    config = fraud_config()
    add_timeline(
        session,
        case,
        "report_ready",
        f"Report ready for the {config['helpline']['name']} ({config['helpline']['number']})",
        f"Call {config['helpline']['number']}, then file on {config['report_portal']} within "
        f"{config['file_complaint_within_hours']} hours",
    )
    if payments:
        add_timeline(session, case, "dispute_ready", "Bank dispute drafted", "Review it, then send it to your bank")
    case.status = "blocked" if all_blocked else "steps_pending"
    reported = [f.value.get("txn_ref") for f in _facts(session, case) if f.key.startswith("payment_")]
    append_audit(
        session,
        action="fraud.sos",
        actor_user_id=actor.id,
        case_id=case.id,
        payload={"payments": reported, "status": case.status},
    )
    session.flush()


# --- what the user sees ---------------------------------------------------------------------------------------


def _facts(session: Session, case: Case) -> list[CaseFact]:
    return list(
        session.execute(select(CaseFact).where(CaseFact.case_id == case.id).order_by(CaseFact.created_at, CaseFact.key))
        .scalars()
        .all()
    )


def report_summary(facts: list[CaseFact]) -> str:
    """Text the user can read out on 1930 or paste into cybercrime.gov.in. Built only from the case facts."""
    values = {fact.key: fact.value for fact in facts}
    payments = [fact.value for fact in facts if fact.key.startswith("payment_")]
    banks = {fact.value["masked_number"]: fact.value["fip_name"] for fact in facts if fact.key.startswith("block_")}
    accounts = sorted({str(p.get("from_account")) for p in payments if p.get("from_account")})
    lines = ["Type of fraud: UPI payments taken from my bank account", ""]
    for account in accounts:
        lines.append(f"Bank account: {banks[account]}, {account}" if account in banks else f"Bank account: {account}")
    if payments:
        lines.append("Payments:")
        lines += [
            f"{n}. {p['text']} on {p['date_text']} at {p['time_text']} to {p['payee']} (UPI ref {p['txn_ref']})"
            for n, p in enumerate(payments, 1)
        ]
        lines.append(f"Total: {values['total_reported']['text']}")
    requests = [fact.value for fact in facts if fact.key.startswith("collect_")]
    for request in requests:
        lines.append(
            f"Also received a {request['text']} collect request from {request['from_handle']} at "
            f"{request['time_text']}" + (f' ("{request["note"]}")' if request.get("note") else "") + ", not approved."
        )
    return "\n".join(lines)


def dispute_draft(session: Session, case: Case, facts: list[CaseFact], owner: User) -> Draft | None:
    """The letter to the bank. Every figure cites a case fact; check_draft verifies it (AGENTS rule 2)."""
    payments = [fact for fact in facts if fact.key.startswith("payment_")]
    if not payments:
        return None
    numbered = []
    for n, fact in enumerate([*payments, *(f for f in facts if f.key in ("total_reported", "helpline"))], 1):
        numbered.append({"n": n, "id": str(fact.id), "key": fact.key, "value": fact.value})
    by_key = {item["key"]: item for item in numbered}
    first = payments[0].value
    masked = first.get("from_account") or "my account"
    bank = next(
        (
            fact.value["fip_name"]
            for fact in facts
            if fact.key.startswith("block_") and fact.value.get("masked_number") == first.get("from_account")
        ),
        "my bank",
    )
    lines = [
        f"To the Grievance Officer, {bank}",
        "",
        f"Subject: Fraudulent UPI payments from account {masked} [F1]",
        "",
        "Dear Sir or Madam,",
        "",
        f"I am reporting these UPI payments from my account {masked} as fraud [F1]:",
    ]
    for item in numbered:
        if item["key"].startswith("payment_"):
            p = item["value"]
            lines.append(
                f"- {p['text']} on {p['date_text']} at {p['time_text']} to {p['payee']}, "
                f"UPI reference {p['txn_ref']} [F{item['n']}]"
            )
    total, helpline = by_key["total_reported"], by_key["helpline"]
    lines += [
        f"In total {total['value']['text']} was taken [F{total['n']}].",
        f"I am reporting this to the {helpline['value']['name']} ({helpline['value']['number']}) and on "
        f"{helpline['value']['portal']} [F{helpline['n']}].",
        "Please block further debits to this payee, raise a dispute with the beneficiary bank to freeze and return "
        "the money, and send me the complaint reference.",
        "",
        "Yours sincerely,",
        owner.name,
    ]
    text = "\n".join(lines)
    problems = check_draft(text, numbered)
    if problems:  # the template is built from the facts; this would be a bug
        raise AssertionError(f"the dispute template produced an unverifiable draft: {problems}")
    used = sorted({int(n) for n in CITATION.findall(text)})
    citations = tuple(
        {
            "n": n,
            "fact_id": next(i["id"] for i in numbered if i["n"] == n),
            "key": next(i["key"] for i in numbered if i["n"] == n),
        }
        for n in used
    )
    return Draft(text=text, citations=citations, drafted_by="template")


def fraud_view(session: Session, case: Case, viewer: User) -> dict[str, Any]:
    facts = _facts(session, case)
    owner = session.get(User, case.user_id)
    assert owner is not None
    config = fraud_config()
    blocks = [
        {
            "fip_name": fact.value["fip_name"],
            "masked_number": fact.value["masked_number"],
            "outcomes": fact.value["outcomes"],
            "evidence": {"source": fact.source, "source_ref": fact.source_ref, "observed_at": fact.observed_at},
        }
        for fact in facts
        if fact.key.startswith("block_")
    ]
    draft = dispute_draft(session, case, facts, owner)
    return {
        "case": case_view(session, case, viewer),
        "blocks": blocks,
        "blocked_anything": any(o["state"] == "blocked" for b in blocks for o in b["outcomes"]),
        # No linked bank accounts to try: the general steps for every bank the user has.
        "general_steps": [] if blocks else manual_steps("", "each account you use"),
        "helpline": {
            "number": config["helpline"]["number"],
            "name": config["helpline"]["name"],
            "portal": config["report_portal"],
            "file_within_hours": config["file_complaint_within_hours"],
        },
        "report_summary": report_summary(facts),
        "dispute": None
        if draft is None
        else {"text": draft.rendered(), "citations": list(draft.citations), "drafted_by": draft.drafted_by},
    }
