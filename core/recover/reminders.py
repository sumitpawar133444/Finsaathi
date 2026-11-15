"""Recovery reminders (spec §6.13 step 5, §6.14), run by the daily signals job.

- Money owed: refresh each user's items (detect, accrue compensation, close on reversal) and alert before the RBI
  deadline, when it passes, and while a dispute is open.
- Appeals: remind the user to send a ready draft; when a forum's wait time passes with no resolution, move the
  appeal to the next stage of the ladder and ask the user to escalate.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import IST
from core.gateway.gateway import ToolGateway
from core.money import format_day, format_inr
from core.orchestrator.common import owner_name
from core.recover.appeals import escalate_if_due, stage_rule
from core.recover.money_owed import RULES_SOURCE, refresh_for_user, rule_for
from core.signals.alerts import AlertDraft, sync_alerts
from db.models import Appeal, Case, MoneyOwed, User

RECOVER_ALERT_TYPES = ("money_owed", "appeal")


@dataclass
class RecoverSummary:
    money_owed_created: int = 0
    money_owed_resolved: int = 0
    escalations: int = 0
    alerts_created: int = 0
    alerts_updated: int = 0
    alerts_removed: int = 0

    def as_dict(self) -> dict[str, int]:
        return dict(self.__dict__)


def run_recover(session: Session, gateway: ToolGateway, now: datetime) -> RecoverSummary:
    summary = RecoverSummary()
    drafts: dict[uuid.UUID, list[AlertDraft]] = defaultdict(list)
    today = now.astimezone(IST).date()
    users = session.execute(select(User).order_by(User.created_at)).scalars().all()
    for user in users:
        refreshed = refresh_for_user(session, gateway, user, now)
        summary.money_owed_created += refreshed.created
        summary.money_owed_resolved += refreshed.resolved
        for row in session.execute(
            select(MoneyOwed).where(MoneyOwed.user_id == user.id, MoneyOwed.status != "resolved")
        ).scalars():
            drafts[user.id].append(_owed_alert(row, today))
    for appeal in session.execute(
        select(Appeal).where(Appeal.status.in_(("draft", "sent", "escalation_due")))
    ).scalars():
        if escalate_if_due(session, appeal, now):
            summary.escalations += 1
        case = session.get(Case, appeal.case_id)
        if case is None:
            continue
        alert = _appeal_alert(session, appeal, case, now)
        if alert is not None:
            drafts[case.user_id].append(alert)
    for user in users:
        synced = sync_alerts(session, user.id, RECOVER_ALERT_TYPES, drafts.get(user.id, []))
        summary.alerts_created += synced.created
        summary.alerts_updated += synced.updated
        summary.alerts_removed += synced.removed
    return summary


def _fact(key: str, label: str, value: Any, source: str, ref: str, observed: Any) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": str(value),
        "source": source,
        "source_ref": ref,
        "observed_at": observed.isoformat() if hasattr(observed, "isoformat") else str(observed),
    }


def _owed_alert(row: MoneyOwed, today: Any) -> AlertDraft:
    rule = rule_for(row.kind)
    amount, payee = format_inr(row.amount), row.payee or "the payee"
    facts = [
        _fact("amount", "Amount debited", row.amount, row.source, row.source_ref, row.observed_at),
        _fact(
            "tat_deadline",
            "Reversal due by",
            row.tat_deadline.isoformat(),
            RULES_SOURCE,
            rule.key if rule else "no rule",
            row.observed_at,
        ),
        _fact(
            "compensation_due",
            "Compensation owed so far",
            row.compensation_due,
            "core.recover.money_owed",
            "per-day compensation x days past the deadline",
            row.observed_at,
        ),
    ]
    if row.status == "disputed":
        phase, severity = "disputed", "medium"
        title = f"Dispute open for {amount} — {format_inr(row.compensation_due)} compensation owed so far"
        body = f"Your dispute for the {amount} payment to {payee} is with Paytm. Saathi will tell you when it is back."
    elif today > row.tat_deadline:
        phase, severity = "overdue", "high"
        title = f"{amount} refund is overdue — {format_inr(row.compensation_due)} compensation owed so far"
        body = (
            f"The {amount} payment to {payee} on {format_day(row.txn_date)} should have been reversed by "
            f"{format_day(row.tat_deadline)}. RBI rules add {format_inr(rule.compensation_per_day) if rule else ''}"
            " for every day after that. Raise a dispute?"
        )
    else:
        phase, severity = "pending", "medium"
        title = f"{amount} to {payee} should be back by {format_day(row.tat_deadline)}"
        body = (
            f"The payment on {format_day(row.txn_date)} was debited but not confirmed. Banks must reverse it "
            f"within {rule.tat_days if rule else '?'} days; Saathi is watching for it."
        )
    return AlertDraft(
        type="money_owed",
        dedupe_key=f"money_owed:{row.id}:{phase}",
        severity=severity,
        title=title,
        body=body,
        data={"money_owed_id": str(row.id), "phase": phase, "facts": facts},
    )


def _appeal_alert(session: Session, appeal: Appeal, case: Case, now: datetime) -> AlertDraft | None:
    owner = session.get(User, case.acting_for_user_id) if case.acting_for_user_id else None
    whose = f"{owner_name(session, case.user_id, owner)}'s" if owner else "Your"
    amount = format_inr(appeal.deducted_amount)
    facts = [
        {
            "key": "deducted_amount",
            "label": "Deducted",
            "value": str(appeal.deducted_amount),
            "source": "document:settlement_letter",
            "source_ref": f"appeal:{appeal.id}",
            "observed_at": appeal.created_at.isoformat(),
        }
    ]
    base = {"appeal_id": str(appeal.id), "stage": appeal.stage, "facts": facts}
    if appeal.status == "draft" and appeal.next_action_at and appeal.next_action_at <= now:
        return AlertDraft(
            type="appeal",
            dedupe_key=f"appeal:{appeal.id}:send",
            severity="medium",
            title=f"{whose} appeal is ready to send",
            body=f"Review the appeal against the {amount} deduction and send it to the insurer.",
            data=base,
        )
    if appeal.status == "escalation_due":
        rule = stage_rule(appeal.stage)
        return AlertDraft(
            type="appeal",
            dedupe_key=f"appeal:{appeal.id}:escalate:{appeal.stage}",
            severity="high",
            title=f"No resolution yet: escalate {whose.lower() if whose == 'Your' else whose} appeal "
            f"to {rule['title']}",
            body=f"The {amount} deduction is still unresolved. Saathi has the complaint ready for {rule['title']}.",
            data={**base, "portal": rule.get("portal")},
        )
    return None
