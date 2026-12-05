"""Money-owed tracker (spec §6.14).

Detect: Paytm reports a payment as debited but not confirmed -> a money_owed row with
    tat_deadline = txn_date + tat_days        (calendar days; config/rules/rbi_tat.yaml)
    compensation = ₹100 x days past the deadline, up to the day it is reversed
Close: Paytm reports the reversal, or a matching reversal credit appears in the user's bank data.
Raise: with the user's approval, a dispute goes to Paytm with the details and the compensation owed.

Detecting failures from bank narrations alone is not done: a narration rarely says whether the payee was a merchant
or a person, which decides the turnaround time.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.clock import IST, utcnow
from core.gateway.audit import append_audit
from core.gateway.gateway import CallContext, ToolGateway
from core.gateway.tools import ToolEvidence
from core.money import format_day, format_inr
from core.orchestrator.common import add_timeline, record_approval, record_fact
from core.orchestrator.playbooks import load_playbooks
from core.rules import load_rule_file
from db.models import Account, ApprovalRequest, Case, CaseOption, MoneyOwed, Transaction, User

REFUND_PLAYBOOK = "failed_upi_refund"
LOOKBACK_DAYS = 60
RULES_SOURCE = "config/rules/rbi_tat.yaml"


class OwedError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class TatRule:
    key: str
    tat_days: int
    compensation_per_day: Decimal


@lru_cache
def tat_rules() -> dict[str, TatRule]:
    data = load_rule_file("rbi_tat")
    return {
        key: TatRule(key, int(value["tat_days"]), Decimal(str(value["compensation_per_day_inr"])))
        for key, value in data.items()
        if isinstance(value, dict)
    }


@lru_cache
def owed_config() -> dict[str, Any]:
    return load_rule_file("money_owed")


def rule_for(kind: str) -> TatRule | None:
    key = owed_config()["rules_by_kind"].get(kind)
    return tat_rules()[key] if key else None


def tat_deadline(kind: str, txn_date: date) -> date:
    rule = rule_for(kind)
    return txn_date + timedelta(days=rule.tat_days) if rule else txn_date


def compensation_due(kind: str, txn_date: date, as_of: date) -> Decimal:
    """₹ per day for every calendar day after the deadline, up to `as_of` (today, or the reversal date)."""
    rule = rule_for(kind)
    if rule is None:
        return Decimal("0.00")
    days_late = (as_of - tat_deadline(kind, txn_date)).days
    return (rule.compensation_per_day * max(0, days_late)).quantize(Decimal("0.01"))


def kind_of(order: dict[str, Any]) -> str | None:
    mode, payee_type = str(order.get("mode", "")).upper(), order.get("payee_type")
    if mode == "UPI":
        return "failed_upi_merchant" if payee_type == "merchant" else "failed_upi_p2p"
    if mode == "CARD":
        return "refund"
    return None


@dataclass
class RefreshResult:
    created: int = 0
    resolved: int = 0
    open: int = 0


def refresh_for_user(session: Session, gateway: ToolGateway, user: User, now: datetime | None = None) -> RefreshResult:
    moment = now or utcnow()
    today = moment.astimezone(IST).date()
    result = RefreshResult()
    ctx = CallContext(session, user, None, frozenset({"paytm.fetch_order_list"}), initiated_by="signals_job")
    orders = gateway.invoke(
        "paytm.fetch_order_list", {"since": (today - timedelta(days=LOOKBACK_DAYS)).isoformat()}, ctx
    )
    existing = {
        row.txn_ref: row for row in session.execute(select(MoneyOwed).where(MoneyOwed.user_id == user.id)).scalars()
    }
    for order in orders.data["orders"]:
        row = existing.get(order["txn_ref"])
        kind = kind_of(order)
        if row is None and kind and order["status"] in owed_config()["failed_statuses"]:
            txn_date = date.fromisoformat(order["txn_date"])
            row = MoneyOwed(
                id=uuid.uuid4(),
                user_id=user.id,
                kind=kind,
                amount=Decimal(order["amount"]),
                txn_ref=order["txn_ref"],
                txn_date=txn_date,
                tat_deadline=tat_deadline(kind, txn_date),
                compensation_due=Decimal(0),
                status="open",
                payee=order.get("payee"),
                source=orders.evidence.source,
                source_ref=f"{orders.evidence.source_ref}#{order['txn_ref']}",
                observed_at=orders.evidence.observed_at,
            )
            session.add(row)
            existing[row.txn_ref] = row
            result.created += 1
            append_audit(
                session,
                action="money_owed.detected",
                actor_user_id=user.id,
                payload={"txn_ref": row.txn_ref, "kind": kind, "amount": row.amount},
            )
        if row is not None and row.status != "resolved" and order["status"] == "reversed":
            _resolve(session, row, date.fromisoformat(order.get("reversed_on") or today.isoformat()), "paytm")
            result.resolved += 1
    for row in existing.values():
        if row.status == "resolved":
            continue
        reversal = _reversal_credit(session, user.id, row)
        if reversal is not None:
            _resolve(session, row, reversal, "bank data")
            result.resolved += 1
            continue
        row.compensation_due = compensation_due(row.kind, row.txn_date, today)
        result.open += 1
    session.flush()
    return result


def _reversal_credit(session: Session, user_id: uuid.UUID, row: MoneyOwed) -> date | None:
    patterns = [re.compile(p, re.IGNORECASE) for p in owed_config()["reversal_narration_patterns"]]
    credits = session.execute(
        select(Transaction)
        .join(Account)
        .where(
            Account.user_id == user_id,
            # Bank data only: statement uploads are used only for what their consent lists (C1).
            Transaction.import_id.is_(None),
            Transaction.type == "CREDIT",
            Transaction.amount == row.amount,
            Transaction.txn_date >= row.txn_date,
        )
        .order_by(Transaction.txn_date)
    ).scalars()
    for credit in credits:
        if any(p.search(credit.narration or "") for p in patterns):
            return credit.txn_date
    return None


def _resolve(session: Session, row: MoneyOwed, on: date, how: str) -> None:
    row.status, row.resolved_on = "resolved", on
    row.compensation_due = compensation_due(row.kind, row.txn_date, on)
    if row.case_id and (case := session.get(Case, row.case_id)) is not None:
        add_timeline(
            session,
            case,
            "money_returned",
            f"{format_inr(row.amount)} returned",
            f"Reversal seen in {how} on {format_day(on)} · compensation owed {format_inr(row.compensation_due)}",
        )
        case.status = "resolved"
    append_audit(
        session,
        action="money_owed.resolved",
        actor_user_id=row.user_id,
        payload={"txn_ref": row.txn_ref, "on": on, "compensation": row.compensation_due, "via": how},
    )


APPROVAL_KIND = "money_owed"


def raise_dispute(session: Session, gateway: ToolGateway, *, actor: User, owed_id: uuid.UUID) -> ApprovalRequest:
    """Open the dispute's case and prepare its approval (plan §5): the dispute goes out only once the user has
    confirmed the amount aloud and signed on their device."""
    row = session.get(MoneyOwed, owed_id)
    if row is None or row.user_id != actor.id:
        raise OwedError("Not found.", 404)
    if row.status != "open":
        raise OwedError(f"This is already {row.status}.", 409)
    today = utcnow().astimezone(IST).date()
    if today <= row.tat_deadline:
        raise OwedError(f"The bank has until {format_day(row.tat_deadline)} to reverse it on its own.", 409)
    playbook = load_playbooks()[REFUND_PLAYBOOK]
    compensation = compensation_due(row.kind, row.txn_date, today)
    existing = session.get(Case, row.case_id) if row.case_id else None
    case, option = existing, None
    if case is not None:
        option = (
            session.execute(
                select(CaseOption).where(CaseOption.case_id == case.id).order_by(CaseOption.created_at.desc())
            )
            .scalars()
            .first()
        )
    if case is None or option is None:
        case, option = _open_case(session, row, actor, playbook.playbook, compensation)
    writes = [
        approvals.PlannedWrite(
            "paytm.raise_dispute",
            {
                "txn_ref": row.txn_ref,
                "amount": str(row.amount),
                "txn_date": row.txn_date.isoformat(),
                "compensation_claimed": str(compensation),
                "reason": "debited_not_confirmed",
            },
            f"{row.id}:dispute",
        )
    ]
    tools = {name: spec for name in playbook.actions if (spec := gateway.spec(name))}
    return approvals.prepare(
        session, tools, actor=actor, case=case, kind=APPROVAL_KIND, writes=writes, option=option, target_id=row.id
    )


def _open_case(
    session: Session, row: MoneyOwed, actor: User, playbook: str, compensation: Decimal
) -> tuple[Case, CaseOption]:
    rule = rule_for(row.kind)
    case = Case(
        id=uuid.uuid4(),
        user_id=actor.id,
        playbook=playbook,
        status="disputing",
        urgency="medium",
        summary=f"Refund of {format_inr(row.amount)} to {row.payee or 'payee'}",
    )
    session.add(case)
    session.flush()
    now = utcnow()
    own = ToolEvidence(row.source, row.source_ref, row.observed_at)
    record_fact(session, case, "amount", {"amount": str(row.amount), "text": format_inr(row.amount)}, own)
    record_fact(session, case, "txn_date", {"text": format_day(row.txn_date), "iso": row.txn_date.isoformat()}, own)
    record_fact(
        session,
        case,
        "tat_deadline",
        {"text": format_day(row.tat_deadline), "iso": row.tat_deadline.isoformat()},
        ToolEvidence(RULES_SOURCE, rule.key if rule else "no rule", now),
    )
    record_fact(
        session,
        case,
        "compensation_due",
        {"amount": str(compensation), "text": format_inr(compensation)},
        ToolEvidence("core.recover.money_owed", "per-day compensation x days past the deadline", now),
    )
    option = CaseOption(
        case_id=case.id,
        label="Raise a dispute",
        score=Decimal(0),
        components={
            "key": "raise_dispute",
            "feasible": True,
            "recommended": True,
            "writes": ["paytm.raise_dispute"],
            "data": {},
        },
        flags=[],
        evidence_refs=[],
    )
    session.add(option)
    row.case_id = case.id
    session.flush()
    return case, option


def execute_approval(
    session: Session, gateway: ToolGateway, request: ApprovalRequest, tokens: dict[uuid.UUID, str]
) -> dict[str, Any]:
    row = session.get(MoneyOwed, request.target_id) if request.target_id else None
    case = session.get(Case, request.case_id)
    actor = session.get(User, request.actor_user_id)
    option = session.get(CaseOption, request.option_id) if request.option_id else None
    if row is None or case is None or actor is None or option is None:
        raise OwedError("This approval's dispute no longer exists.", 409)
    if row.status != "open":
        raise OwedError(f"This is already {row.status}.", 409)
    playbook = load_playbooks()[REFUND_PLAYBOOK]
    approval = record_approval(session, case, option, actor, "biometric")
    ctx = CallContext(session, actor, case, playbook.allowed_tools, approval=approval)
    (intent,) = approvals.intents_of(session, request)
    sent = approvals.invoke_intent(gateway, ctx, intent, tokens)
    compensation = Decimal(str(intent.args["compensation_claimed"]))
    row.status, row.case_id, row.compensation_due = "disputed", case.id, compensation
    add_timeline(
        session,
        case,
        "dispute_raised",
        "Dispute raised",
        f"{format_inr(row.amount)} plus {format_inr(compensation)} compensation · ref {sent.data['reference']}",
    )
    approvals.mark_executed(session, request, [sent])
    session.flush()
    return owed_view(row, utcnow().astimezone(IST).date())


def owed_view(row: MoneyOwed, today: date) -> dict[str, Any]:
    rule = rule_for(row.kind)
    return {
        "id": row.id,
        "kind": row.kind,
        "amount": str(row.amount),
        "payee": row.payee,
        "txn_ref": row.txn_ref,
        "txn_date": row.txn_date,
        "tat_deadline": row.tat_deadline,
        "status": row.status,
        "compensation_due": str(row.compensation_due),
        "resolved_on": row.resolved_on,
        "case_id": row.case_id,
        "overdue": row.status != "resolved" and today > row.tat_deadline,
        "rule": {
            "key": rule.key,
            "tat_days": rule.tat_days,
            "compensation_per_day": str(rule.compensation_per_day),
            "source": RULES_SOURCE,
        }
        if rule
        else None,
        "evidence": {"source": row.source, "source_ref": row.source_ref, "observed_at": row.observed_at},
    }
