"""The daily signals job: consent hygiene, readiness scores, alerts (with the coach's off-plan nudges and the monthly
review-ready alert) and the monthly profile snapshot for every user.

Run by the API's scheduler once per (fixture) day, and on demand via POST /dev/signals/run.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import IST, utcnow
from core.consent.service import expire_and_purge
from core.gateway.audit import append_audit
from core.gateway.gateway import ToolGateway
from core.gateway.registry import default_gateway
from core.money import format_day, format_inr
from core.orchestrator.scam_sos import scan_user
from core.profile.service import ensure_monthly_snapshot
from core.recover.reminders import run_recover
from core.review import monthly as monthly_review
from core.signals import drift
from core.signals.alerts import AlertDraft, SyncResult, sync_alerts
from core.signals.bill_shock import (
    bill_shock_rules,
    find_bill_shocks,
    find_new_subscriptions,
    shock_body,
    shock_facts,
    shock_suggestions,
    shock_title,
    subscription_facts,
    subscription_title,
)
from core.signals.cashflow_forecast import emi_rules, predict_emi_risks, risk_body, risk_title
from core.signals.context import PolicyView, load_finance, load_household, visible_policies
from core.signals.coverage_gap import benchmark_for, find_coverage_gaps, gap_title
from core.signals.fraud import FlaggedPayment, clock_text, fraud_reasons, total_of
from core.signals.readiness import ReadinessResult, compute_readiness
from core.signals.renewal_guard import notice_text, renewal_notice
from core.signals.subscriptions import ALERT_TYPES as SUBSCRIPTION_ALERT_TYPES
from core.signals.subscriptions import drafts_for as subscription_drafts
from db.models import ReadinessScore, User

ALERT_TYPES = (
    "emi_bounce",
    "coverage_gap",
    "renewal",
    "bill_shock",
    "new_subscription",
    "fraud",
    *SUBSCRIPTION_ALERT_TYPES,
    *drift.ALERT_TYPES,
    *monthly_review.ALERT_TYPES,
)


@dataclass
class UserSignals:
    readiness: ReadinessScore
    alerts: SyncResult


@dataclass
class RunSummary:
    ran_at: datetime
    users: int = 0
    readiness_scores: int = 0
    alerts_created: int = 0
    alerts_updated: int = 0
    alerts_removed: int = 0
    consents_expired: list[str] = field(default_factory=list)
    recover: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ran_at": self.ran_at.isoformat(),
            "users": self.users,
            "readiness_scores": self.readiness_scores,
            "alerts_created": self.alerts_created,
            "alerts_updated": self.alerts_updated,
            "alerts_removed": self.alerts_removed,
            "consents_expired": self.consents_expired,
            "recover": self.recover,
        }


def run_signals(session: Session, now: datetime | None = None) -> RunSummary:
    moment = now or utcnow()
    summary = RunSummary(ran_at=moment)
    summary.consents_expired = [str(consent_id) for consent_id in expire_and_purge(session, moment)]
    gateway = default_gateway()
    for user in session.execute(select(User).order_by(User.created_at)).scalars():
        result = signals_for_user(session, user, moment, gateway)
        # The living profile (C6): this month's snapshot, once, and none kept from a consent that has gone.
        ensure_monthly_snapshot(session, user, moment)
        summary.users += 1
        summary.readiness_scores += 1
        summary.alerts_created += result.alerts.created
        summary.alerts_updated += result.alerts.updated
        summary.alerts_removed += result.alerts.removed
    recovered = run_recover(session, gateway, moment)
    summary.recover = recovered.as_dict()
    summary.alerts_created += recovered.alerts_created
    summary.alerts_updated += recovered.alerts_updated
    summary.alerts_removed += recovered.alerts_removed
    append_audit(session, action="signals.run", payload=summary.as_dict())
    return summary


def signals_for_user(session: Session, user: User, now: datetime, gateway: ToolGateway | None = None) -> UserSignals:
    readiness = store_readiness(session, user, now)
    drafts = [
        *_emi_alerts(session, user, now),
        *_policy_alerts(session, user, now),
        *_bill_alerts(session, user, now),
        *_fraud_alerts(session, gateway or default_gateway(), user, now),
        *subscription_drafts(session, user, now),
        # Off-plan nudges (C8) and "your review is ready" on the 1st (C9).
        *drift.drafts_for(session, user, now),
        *monthly_review.ready_drafts(session, user, now),
    ]
    return UserSignals(readiness=readiness, alerts=sync_alerts(session, user.id, ALERT_TYPES, drafts))


def _bill_alerts(session: Session, user: User, now: datetime) -> list[AlertDraft]:
    today = now.astimezone(IST).date()
    finance = load_finance(session, user.id, "bill_shock_alerts")
    drafts = [
        AlertDraft(
            type="bill_shock",
            dedupe_key=f"bill_shock:{shock.account_id}:{shock.payee}:{shock.latest.txn_date.isoformat()}",
            severity="medium",
            title=shock_title(shock),
            body=shock_body(shock),
            data={
                "payee": shock.payee,
                "category": shock.category,
                "latest": str(shock.latest.amount),
                "usual": str(shock.usual),
                "extra": str(shock.extra),
                "ratio": str(shock.ratio),
                "suggestions": shock_suggestions(shock),
                "facts": shock_facts(shock),
            },
        )
        for shock in find_bill_shocks(finance, today)
    ]
    drafts += [
        AlertDraft(
            type="new_subscription",
            dedupe_key=f"new_subscription:{sub.account_id}:{sub.payee}",
            severity="low",
            title=subscription_title(sub),
            body=f"{sub.payee} has charged you {sub.payments} time(s) since {format_day(sub.first.txn_date)}.",
            data={
                "payee": sub.payee,
                "amount": str(sub.latest.amount),
                "suggestions": [
                    {"kind": "suggestion", "text": text} for text in bill_shock_rules().suggestions["new_subscription"]
                ],
                "facts": subscription_facts(sub),
            },
        )
        for sub in find_new_subscriptions(finance, today)
    ]
    return drafts


def _fraud_alerts(session: Session, gateway: ToolGateway, user: User, now: datetime) -> list[AlertDraft]:
    result = scan_user(session, gateway, user, now, initiated_by="signals_job")
    drafts = []
    by_payee: dict[str, list[FlaggedPayment]] = {}
    for flagged in result.payments:
        by_payee.setdefault(flagged.payment.payee, []).append(flagged)
    for payee, items in by_payee.items():
        payments = [item.payment for item in items]
        total = total_of(payments)
        first = min((p.at for p in payments if p.at), default=now)
        reasons = fraud_reasons(items)
        facts = [
            {
                "key": f"payment_{n}",
                "label": f"Paid at {clock_text(p.at) if p.at else '?'}",
                "value": str(p.amount),
                **p.evidence,
            }
            for n, p in enumerate(payments, 1)
        ]
        facts.append(
            {
                "key": "total",
                "label": "Total",
                "value": str(total),
                "source": "core.signals.fraud",
                "source_ref": "sum of the flagged payments",
                "observed_at": now.isoformat(),
            }
        )
        if result.baseline.percentile_amount is not None:
            start, end = result.baseline.window
            facts.append(
                {
                    "key": "baseline",
                    "label": "95% of your UPI payments are at or below",
                    "value": str(result.baseline.percentile_amount),
                    "source": "core.signals.fraud",
                    "source_ref": f"95th percentile of {result.baseline.payments} UPI debits {start}..{end}",
                    "observed_at": now.isoformat(),
                }
            )
        count = len(payments)
        drafts.append(
            AlertDraft(
                type="fraud",
                dedupe_key=f"fraud:payments:{payee}:{first.astimezone(IST).date().isoformat()}",
                severity="high",
                title=f"Possible fraud: {count} payment{'s' if count > 1 else ''} of {format_inr(total)} to {payee}",
                body="Saathi flagged these because: "
                + "; ".join(reasons)
                + ". If you did not make them, open Scam SOS now.",
                data={
                    "kind": "payments",
                    "payee": payee,
                    "txn_refs": [p.txn_ref for p in payments],
                    "suggestions": [{"kind": "scam_sos", "text": "Open Scam SOS: block, report to 1930, dispute"}],
                    "facts": facts,
                },
                due_at=now,
            )
        )
    for flagged_request in result.requests:
        request = flagged_request.request
        drafts.append(
            AlertDraft(
                type="fraud",
                dedupe_key=f"fraud:collect:{request.request_ref}",
                severity="high",
                title=f"Don't approve: {format_inr(request.amount)} request from {request.from_handle}",
                body=(
                    f"{request.from_handle} sent you a collect request"
                    + (f' ("{request.note}")' if request.note else "")
                    + ". Approving it sends them your money. Banks and KYC desks never ask for money this way."
                ),
                data={
                    "kind": "collect_request",
                    "request_ref": request.request_ref,
                    "suggestions": [{"kind": "decline", "text": "Decline it in your UPI app"}],
                    "facts": [
                        {"key": "amount", "label": "Asked for", "value": str(request.amount), **request.evidence}
                    ],
                },
                due_at=now,
            )
        )
    return drafts


def compute_user_readiness(session: Session, user: User, now: datetime) -> ReadinessResult:
    today = now.astimezone(IST).date()
    return compute_readiness(
        load_finance(session, user.id, "readiness_score"),
        visible_policies(session, user, now),
        load_household(session, user),
        benchmark_for(user.city),
        today,
    )


def store_readiness(session: Session, user: User, now: datetime) -> ReadinessScore:
    result = compute_user_readiness(session, user, now)
    row = ReadinessScore(
        user_id=user.id,
        score=result.score,
        components={
            "total": str(result.total),
            **{key: component.as_dict() for key, component in result.components.items()},
        },
        fixes=[fix.as_dict() for fix in result.fixes],
        computed_at=now,
    )
    session.add(row)
    session.flush()
    return row


def _start_of(day: Any) -> datetime:
    return datetime.combine(day, time(9, 0), tzinfo=IST)


def _emi_alerts(session: Session, user: User, now: datetime) -> list[AlertDraft]:
    rules = emi_rules()
    today = now.astimezone(IST).date()
    drafts = []
    for risk in predict_emi_risks(load_finance(session, user.id, "emi_bounce_predictor"), today, rules):
        drafts.append(
            AlertDraft(
                type="emi_bounce",
                dedupe_key=f"emi_bounce:{risk.emi.group_id}:{risk.due_date.isoformat()}",
                severity="high" if risk.lead_days <= rules.high_severity_lead_days else "medium",
                title=risk_title(risk),
                body=risk_body(risk),
                data={
                    "due_date": risk.due_date.isoformat(),
                    "lead_days": risk.lead_days,
                    "emi_amount": str(risk.emi.amount),
                    "projected_balance": str(risk.projected_balance),
                    "shortfall": str(risk.shortfall),
                    "account_id": str(risk.account.id),
                    "suggestions": [
                        {
                            "kind": s.kind,
                            "text": s.text,
                            "amount": None if s.amount is None else str(s.amount),
                            "from": s.from_account,
                        }
                        for s in risk.suggestions
                    ],
                    "facts": list(risk.facts),
                },
                due_at=_start_of(risk.due_date),
                may_create=risk.lead_days >= rules.min_lead_days,
            )
        )
    return drafts


def _policy_alerts(session: Session, user: User, now: datetime) -> list[AlertDraft]:
    today = now.astimezone(IST).date()
    benchmark = benchmark_for(user.city)
    drafts = []
    for policy in visible_policies(session, user, now):
        flags = find_coverage_gaps(policy, benchmark, today)
        if flags:
            drafts.append(
                AlertDraft(
                    type="coverage_gap",
                    dedupe_key=f"coverage_gap:{policy.id}",
                    severity="medium",
                    title=gap_title(policy, flags),
                    body=" ".join(flag.detail for flag in flags),
                    data={
                        "policy_id": str(policy.id),
                        "owner": policy.owner_label,
                        "city": benchmark.city,
                        "flags": [
                            {
                                "code": f.code,
                                "label": f.label,
                                "detail": f.detail,
                                "clause_ref": f.clause_ref,
                                "clause_text": f.clause_text,
                                "values": f.values,
                            }
                            for f in flags
                        ],
                        "facts": _policy_facts(policy),
                    },
                )
            )
        if policy.renewal_date:
            notice = renewal_notice(policy.renewal_date, today, policy.insurer)
            if notice is not None:
                title, body = notice_text(policy, notice)
                drafts.append(
                    AlertDraft(
                        type="renewal",
                        dedupe_key=f"renewal:{policy.id}:{notice.renewal_date}:{notice.key}",
                        severity="high" if notice.stage != "reminder" or (notice.bucket or 99) <= 1 else "medium",
                        title=title,
                        body=body,
                        data={
                            "policy_id": str(policy.id),
                            "stage": notice.stage,
                            "bucket": notice.bucket,
                            "days_left": notice.days_left,
                            "renewal_date": notice.renewal_date.isoformat(),
                            "grace_ends": notice.grace_ends.isoformat(),
                            "facts": _policy_facts(policy),
                        },
                        due_at=_start_of(notice.renewal_date),
                    )
                )
    return drafts


def _policy_facts(policy: PolicyView) -> list[dict[str, Any]]:
    evidence = policy.evidence.as_dict()
    facts = [
        {
            "key": "sum_insured",
            "label": "Sum insured",
            "value": str(policy.sum_insured),
            "text": format_inr(policy.sum_insured),
            **evidence,
        }
    ]
    if policy.renewal_date:
        facts.append(
            {"key": "renewal_date", "label": "Renews on", "value": policy.renewal_date.isoformat(), **evidence}
        )
    return facts


def latest_readiness(session: Session, user_id: uuid.UUID) -> ReadinessScore | None:
    return session.execute(
        select(ReadinessScore)
        .where(ReadinessScore.user_id == user_id)
        .order_by(ReadinessScore.computed_at.desc(), ReadinessScore.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
