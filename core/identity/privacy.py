"""Data-subject rights under the DPDP Act (spec §11): export everything Saathi holds about a person, and delete it.

Deleting an account:
- revokes every live Account Aggregator consent (the AA is told; data fetched under it, holdings included, is
  deleted) and the credit-report consent (its reports are deleted);
- deletes the person's vault files, cases raised by or for them, their Saathi conversations, their goals, their
  statement uploads (files, transactions and the accounts made for them), their learned category rules, their
  answers about subscriptions, their profile edits and snapshots, budget plan and saved scenarios, the record of
  nudges sent to them, and every row tied to them (database cascades);
- documents they uploaded into someone else's vault stay with that owner, re-attributed to the owner;
- keeps the hash-chained audit log, which holds only pseudonymous ids and payload hashes, plus one entry recording
  the deletion. Nothing else about the person remains.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.consent import service as consent_service
from core.credit import service as credit_service
from core.gateway.audit import append_audit
from core.storage.objects import ObjectStore
from db.models import (
    AAConsent,
    Account,
    Alert,
    Appeal,
    AuditLog,
    AuthSession,
    BudgetPlan,
    Case,
    CaseFact,
    Conversation,
    ConversationMessage,
    CreditReport,
    FamilyCircle,
    FamilyMember,
    FamilyScope,
    Goal,
    Holding,
    MoneyOwed,
    NudgeLog,
    PlanScenario,
    Policy,
    PolicyClause,
    ProfileOverride,
    ProfileSnapshot,
    ReadinessScore,
    StatementImport,
    SubscriptionFeedback,
    TimelineEvent,
    Transaction,
    User,
    UserCategoryRule,
    UserConsent,
    VaultDocument,
)
from integrations.aa.provider import AAProvider


def _iso(value: Any) -> Any:
    return value.isoformat() if hasattr(value, "isoformat") else value


def export_user_data(session: Session, user: User) -> dict[str, Any]:
    accounts = session.execute(select(Account).where(Account.user_id == user.id)).scalars().all()
    cases = (
        session.execute(
            select(Case)
            .where(or_(Case.user_id == user.id, Case.acting_for_user_id == user.id))
            .order_by(Case.created_at)
        )
        .scalars()
        .all()
    )
    circle = session.execute(select(FamilyCircle).where(FamilyCircle.owner_user_id == user.id)).scalar_one_or_none()
    members = (
        session.execute(select(FamilyMember).where(FamilyMember.circle_id == circle.id)).scalars().all()
        if circle
        else []
    )
    memberships = session.execute(select(FamilyMember).where(FamilyMember.member_user_id == user.id)).scalars().all()

    def scopes(member: FamilyMember) -> list[dict[str, Any]]:
        rows = session.execute(select(FamilyScope).where(FamilyScope.member_id == member.id)).scalars()
        return [{"scope": s.scope, "granted_at": _iso(s.granted_at), "expires_at": _iso(s.expires_at)} for s in rows]

    append_audit(session, action="privacy.export", actor_user_id=user.id)
    return {
        "exported_at": utcnow().isoformat(),
        "profile": {
            "id": str(user.id),
            "name": user.name,
            "phone": user.phone,
            "date_of_birth": _iso(user.dob),
            "city": user.city,
            "language": user.language,
            "pay_now_cap": None if user.pay_now_cap is None else str(user.pay_now_cap),
            "created_at": _iso(user.created_at),
        },
        "consents": [
            {
                "id": str(c.id),
                "template": c.template,
                "status": c.status,
                "purpose_code": c.purpose_code,
                "fi_types": list(c.fi_types),
                "data_range": [_iso(c.data_range_from), _iso(c.data_range_to)],
                "expires_at": _iso(c.expires_at),
            }
            for c in session.execute(select(AAConsent).where(AAConsent.user_id == user.id)).scalars()
        ],
        "accounts": [
            {
                "fip_name": a.fip_name,
                "masked_number": a.masked_number,
                "balance": str(a.current_balance),
                "as_of": _iso(a.as_of),
                "transactions": [
                    {
                        "date": _iso(t.txn_date),
                        "type": t.type,
                        "amount": str(t.amount),
                        "mode": t.mode,
                        "category": t.category,
                        "narration": t.narration,
                        "counterparty": t.counterparty,
                    }
                    for t in session.execute(
                        select(Transaction).where(Transaction.account_id == a.id).order_by(Transaction.txn_date)
                    ).scalars()
                ],
            }
            for a in accounts
        ],
        "policies": [
            {
                "insurer": p.insurer,
                "policy_number": p.policy_number_masked,
                "sum_insured": str(p.sum_insured),
                "renewal_date": _iso(p.renewal_date),
                "clauses": [
                    {"ref": c.clause_ref, "text": c.text}
                    for c in session.execute(select(PolicyClause).where(PolicyClause.policy_id == p.id)).scalars()
                ],
            }
            for p in session.execute(select(Policy).where(Policy.user_id == user.id)).scalars()
        ],
        "family": {
            "my_circle": [
                {
                    "member_user_id": str(m.member_user_id),
                    "relation": m.relation,
                    "status": m.status,
                    "scopes": scopes(m),
                }
                for m in members
            ],
            "member_of": [{"relation": m.relation, "status": m.status, "scopes": scopes(m)} for m in memberships],
        },
        "cases": [
            {
                "id": str(case.id),
                "playbook": case.playbook,
                "status": case.status,
                "summary": case.summary,
                "raised_by_me": case.user_id == user.id,
                "facts": [
                    {"key": f.key, "value": f.value, "source": f.source, "source_ref": f.source_ref}
                    for f in session.execute(select(CaseFact).where(CaseFact.case_id == case.id)).scalars()
                ],
                "timeline": [
                    {"title": e.title, "detail": e.detail, "at": _iso(e.at)}
                    for e in session.execute(
                        select(TimelineEvent).where(TimelineEvent.case_id == case.id).order_by(TimelineEvent.at)
                    ).scalars()
                ],
                "appeals": [
                    {
                        "stage": a.stage,
                        "status": a.status,
                        "deducted_amount": str(a.deducted_amount),
                        "draft": a.draft_text,
                    }
                    for a in session.execute(select(Appeal).where(Appeal.case_id == case.id)).scalars()
                ],
            }
            for case in cases
        ],
        "alerts": [
            {"type": a.type, "title": a.title, "status": a.status, "created_at": _iso(a.created_at)}
            for a in session.execute(select(Alert).where(Alert.user_id == user.id)).scalars()
        ],
        "readiness_scores": [
            {"score": r.score, "computed_at": _iso(r.computed_at)}
            for r in session.execute(select(ReadinessScore).where(ReadinessScore.user_id == user.id)).scalars()
        ],
        "money_owed": [
            {"amount": str(m.amount), "payee": m.payee, "txn_date": _iso(m.txn_date), "status": m.status}
            for m in session.execute(select(MoneyOwed).where(MoneyOwed.user_id == user.id)).scalars()
        ],
        "vault_documents": [
            {
                "id": str(d.id),
                "doc_type": d.doc_type,
                "title": d.title,
                "content_type": d.content_type,
                "download": f"/vault/documents/{d.id}/content",
            }
            for d in session.execute(select(VaultDocument).where(VaultDocument.owner_user_id == user.id)).scalars()
        ],
        "conversations": [
            {
                "id": str(c.id),
                "title": c.title,
                "intent": c.intent,
                "created_at": _iso(c.created_at),
                "messages": [
                    {"role": m.role, "text": m.text, "intent": m.intent, "at": _iso(m.created_at)}
                    for m in session.execute(
                        select(ConversationMessage)
                        .where(ConversationMessage.conversation_id == c.id)
                        .order_by(ConversationMessage.seq)
                    ).scalars()
                ],
            }
            for c in session.execute(
                select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at)
            ).scalars()
        ],
        "goals": [
            {
                "id": str(g.id),
                "name": g.name,
                "type": g.type,
                "target_amount": str(g.target_amount),
                "target_date": _iso(g.target_date),
                "current_savings": str(g.current_savings),
                "monthly_contribution": None if g.monthly_contribution is None else str(g.monthly_contribution),
                "priority": g.priority,
                "status": g.status,
                "created_at": _iso(g.created_at),
                "updated_at": _iso(g.updated_at),
            }
            for g in session.execute(select(Goal).where(Goal.user_id == user.id).order_by(Goal.created_at)).scalars()
        ],
        "holdings": [
            {
                "consent_id": str(h.consent_id),
                "fi_type": h.fi_type,
                "asset_class": h.asset_class,
                "name": h.name,
                "institution": h.institution,
                "masked_ref": h.masked_ref,
                "units": None if h.units is None else str(h.units),
                "current_value": str(h.current_value),
                "cost_value": None if h.cost_value is None else str(h.cost_value),
                "valued_on": _iso(h.valued_on),
                "details": h.details,
                "source": h.source,
            }
            for h in session.execute(select(Holding).where(Holding.user_id == user.id).order_by(Holding.name)).scalars()
        ],
        "other_consents": [
            {
                "id": str(c.id),
                "purpose": c.purpose,
                "text": c.text,
                "used_by": list(c.used_by),
                "granted_at": _iso(c.granted_at),
                "revoked_at": _iso(c.revoked_at),
                "credit_reports": [
                    {
                        "report_ref": r.report_ref,
                        "as_of": _iso(r.as_of),
                        "fetched_at": _iso(r.fetched_at),
                        "report": r.payload,
                    }
                    for r in session.execute(select(CreditReport).where(CreditReport.consent_id == c.id)).scalars()
                ],
            }
            for c in session.execute(
                select(UserConsent).where(UserConsent.user_id == user.id).order_by(UserConsent.granted_at)
            ).scalars()
        ],
        "statement_imports": [
            {
                "id": str(i.id),
                "kind": i.kind,
                "status": i.status,
                "original_name": i.original_name,
                "bank": i.bank,
                "masked_account": i.masked_account,
                "profile": i.profile,
                "sha256": i.file_sha256,
                "size_bytes": i.size_bytes,
                "imported_at": _iso(i.imported_at),
                "period": [_iso(i.date_from), _iso(i.date_to)],
                "rows": {
                    "parsed": i.rows_parsed,
                    "added": i.rows_added,
                    "duplicate": i.rows_duplicate,
                    "unreadable": i.rows_unreadable,
                },
                "unreadable_rows": list(i.errors or []),
                "review": list(i.review or []),
                "consent_id": str(i.consent_id),
                "transactions": session.execute(
                    select(func.count()).select_from(Transaction).where(Transaction.import_id == i.id)
                ).scalar_one(),
            }
            for i in session.execute(
                select(StatementImport).where(StatementImport.user_id == user.id).order_by(StatementImport.imported_at)
            ).scalars()
        ],
        "category_rules": [
            {
                "id": str(r.id),
                "match_kind": r.match_kind,
                "match_value": r.match_value,
                "txn_type": r.txn_type,
                "amount_min": None if r.amount_min is None else str(r.amount_min),
                "amount_max": None if r.amount_max is None else str(r.amount_max),
                "category": r.category,
                "hits": r.hits,
                "created_at": _iso(r.created_at),
                "disabled_at": _iso(r.disabled_at),
            }
            for r in session.execute(
                select(UserCategoryRule)
                .where(UserCategoryRule.user_id == user.id)
                .order_by(UserCategoryRule.created_at)
            ).scalars()
        ],
        "subscription_feedback": [
            {
                "subscription_id": str(f.subscription_id),
                "merchant": f.merchant,
                "answer": f.answer,
                "answered_at": _iso(f.answered_at),
                "amount": str(f.amount),
                "cadence": f.cadence,
                "yearly_cost": str(f.yearly_cost),
            }
            for f in session.execute(
                select(SubscriptionFeedback)
                .where(SubscriptionFeedback.user_id == user.id)
                .order_by(SubscriptionFeedback.answered_at)
            ).scalars()
        ],
        "profile_overrides": [
            {"key": o.key, "value": str(o.value), "set_at": _iso(o.set_at)}
            for o in session.execute(
                select(ProfileOverride).where(ProfileOverride.user_id == user.id).order_by(ProfileOverride.key)
            ).scalars()
        ],
        "profile_snapshots": [
            {
                "month": _iso(s.month),
                "reason": s.reason,
                "taken_at": _iso(s.taken_at),
                "figures": s.figures,
                "consent_refs": list(s.consent_refs or []),
            }
            for s in session.execute(
                select(ProfileSnapshot).where(ProfileSnapshot.user_id == user.id).order_by(ProfileSnapshot.taken_at)
            ).scalars()
        ],
        "budget_plan": [
            {"category": b.category, "amount": str(b.amount), "source": b.source, "updated_at": _iso(b.updated_at)}
            for b in session.execute(
                select(BudgetPlan).where(BudgetPlan.user_id == user.id).order_by(BudgetPlan.category)
            ).scalars()
        ],
        "plan_scenarios": [
            {
                "id": str(p.id),
                "name": p.name,
                "scenarios": list(p.scenarios or []),
                "allocate_to": None if p.allocate_to is None else str(p.allocate_to),
                "created_at": _iso(p.created_at),
            }
            for p in session.execute(
                select(PlanScenario).where(PlanScenario.user_id == user.id).order_by(PlanScenario.created_at)
            ).scalars()
        ],
        "nudges": [
            {"kind": n.kind, "key": n.key, "sent_on": _iso(n.sent_on)}
            for n in session.execute(
                select(NudgeLog).where(NudgeLog.user_id == user.id).order_by(NudgeLog.sent_on, NudgeLog.key)
            ).scalars()
        ],
        "signed_in_devices": [
            {"device": s.device, "created_at": _iso(s.created_at), "ended_at": _iso(s.revoked_at)}
            for s in session.execute(select(AuthSession).where(AuthSession.user_id == user.id)).scalars()
        ],
        "audit_entries_about_you": session.execute(
            select(func.count())
            .select_from(AuditLog)
            .where(or_(AuditLog.actor_user_id == user.id, AuditLog.on_behalf_of_user_id == user.id))
        ).scalar_one(),
    }


def delete_account(session: Session, provider: AAProvider, store: ObjectStore, user: User) -> dict[str, int]:
    summary = {
        "consents_revoked": 0,
        "files_deleted": 0,
        "cases_deleted": 0,
        "conversations_deleted": 0,
        "goals_deleted": 0,
        "credit_reports_deleted": 0,
        "imports_deleted": 0,
        "category_rules_deleted": 0,
        "subscription_feedback_deleted": 0,
        "profile_overrides_deleted": 0,
        "profile_snapshots_deleted": 0,
        "budget_plans_deleted": 0,
        "plan_scenarios_deleted": 0,
        "nudges_deleted": 0,
    }
    for consent in session.execute(
        select(AAConsent).where(AAConsent.user_id == user.id, AAConsent.status.in_(("PENDING", "ACTIVE", "PAUSED")))
    ).scalars():
        consent_service.revoke_consent(session, provider, consent, actor_user_id=user.id)
        summary["consents_revoked"] += 1
    # The credit-report consent is Saathi's own record: withdrawing it deletes the reports (audited).
    if (withdrawn := credit_service.revoke_consent(session, user, utcnow())) is not None:
        summary["credit_reports_deleted"] = withdrawn[1]["reports"]
    # Documents this person uploaded into someone else's vault belong to that owner.
    session.execute(
        update(VaultDocument)
        .where(VaultDocument.user_id == user.id, VaultDocument.owner_user_id != user.id)
        .values(user_id=VaultDocument.owner_user_id)
    )
    for document in session.execute(select(VaultDocument).where(VaultDocument.owner_user_id == user.id)).scalars():
        store.delete(document.storage_key)
        summary["files_deleted"] += 1
    for case in session.execute(
        select(Case).where(or_(Case.user_id == user.id, Case.acting_for_user_id == user.id))
    ).scalars():
        session.delete(case)
        summary["cases_deleted"] += 1
    for conversation in session.execute(select(Conversation).where(Conversation.user_id == user.id)).scalars():
        session.delete(conversation)
        summary["conversations_deleted"] += 1
    for goal in session.execute(select(Goal).where(Goal.user_id == user.id)).scalars():
        session.delete(goal)
        summary["goals_deleted"] += 1
    # Statement uploads (C1): the encrypted files go now; the rows, their transactions and accounts, and the learned
    # category rules go with the user (database cascades).
    for upload in session.execute(select(StatementImport).where(StatementImport.user_id == user.id)).scalars():
        store.delete(upload.storage_key)
        summary["imports_deleted"] += 1
    summary["category_rules_deleted"] = int(
        session.execute(
            select(func.count()).select_from(UserCategoryRule).where(UserCategoryRule.user_id == user.id)
        ).scalar_one()
    )
    # Subscription answers (C5) go with the user too (database cascade).
    summary["subscription_feedback_deleted"] = int(
        session.execute(
            select(func.count()).select_from(SubscriptionFeedback).where(SubscriptionFeedback.user_id == user.id)
        ).scalar_one()
    )
    # The profile edits, snapshots, budget plan and saved scenarios (C6, C7) and the nudge record (C8) go with the
    # user (database cascades).
    for key, model in (
        ("profile_overrides_deleted", ProfileOverride),
        ("profile_snapshots_deleted", ProfileSnapshot),
        ("budget_plans_deleted", BudgetPlan),
        ("plan_scenarios_deleted", PlanScenario),
        ("nudges_deleted", NudgeLog),
    ):
        summary[key] = int(
            session.execute(select(func.count()).select_from(model).where(model.user_id == user.id)).scalar_one()
        )
    session.flush()
    append_audit(session, action="privacy.account_deleted", actor_user_id=user.id, payload=summary)
    session.delete(user)
    session.flush()
    return summary
