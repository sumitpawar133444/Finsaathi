"""Credit health (M12): the user's `credit_report` consent, the credit report and Saathi's score estimate.

- The consent is a record Saathi keeps (db.models.UserConsent), not an Account Aggregator consent: the words the
  user agreed to (config/rules/credit.yaml `consent.text`), what the report may be used for (`used_by`), when it
  was given and when it was withdrawn. Every step is audited.
- A report is fetched from the bureau (integrations/bureau) only under an active consent, stored encrypted, and
  fetched again once older than `report_max_age_days`. Withdrawing the consent deletes every report fetched under it.
- The score is core/decision/credit.py (saathi-credit-v1): Saathi's estimate, not a bureau score. Every number in a
  view is a fact with its source: the report (`bureau:<provider>`), Saathi's calculation, or the rule file.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core.decision.credit import (
    ENGINE,
    RULES_SOURCE,
    SCENARIOS,
    CreditScore,
    Scenario,
    credit_rules,
    scenario_label,
    score_report,
    simulate,
)
from core.gateway.audit import append_audit
from core.rules import load_rule_file
from db.models import CreditReport, User, UserConsent
from integrations.bureau.provider import BureauProvider, BureauSubject, CreditReportData

PURPOSE: Final = "credit_report"
HEALTH_USE: Final = "credit_health"
NET_WORTH_USE: Final = "net_worth_liabilities"
CALCULATION: Final = "saathi_calculation"
CONFIG: Final = "saathi_config"


class CreditConsentRequired(Exception):
    """No active credit_report consent covers this use."""


@dataclass(frozen=True)
class ConsentSettings:
    title: str
    text: str
    used_by: tuple[str, ...]
    report_max_age_days: int
    version: str


@lru_cache
def consent_settings() -> ConsentSettings:
    data = load_rule_file("credit")
    spec = data["consent"]
    if spec["purpose"] != PURPOSE:
        raise ValueError(f"credit.yaml consent.purpose must be {PURPOSE!r}")
    return ConsentSettings(
        title=str(spec["title"]),
        text=" ".join(str(spec["text"]).split()),
        used_by=tuple(spec["used_by"]),
        report_max_age_days=int(spec["report_max_age_days"]),
        version=str(data["last_verified"]),
    )


def fact(
    key: str, label: str, value: Any, *, source: str, source_ref: str, observed_at: datetime | date | str
) -> dict[str, Any]:
    when = observed_at if isinstance(observed_at, str) else observed_at.isoformat()
    return {
        "key": key,
        "label": label,
        "value": str(value) if isinstance(value, Decimal) else value,
        "source": source,
        "source_ref": source_ref,
        "observed_at": when,
    }


# --- consent --------------------------------------------------------------------------------------------------


def active_consent(session: Session, user_id: uuid.UUID) -> UserConsent | None:
    return session.execute(
        select(UserConsent)
        .where(UserConsent.user_id == user_id, UserConsent.purpose == PURPOSE, UserConsent.revoked_at.is_(None))
        .order_by(UserConsent.granted_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def consent_for(session: Session, user_id: uuid.UUID, use: str) -> UserConsent | None:
    """The active consent if it allows `use` (purpose limitation, as the AA templates' used_by)."""
    consent = active_consent(session, user_id)
    return consent if consent is not None and use in consent.used_by else None


def grant_consent(session: Session, user: User, now: datetime) -> tuple[UserConsent, bool]:
    """The user's active consent, creating it if there is none. True when it was created now."""
    existing = active_consent(session, user.id)
    if existing is not None:
        return existing, False
    settings = consent_settings()
    consent = UserConsent(
        id=uuid.uuid4(),
        user_id=user.id,
        purpose=PURPOSE,
        text=settings.text,
        used_by=list(settings.used_by),
        text_version=settings.version,
        granted_at=now,
    )
    session.add(consent)
    session.flush()
    append_audit(
        session,
        action="credit.consent_granted",
        actor_user_id=user.id,
        payload={"consent": consent.id, "purpose": PURPOSE, "used_by": settings.used_by, "version": settings.version},
    )
    return consent, True


def reports_held(session: Session, consent_id: uuid.UUID) -> int:
    return int(
        session.execute(
            select(func.count()).select_from(CreditReport).where(CreditReport.consent_id == consent_id)
        ).scalar_one()
    )


def revoke_consent(session: Session, user: User, now: datetime) -> tuple[UserConsent, dict[str, int]] | None:
    """Withdraw the active consent and delete every report fetched under it. None if there is no active consent."""
    consent = active_consent(session, user.id)
    if consent is None:
        return None
    deleted = {"reports": reports_held(session, consent.id)}
    session.execute(delete(CreditReport).where(CreditReport.consent_id == consent.id))
    consent.revoked_at = now
    session.flush()
    append_audit(
        session,
        action="credit.consent_revoked",
        actor_user_id=user.id,
        payload={"consent": consent.id, "deleted": deleted},
    )
    return consent, deleted


def consent_view(consent: UserConsent) -> dict[str, Any]:
    return {
        "id": str(consent.id),
        "purpose": consent.purpose,
        "title": consent_settings().title,
        "text": consent.text,
        "used_by": list(consent.used_by),
        "text_version": consent.text_version,
        "granted_at": consent.granted_at.isoformat(),
        "revoked_at": consent.revoked_at.isoformat() if consent.revoked_at else None,
    }


# --- reports --------------------------------------------------------------------------------------------------


def latest_report(session: Session, consent: UserConsent) -> CreditReport | None:
    return session.execute(
        select(CreditReport)
        .where(CreditReport.consent_id == consent.id)
        .order_by(CreditReport.fetched_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def fetch_report(
    session: Session, user: User, consent: UserConsent, provider: BureauProvider, now: datetime
) -> CreditReport | None:
    """Fetch the report under `consent` and keep only this copy. None when the bureau has no record."""
    if consent.revoked_at is not None or consent.user_id != user.id:
        raise CreditConsentRequired("The credit report consent is not active.")
    tool = f"bureau.{provider.name}.fetch_report"
    report = provider.fetch_report(BureauSubject(phone=user.phone, name=user.name, dob=user.dob), purpose=HEALTH_USE)
    session.execute(delete(CreditReport).where(CreditReport.consent_id == consent.id))
    if report is None:
        append_audit(
            session, action="credit.no_record", actor_user_id=user.id, tool=tool, payload={"consent": consent.id}
        )
        session.flush()
        return None
    row = CreditReport(
        id=uuid.uuid4(),
        user_id=user.id,
        consent_id=consent.id,
        provider=provider.name,
        report_ref=report.report_id,
        as_of=report.as_of,
        payload=report.model_dump(mode="json"),
        fetched_at=now,
        source=f"bureau:{provider.name}",
        source_ref=f"credit_report:{report.report_id}",
        observed_at=now,
    )
    session.add(row)
    session.flush()
    append_audit(
        session,
        action="credit.report_fetched",
        actor_user_id=user.id,
        tool=tool,
        payload={
            "consent": consent.id,
            "report": report.report_id,
            "as_of": report.as_of,
            "synthetic": report.synthetic,
        },
    )
    return row


def is_stale(row: CreditReport, now: datetime) -> bool:
    return row.fetched_at + timedelta(days=consent_settings().report_max_age_days) < now


def current_report(
    session: Session, user: User, provider: BureauProvider | None, now: datetime, *, use: str
) -> tuple[UserConsent, CreditReport | None]:
    """The report for `use`, fetched again when missing or stale (with a provider). Raises CreditConsentRequired."""
    consent = consent_for(session, user.id, use)
    if consent is None:
        raise CreditConsentRequired(PURPOSE)
    row = latest_report(session, consent)
    if provider is not None and (row is None or is_stale(row, now)):
        row = fetch_report(session, user, consent, provider, now)
    if row is not None:
        append_audit(
            session,
            action="credit.report_read",
            actor_user_id=user.id,
            payload={"consent": consent.id, "report": row.report_ref, "use": use},
        )
    return consent, row


def report_of(row: CreditReport) -> CreditReportData:
    return CreditReportData.model_validate(row.payload)


# --- views ----------------------------------------------------------------------------------------------------


def _score_facts(score: CreditScore, prefix: str, now: datetime) -> list[dict[str, Any]]:
    rules = credit_rules()
    facts = [
        fact(
            f"{prefix}score",
            f"Saathi's credit score estimate ({rules.model}), not a bureau score",
            score.score,
            source=CALCULATION,
            source_ref=f"{ENGINE}:score_report ({rules.model}, {RULES_SOURCE})",
            observed_at=now,
        )
    ]
    facts += [
        fact(
            f"{prefix}factor_{factor.id}",
            f"{factor.label}: points of {factor.max_points}",
            factor.points,
            source=CALCULATION,
            source_ref=f"{ENGINE}:score_report#{factor.id}",
            observed_at=now,
        )
        for factor in score.factors
    ]
    return facts


def _factor_view(score: CreditScore) -> list[dict[str, Any]]:
    return [
        {
            "id": f.id,
            "label": f.label,
            "value": f.value,
            "points": str(f.points),
            "max_points": f.max_points,
            "status": f.status,
            "detail": f.detail,
            "tip": f.tip,
            "measure": f.measure,
        }
        for f in score.factors
    ]


def _report_facts(row: CreditReport, report: CreditReportData) -> list[dict[str, Any]]:
    source, observed = row.source, row.fetched_at
    ref = f"credit_reports/{row.id}"
    facts = []
    for account in report.accounts:
        where = f"{ref}#accounts/{account.account_id}"
        facts.append(
            fact(
                f"account_{account.account_id}_outstanding",
                f"{account.lender} ({account.type.replace('_', ' ')}): outstanding",
                account.outstanding,
                source=source,
                source_ref=where,
                observed_at=observed,
            )
        )
        if account.limit is not None:
            facts.append(
                fact(
                    f"account_{account.account_id}_limit",
                    f"{account.lender}: card limit",
                    account.limit,
                    source=source,
                    source_ref=where,
                    observed_at=observed,
                )
            )
    facts += [
        fact(
            "late_payments",
            "Late payments on the report",
            len(report.payment_history.late_payments),
            source=source,
            source_ref=f"{ref}#payment_history",
            observed_at=observed,
        ),
        fact(
            "enquiries_6m",
            "Credit enquiries in the last 6 months",
            report.enquiries_6m,
            source=source,
            source_ref=f"{ref}#enquiries_6m",
            observed_at=observed,
        ),
    ]
    rules = credit_rules()
    facts += [
        fact(
            f"weight_{factor_id}",
            f"Most points for {factor_id.replace('_', ' ')}",
            points,
            source=CONFIG,
            source_ref=f"{RULES_SOURCE}:factors.{factor_id}.max_points",
            observed_at=rules.last_verified,
        )
        for factor_id, points in rules.max_points.items()
    ]
    return facts


def report_summary(row: CreditReport, report: CreditReportData) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "report_id": report.report_id,
        "bureau": report.bureau,
        "provider": row.provider,
        "synthetic": report.synthetic,
        "as_of": report.as_of.isoformat(),
        "fetched_at": row.fetched_at.isoformat(),
        "accounts": [
            {
                "account_id": a.account_id,
                "type": a.type,
                "lender": a.lender,
                "secured": a.secured,
                "status": a.status,
                "opened": a.opened.isoformat(),
                "closed": a.closed.isoformat() if a.closed else None,
                "limit": None if a.limit is None else str(a.limit),
                "sanctioned": None if a.sanctioned is None else str(a.sanctioned),
                "outstanding": str(a.outstanding),
                "emi": None if a.emi is None else str(a.emi),
            }
            for a in report.accounts
        ],
        "payment_history": {
            "on_time_payments": report.payment_history.on_time_payments,
            "late_payments": [late.model_dump() for late in report.payment_history.late_payments],
        },
        "enquiries_6m": report.enquiries_6m,
        "new_accounts_6m": report.new_accounts_6m,
    }


def _header() -> dict[str, Any]:
    rules = credit_rules()
    return {
        "model": rules.model,
        "label": rules.label,
        "disclaimer": rules.disclaimer,
        "scale": {"min": rules.scale_min, "max": rules.scale_max},
        "rules_source": RULES_SOURCE,
    }


def credit_view(consent: UserConsent, row: CreditReport | None, now: datetime) -> dict[str, Any]:
    view: dict[str, Any] = {**_header(), "consent": consent_view(consent)}
    if row is None:
        return {
            **view,
            "status": "no_record",
            "score": None,
            "band": None,
            "band_label": None,
            "factors": [],
            "report": None,
            "simulations": [],
            "facts": [],
        }
    report = report_of(row)
    score = score_report(report)
    return {
        **view,
        "status": "ok",
        "score": score.score,
        "band": score.band,
        "band_label": score.label,
        "utilisation": None if score.utilisation is None else str(score.utilisation.quantize(Decimal("0.0001"))),
        "factors": _factor_view(score),
        "report": report_summary(row, report),
        "simulations": [{"scenario": s, "label": scenario_label(s)} for s in SCENARIOS],
        "facts": [*_score_facts(score, "", now), *_report_facts(row, report)],
    }


def simulate_view(consent: UserConsent, row: CreditReport, scenario: Scenario, now: datetime) -> dict[str, Any]:
    report = report_of(row)
    before = score_report(report)
    after = score_report(simulate(report, scenario))
    changed = [
        {
            "id": b.id,
            "label": b.label,
            "before": str(b.points),
            "after": str(a.points),
            "change": str(a.points - b.points),
        }
        for b, a in zip(before.factors, after.factors, strict=True)
        if a.points != b.points
    ]
    change = after.score - before.score
    return {
        **_header(),
        "scenario": scenario,
        "label": scenario_label(scenario),
        "before": {"score": before.score, "band": before.band, "band_label": before.label},
        "after": {
            "score": after.score,
            "band": after.band,
            "band_label": after.label,
            "factors": _factor_view(after),
        },
        "change": change,
        "changed_factors": changed,
        "report_id": report.report_id,
        "facts": [
            *_score_facts(before, "before_", now),
            *_score_facts(after, "after_", now),
            fact(
                "change",
                "Change in Saathi's estimate",
                change,
                source=CALCULATION,
                source_ref=f"{ENGINE}:simulate({scenario}) then score_report",
                observed_at=now,
            ),
            *_report_facts(row, report),
        ],
    }


def liabilities_from(row: CreditReport) -> list[dict[str, Any]]:
    """Loans and card dues on the report, for net worth (only under a consent whose used_by allows it)."""
    report = report_of(row)
    return [
        {
            "account_id": a.account_id,
            "type": a.type,
            "lender": a.lender,
            "outstanding": a.outstanding,
            "emi": a.emi,
            "source": row.source,
            "source_ref": f"credit_reports/{row.id}#accounts/{a.account_id}",
            "observed_at": row.fetched_at,
        }
        for a in report.accounts
        if a.status == "active" and a.outstanding > 0
    ]
