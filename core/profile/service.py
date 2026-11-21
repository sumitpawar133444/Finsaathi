"""The living financial profile and the budget plan (FinSaathi Coach C6, docs/COACH_BUILD_PLAN.md).

Data, consent first (AGENTS rule 4), only through the existing consent-scoped paths:
- income, fixed costs, variable spending, EMIs and bank balances: account data under the `insights` consent
  (purpose spending_insights), else the `what_if` consent (cashflow_what_if), with the user's statement uploads
  whose own `statement_import` consent lists that purpose (core.signals.context.load_finance). One purpose is used,
  so an account shared under both consents is never counted twice;
- net worth: through the gateway tool aa.fetch_holdings under the `net_worth` consent (core/insights/service.py);
- loans outstanding: the credit report, only under a credit_report consent whose used_by allows
  `net_worth_liabilities` (core/insights/net_worth.py, audited);
- goals (M10), and the user's own edits (`profile_overrides`), which win over computed figures.
What is missing goes in `needs`; nothing is guessed. The figures are core/signals/profile.py's; every number shown
has a fact with its source.

Snapshots (`profile_snapshots`): one a month (the daily signals job), after each statement upload and after an
edit; kept `snapshots.keep_months` months. Each names the consents its data came from and is deleted once any of
them is revoked or ends (checked on every read, by the daily job and when an upload or consent goes).

Budget plan (`budget_plans`): a monthly amount per variable-spending category. Without saved rows it is the default
from the 3-month averages (core/decision/budget.py); the check against the profile adds a warning fact when income
- fixed costs - plan - goal contributions is below zero.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from core.assistant.replies import load_replies
from core.clock import IST
from core.credit import service as credit
from core.decision import budget as budget_engine
from core.decision.goals import add_months
from core.gateway.audit import append_audit
from core.gateway.internal_tools import INSIGHTS_PURPOSE, NET_WORTH_PURPOSE, WHAT_IF_PURPOSE
from core.goals.service import goal_facts, list_goals, numbers_of
from core.insights import service as insights
from core.insights.net_worth import liability_lines
from core.insights.views import fact
from core.money import format_inr
from core.signals import profile as engine
from core.signals.context import Evidence, UserFinance, consents_for, import_ids_for, load_finance
from core.signals.net_worth import LiabilityLine
from core.transactions.service import category_labels
from db.models import (
    AAConsent,
    BudgetPlan,
    Goal,
    ProfileOverride,
    ProfileSnapshot,
    StatementImport,
    User,
    UserConsent,
)

USER_INPUT: Final = "user_input"
CALCULATION: Final = "saathi_calculation"
CONFIG: Final = "saathi_config"
# The purposes the profile may read account data for, in order of preference.
PROFILE_PURPOSES: Final = (INSIGHTS_PURPOSE, WHAT_IF_PURPOSE)
TEMPLATES: Final = {INSIGHTS_PURPOSE: insights.INSIGHTS_TEMPLATE, WHAT_IF_PURPOSE: insights.WHAT_IF_TEMPLATE}
OVERRIDE_KEYS: Final = ("income", "rent", "emergency_fund_target_months")
RENT: Final = "rent"
MONTH_FORMAT: Final = "%Y-%m"


class ProfileError(Exception):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.status = status


def category_label(category: str) -> dict[str, str]:
    known = category_labels().get(category)
    if known:
        return known
    text = category.replace("_", " ").capitalize()
    return {"en": text, "hi": text, "mr": text}


def _q(value: Decimal) -> Decimal:
    return value.quantize(engine.CENT)


# --- where the data comes from --------------------------------------------------------------------------------


@dataclass(frozen=True)
class DataSource:
    purpose: str | None
    aa_consents: tuple[uuid.UUID, ...]
    upload_consents: tuple[uuid.UUID, ...]

    @property
    def template(self) -> str | None:
        return TEMPLATES.get(self.purpose) if self.purpose else None


def data_source(session: Session, user_id: uuid.UUID) -> DataSource:
    """The first profile purpose with an active AA consent or a consented upload."""
    for purpose in PROFILE_PURPOSES:
        aa = consents_for(session, user_id, purpose)
        imports = import_ids_for(session, user_id, [purpose])
        if aa or imports:
            uploads = (
                session.execute(select(StatementImport.consent_id).where(StatementImport.id.in_(imports)))
                .scalars()
                .all()
            )
            return DataSource(purpose, tuple(aa), tuple(sorted(set(uploads), key=str)))
    return DataSource(None, (), ())


@dataclass(frozen=True)
class Override:
    value: Decimal
    set_at: datetime


def overrides_for(session: Session, user_id: uuid.UUID) -> dict[str, Override]:
    rows = session.execute(select(ProfileOverride).where(ProfileOverride.user_id == user_id)).scalars()
    return {row.key: Override(row.value, row.set_at) for row in rows}


# --- the profile ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FixedCost:
    id: str
    label: str
    category: str
    amount: Decimal
    usual_day: int | None
    evidence: Evidence | None


@dataclass
class Profile:
    user: User
    now: datetime
    source: DataSource
    finance: UserFinance | None
    figures: engine.ProfileFigures | None
    overrides: dict[str, Override]
    goals: list[Goal]
    net_worth: dict[str, Any] | None
    liabilities: list[LiabilityLine] | None
    credit_consent: uuid.UUID | None
    needs: list[dict[str, Any]] = field(default_factory=list)

    @property
    def today(self) -> date:
        return self.now.astimezone(IST).date()

    @property
    def has_data(self) -> bool:
        return self.figures is not None and self.figures.has_data

    @property
    def observed(self) -> datetime:
        if self.finance is not None and self.finance.accounts:
            return max(a.evidence.observed_at for a in self.finance.accounts)
        return self.now

    @property
    def income(self) -> Decimal | None:
        if "income" in self.overrides:
            return self.overrides["income"].value
        if self.has_data and self.figures is not None:
            return self.figures.average_income
        return None

    @property
    def fixed_costs(self) -> list[FixedCost]:
        lines = []
        if self.has_data and self.figures is not None:
            lines = [
                FixedCost(
                    id=str(line.stream.group_id),
                    label=line.label,
                    category=line.category,
                    amount=line.amount,
                    usual_day=line.stream.day,
                    evidence=line.stream.evidence,
                )
                for line in self.figures.fixed
            ]
        if RENT in self.overrides:
            lines = [line for line in lines if line.category != RENT]
            lines.insert(0, FixedCost("override:rent", "Rent", RENT, _q(self.overrides[RENT].value), None, None))
        return lines

    @property
    def fixed_by_category(self) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = {}
        for line in self.fixed_costs:
            totals[line.category] = totals.get(line.category, Decimal(0)) + line.amount
        return dict(sorted(totals.items(), key=lambda item: (-item[1], item[0])))

    @property
    def fixed_total(self) -> Decimal:
        return _q(sum(self.fixed_by_category.values(), Decimal(0)))

    @property
    def variable(self) -> dict[str, Decimal]:
        return dict(self.figures.variable_by_category) if self.has_data and self.figures is not None else {}

    @property
    def variable_total(self) -> Decimal:
        return _q(sum(self.variable.values(), Decimal(0)))

    @property
    def liquid(self) -> Decimal | None:
        return self.figures.liquid if self.has_data and self.figures is not None else None

    @property
    def essential(self) -> Decimal:
        return engine.essential_spend(
            self.fixed_by_category, self.variable, engine.profile_rules().essential_categories
        )

    @property
    def emergency_months(self) -> Decimal | None:
        return None if self.liquid is None else engine.emergency_months(self.liquid, self.essential)

    @property
    def target_months(self) -> Decimal:
        found = self.overrides.get("emergency_fund_target_months")
        return found.value if found else engine.profile_rules().target_months_default

    @property
    def active_goals(self) -> list[Goal]:
        return [g for g in self.goals if g.status == "active"]

    @property
    def goal_contributions(self) -> Decimal:
        return _q(sum((g.monthly_contribution or Decimal(0) for g in self.active_goals), Decimal(0)))

    @property
    def free_cash(self) -> Decimal | None:
        if self.income is None:
            return None
        return engine.free_cash(self.income, self.fixed_total, self.variable_total)

    def consent_refs(self, session: Session) -> list[str]:
        """The consents this profile's data came from (a snapshot of it lives only as long as all of them)."""
        refs = [f"aa:{c}" for c in self.source.aa_consents] + [f"user:{c}" for c in self.source.upload_consents]
        if self.net_worth is not None:
            refs += [f"aa:{c}" for c in consents_for(session, self.user.id, NET_WORTH_PURPOSE)]
        if self.liabilities is not None and self.credit_consent is not None:
            refs.append(f"user:{self.credit_consent}")
        return sorted(set(refs))


def build_profile(session: Session, user: User, now: datetime, *, with_net_worth: bool = True) -> Profile:
    source = data_source(session, user.id)
    finance = load_finance(session, user.id, source.purpose) if source.purpose else None
    today = now.astimezone(IST).date()
    figures = engine.compute_figures(finance, today) if finance is not None else None
    net_worth: dict[str, Any] | None = None
    liabilities: list[LiabilityLine] | None = None
    if with_net_worth:
        view = insights.net_worth_for(session, user)
        net_worth = None if isinstance(view, insights.NeedsConsent) else view
        liabilities = liability_lines(session, user, now)
    consent = credit.consent_for(session, user.id, credit.NET_WORTH_USE)
    profile = Profile(
        user=user,
        now=now,
        source=source,
        finance=finance,
        figures=figures,
        overrides=overrides_for(session, user.id),
        goals=list_goals(session, user),
        net_worth=net_worth,
        liabilities=liabilities,
        credit_consent=consent.id if consent is not None else None,
    )
    profile.needs = _needs(profile, with_net_worth)
    return profile


def _needs(profile: Profile, with_net_worth: bool) -> list[dict[str, Any]]:
    needs: list[dict[str, Any]] = []
    if profile.source.purpose is None:
        needs.append(
            {
                "key": "account_data",
                "needs_consent": insights.INSIGHTS_TEMPLATE,
                "reason": "Give the insights consent or upload a statement so Saathi can work out your income and "
                "spending.",
            }
        )
    elif not profile.has_data:
        needs.append({"key": "account_data", "reason": "No account data under your consent yet."})
    if profile.income is None:
        needs.append({"key": "income", "reason": "Saathi doesn't know your monthly income yet. You can enter it."})
    if with_net_worth and profile.net_worth is None:
        needs.append(
            {
                "key": "net_worth",
                "needs_consent": insights.NET_WORTH_TEMPLATE,
                "reason": "Net worth needs the net-worth consent.",
            }
        )
    if with_net_worth and profile.liabilities is None:
        needs.append(
            {
                "key": "liabilities",
                "needs_consent": credit.PURPOSE,
                "reason": "Loans outstanding come from your credit report, which needs its own consent.",
            }
        )
    if not any(g.target_date for g in profile.active_goals):
        needs.append({"key": "goals", "reason": "Add a goal with a target date to plan for it."})
    return needs


# --- the view -------------------------------------------------------------------------------------------------


def _calc(key: str, label: str, value: Any, ref: str, observed: datetime) -> dict[str, Any]:
    return fact(key, label, value, source=CALCULATION, source_ref=f"{engine.ENGINE}:{ref}", observed_at=observed)


def _data_source(profile: Profile) -> str:
    if profile.figures is None or not profile.figures.sources:
        return CALCULATION
    return ", ".join(profile.figures.sources)


def _masked(profile: Profile) -> str:
    accounts = profile.finance.accounts if profile.finance is not None else ()
    return ", ".join(sorted(a.masked_number for a in accounts))


def _window_text(figures: engine.ProfileFigures) -> str:
    return f"{figures.window[0].isoformat()}..{figures.window[1].isoformat()}"


def _override_fact(profile: Profile, key: str, label: str) -> dict[str, Any]:
    found = profile.overrides[key]
    return fact(
        f"override_{key}",
        label,
        found.value,
        source=USER_INPUT,
        source_ref=f"profile_overrides/{key}",
        observed_at=found.set_at,
    )


def profile_facts(profile: Profile) -> list[dict[str, Any]]:
    rules = engine.profile_rules()
    observed = profile.observed
    figures = profile.figures if profile.has_data else None
    facts: list[dict[str, Any]] = [
        fact(
            "average_months",
            "Months averaged",
            rules.average_months,
            source=CONFIG,
            source_ref=f"{engine.RULES_SOURCE}:average_months",
            observed_at=rules.last_verified,
        )
    ]
    if figures is not None:
        span = f"{_window_text(figures)}, accounts {_masked(profile)}"
        facts.append(
            fact(
                "average_income",
                "Average monthly income (credits that are not transfers, refunds or interest)",
                figures.average_income,
                source=_data_source(profile),
                source_ref=(
                    f"{engine.ENGINE}:compute_figures#average_income ({figures.income_transactions} credits over "
                    f"{span} / {figures.months} months)"
                ),
                observed_at=observed,
            )
        )
        facts += [
            fact(
                f"salary_{s.group_id}", f"Salary from {s.counterparty or 'employer'}", s.amount, **s.evidence.as_dict()
            )
            for s in figures.salary_streams
        ]
        for name, amount in figures.variable_by_category.items():
            facts.append(
                fact(
                    f"variable_{name}",
                    f"Average monthly spending on {category_label(name)['en'].lower()}",
                    amount,
                    source=_data_source(profile),
                    source_ref=(
                        f"{engine.ENGINE}:compute_figures#variable ({figures.variable_counts[name]} debits over "
                        f"{span} / {figures.months} months)"
                    ),
                    observed_at=observed,
                )
            )
        facts.append(
            fact(
                "liquid",
                "Bank balances",
                figures.liquid,
                source=_data_source(profile),
                source_ref=f"latest balances of accounts {_masked(profile)}",
                observed_at=observed,
            )
        )
        facts += [
            fact(f"emi_{s.group_id}", f"EMI to {s.counterparty or 'lender'}", s.amount, **s.evidence.as_dict())
            for s in figures.emis
        ]
        if figures.emis:
            facts.append(
                _calc("monthly_emis", "EMIs a month", figures.monthly_emis, "ProfileFigures.monthly_emis", observed)
            )
    for key, label in (("income", "Monthly income you entered"), (RENT, "Monthly rent you entered")):
        if key in profile.overrides:
            facts.append(_override_fact(profile, key, label))
    if profile.income is not None:
        ref = "profile_overrides/income" if "income" in profile.overrides else "compute_figures#average_income"
        facts.append(
            fact(
                "income",
                "Monthly income used",
                profile.income,
                source=USER_INPUT if "income" in profile.overrides else CALCULATION,
                source_ref=ref if "income" in profile.overrides else f"{engine.ENGINE}:{ref}",
                observed_at=profile.overrides["income"].set_at if "income" in profile.overrides else observed,
            )
        )
    for line in profile.fixed_costs:
        if line.evidence is not None:
            facts.append(
                fact(f"fixed_{line.id}", f"{line.label} (usual amount)", line.amount, **line.evidence.as_dict())
            )
    facts.append(
        _calc("fixed_total", "Fixed costs a month", profile.fixed_total, "recurring debits by category", observed)
    )
    facts.append(
        _calc(
            "variable_total",
            "Variable spending a month",
            profile.variable_total,
            "compute_figures#variable (sum of categories)",
            observed,
        )
    )
    facts.append(
        _calc(
            "essential_monthly",
            "Essential spending a month",
            profile.essential,
            f"essential_spend ({engine.RULES_SOURCE}:essential_categories)",
            observed,
        )
    )
    if profile.free_cash is not None:
        facts.append(
            _calc("free_cash", "Left each month (income - fixed - variable)", profile.free_cash, "free_cash", observed)
        )
    if profile.emergency_months is not None:
        facts.append(
            _calc(
                "emergency_months",
                "Months of essential spending your bank balance covers",
                profile.emergency_months,
                "emergency_months (bank balances / essential spending)",
                observed,
            )
        )
    if "emergency_fund_target_months" in profile.overrides:
        facts.append(_override_fact(profile, "emergency_fund_target_months", "Emergency fund target (months)"))
    else:
        facts.append(
            fact(
                "emergency_fund_target_months",
                "Emergency fund target (months)",
                profile.target_months,
                source=CONFIG,
                source_ref=f"{engine.RULES_SOURCE}:emergency_fund.target_months_default",
                observed_at=rules.last_verified,
            )
        )
    target = engine.fund_target(profile.essential, profile.target_months)
    facts.append(_calc("emergency_fund_target", "Emergency fund target", target, "fund_target", observed))
    if profile.liquid is not None:
        facts.append(
            _calc("emergency_fund_gap", "Still to build", engine.fund_gap(profile.liquid, target), "fund_gap", observed)
        )
    if profile.liabilities is not None:
        facts += [
            fact(
                f"liability_{line.account_id}",
                f"{line.lender}: outstanding",
                line.outstanding,
                **line.evidence.as_dict(),
            )
            for line in profile.liabilities
        ]
    if profile.net_worth is not None:
        facts += [
            {**f, "key": f"net_worth_{f['key']}"}
            for f in profile.net_worth["facts"]
            if f["key"] in ("total_assets", "total_liabilities", "net_worth", "liquid")
        ]
    for goal in profile.goals:
        numbers = numbers_of(goal, profile.today)
        facts += [{**f, "key": f"goal_{goal.id}_{f['key']}"} for f in goal_facts(goal, numbers, profile.now)]
    if profile.active_goals:
        facts.append(
            fact(
                "goal_contributions",
                "Put towards goals each month",
                profile.goal_contributions,
                source=USER_INPUT,
                source_ref="goals#monthly_contribution (active goals)",
                observed_at=max(g.updated_at for g in profile.active_goals),
            )
        )
    return facts


def _figure(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def profile_view(profile: Profile) -> dict[str, Any]:
    figures = profile.figures if profile.has_data else None
    target = engine.fund_target(profile.essential, profile.target_months)
    liabilities = profile.liabilities
    view: dict[str, Any] = {
        "as_of": profile.today.isoformat(),
        "window": None
        if figures is None
        else {"from": figures.window[0].isoformat(), "to": figures.window[1].isoformat(), "months": figures.months},
        "data_source": {
            "purpose": profile.source.purpose,
            "template": profile.source.template,
            "aa_consents": len(profile.source.aa_consents),
            "statement_uploads": len(profile.source.upload_consents),
        },
        "income": {
            "monthly": _figure(profile.income),
            "source": None if profile.income is None else (USER_INPUT if "income" in profile.overrides else "computed"),
            "average_credits": None if figures is None else str(figures.average_income),
            "salary_streams": []
            if figures is None
            else [
                {"id": str(s.group_id), "label": s.counterparty, "amount": str(s.amount), "usual_day": s.day}
                for s in figures.salary_streams
            ],
            "override": _figure(profile.overrides["income"].value) if "income" in profile.overrides else None,
        },
        "fixed_costs": {
            "monthly_total": str(profile.fixed_total),
            "by_category": [
                {
                    "category": name,
                    "label": category_label(name),
                    "amount": str(amount),
                    "source": USER_INPUT if name == RENT and RENT in profile.overrides else "computed",
                    "items": [
                        {
                            "id": line.id,
                            "label": line.label,
                            "amount": str(line.amount),
                            "usual_day": line.usual_day,
                            "fact_key": f"fixed_{line.id}" if line.evidence else f"override_{RENT}",
                        }
                        for line in profile.fixed_costs
                        if line.category == name
                    ],
                }
                for name, amount in profile.fixed_by_category.items()
            ],
        },
        "variable_spending": {
            "monthly_total": str(profile.variable_total),
            "by_category": [
                {
                    "category": name,
                    "label": category_label(name),
                    "amount": str(amount),
                    "transactions": figures.variable_counts[name] if figures else 0,
                    "fact_key": f"variable_{name}",
                }
                for name, amount in profile.variable.items()
            ],
        },
        "free_cash": _figure(profile.free_cash),
        "emergency_fund": {
            "liquid": _figure(profile.liquid),
            "essential_monthly": str(profile.essential),
            "months": _figure(profile.emergency_months),
            "target_months": str(profile.target_months),
            "target_source": USER_INPUT if "emergency_fund_target_months" in profile.overrides else CONFIG,
            "target_amount": str(target),
            "gap": None if profile.liquid is None else str(engine.fund_gap(profile.liquid, target)),
        },
        "debts": {
            "monthly_emis": None if figures is None else str(figures.monthly_emis),
            "emis": []
            if figures is None
            else [
                {"id": str(s.group_id), "lender": s.counterparty, "amount": str(s.amount), "usual_day": s.day}
                for s in figures.emis
            ],
            "liabilities": None
            if liabilities is None
            else [
                {
                    "kind": line.kind,
                    "lender": line.lender,
                    "account_id": line.account_id,
                    "outstanding": str(line.outstanding),
                    "emi": None if line.emi is None else str(line.emi),
                }
                for line in liabilities
            ],
            "total_outstanding": None
            if liabilities is None
            else str(_q(sum((line.outstanding for line in liabilities), Decimal(0)))),
        },
        "goals": [_goal_view(goal, profile) for goal in profile.goals],
        "goal_contributions": str(profile.goal_contributions),
        "net_worth": None
        if profile.net_worth is None
        else {
            key: profile.net_worth[key] for key in ("as_of", "total_assets", "total_liabilities", "net_worth", "liquid")
        },
        "overrides": {
            key: {"value": str(found.value), "set_at": found.set_at.isoformat()}
            for key, found in sorted(profile.overrides.items())
        },
        "needs": profile.needs,
        "rules": {"source": engine.RULES_SOURCE, "last_verified": engine.profile_rules().last_verified},
        "facts": profile_facts(profile),
    }
    return view


def _goal_view(goal: Goal, profile: Profile) -> dict[str, Any]:
    numbers = numbers_of(goal, profile.today)
    return {
        "id": str(goal.id),
        "name": goal.name,
        "type": goal.type,
        "priority": goal.priority,
        "status": goal.status,
        "target_amount": str(goal.target_amount),
        "target_date": goal.target_date.isoformat() if goal.target_date else None,
        "current_savings": str(goal.current_savings),
        "monthly_contribution": _figure(goal.monthly_contribution),
        "required_monthly": _figure(numbers.required_monthly),
        "expected_completion": numbers.expected_completion.isoformat() if numbers.expected_completion else None,
        "on_track": numbers.on_track,
    }


# --- edits ----------------------------------------------------------------------------------------------------


def set_overrides(session: Session, user: User, changes: Mapping[str, Decimal | None], now: datetime) -> list[str]:
    """Sets (or with None, removes) the user's own figures; returns the keys changed. Audited."""
    rules = engine.profile_rules()
    unknown = set(changes) - set(OVERRIDE_KEYS)
    if unknown:
        raise ProfileError(f"Unknown profile fields: {', '.join(sorted(unknown))}.")
    existing = {
        row.key: row
        for row in session.execute(select(ProfileOverride).where(ProfileOverride.user_id == user.id)).scalars()
    }
    changed = []
    for key, value in changes.items():
        row = existing.get(key)
        if value is None:
            if row is not None:
                session.delete(row)
                changed.append(key)
            continue
        if key == "emergency_fund_target_months":
            if not rules.target_months_min <= value <= rules.target_months_max:
                raise ProfileError(
                    f"The emergency fund target must be {rules.target_months_min} to {rules.target_months_max} months."
                )
        elif not 0 <= value <= rules.override_max_amount:
            raise ProfileError(f"Amounts can be up to {format_inr(rules.override_max_amount)}.")
        amount = Decimal(value).quantize(engine.CENT)
        if row is None:
            session.add(ProfileOverride(user_id=user.id, key=key, value=amount, set_at=now))
        else:
            row.value, row.set_at = amount, now
        changed.append(key)
    session.flush()
    if changed:
        append_audit(session, action="profile.updated", actor_user_id=user.id, payload={"fields": sorted(changed)})
    return changed


# --- snapshots ------------------------------------------------------------------------------------------------


def snapshot_figures(profile: Profile) -> dict[str, Any]:
    figures = profile.figures if profile.has_data else None
    return {
        "income": _figure(profile.income),
        "fixed_by_category": {k: str(v) for k, v in profile.fixed_by_category.items()},
        "variable_by_category": {k: str(v) for k, v in profile.variable.items()},
        "liquid": _figure(profile.liquid),
        "essential": str(profile.essential),
        "emergency_fund_months": _figure(profile.emergency_months),
        "target_months": str(profile.target_months),
        "monthly_emis": None if figures is None else str(figures.monthly_emis),
        "net_worth": None if profile.net_worth is None else profile.net_worth.get("net_worth"),
        "window": None if figures is None else [figures.window[0].isoformat(), figures.window[1].isoformat()],
    }


def _month_of(day: date) -> date:
    return day.replace(day=1)


def take_snapshot(session: Session, user: User, now: datetime, reason: str) -> ProfileSnapshot | None:
    """Stores the profile's figures now; nothing without account data. Old snapshots are pruned."""
    purge_snapshots(session, user.id)
    profile = build_profile(session, user, now)
    if not profile.has_data:
        return None
    row = ProfileSnapshot(
        user_id=user.id,
        month=_month_of(profile.today),
        reason=reason,
        taken_at=now,
        figures=snapshot_figures(profile),
        consent_refs=profile.consent_refs(session),
    )
    session.add(row)
    keep_from = add_months(_month_of(profile.today), -(engine.profile_rules().keep_months - 1))
    session.execute(
        delete(ProfileSnapshot).where(ProfileSnapshot.user_id == user.id, ProfileSnapshot.month < keep_from)
    )
    session.flush()
    return row


def ensure_monthly_snapshot(session: Session, user: User, now: datetime) -> ProfileSnapshot | None:
    """This month's snapshot, taken if there is none yet (the daily signals job)."""
    purge_snapshots(session, user.id)
    month = _month_of(now.astimezone(IST).date())
    found = session.execute(
        select(ProfileSnapshot.id).where(ProfileSnapshot.user_id == user.id, ProfileSnapshot.month == month).limit(1)
    ).first()
    if found is not None:
        return None
    if data_source(session, user.id).purpose is None:
        return None
    return take_snapshot(session, user, now, "monthly")


def _ref_live(session: Session, ref: str) -> bool:
    kind, _, raw = ref.partition(":")
    try:
        ref_id = uuid.UUID(raw)
    except ValueError:
        return False
    if kind == "aa":
        consent = session.get(AAConsent, ref_id)
        return consent is not None and consent.status == "ACTIVE"
    if kind == "user":
        given = session.get(UserConsent, ref_id)
        return given is not None and given.revoked_at is None
    return False


def purge_snapshots(session: Session, user_id: uuid.UUID) -> int:
    """Deletes snapshots computed from a consent that has since been revoked, ended or deleted."""
    removed = 0
    for row in session.execute(select(ProfileSnapshot).where(ProfileSnapshot.user_id == user_id)).scalars():
        if not all(_ref_live(session, ref) for ref in row.consent_refs or []):
            session.delete(row)
            removed += 1
    if removed:
        session.flush()
    return removed


def _snapshot(row: ProfileSnapshot) -> engine.SnapshotFigures:
    data = row.figures or {}

    def amount(key: str) -> Decimal | None:
        value = data.get(key)
        return None if value is None else Decimal(str(value))

    return engine.SnapshotFigures(
        month=row.month,
        taken_at=row.taken_at,
        income=amount("income"),
        fixed_by_category={k: Decimal(v) for k, v in (data.get("fixed_by_category") or {}).items()},
        variable_by_category={k: Decimal(v) for k, v in (data.get("variable_by_category") or {}).items()},
        emergency_fund_months=amount("emergency_fund_months"),
        net_worth=amount("net_worth"),
    )


def _month_text(day: date, language: str) -> str:
    return load_replies().month_year(day.year, day.month, language)


def _category_text(category: str, language: str) -> str:
    text = category_label(category)[language]
    return text.lower() if language == "en" else text


def _change_view(change: engine.Change) -> dict[str, Any]:
    return {
        "figure": change.figure,
        "from_month": change.since.strftime(MONTH_FORMAT),
        "to_month": change.until.strftime(MONTH_FORMAT),
        "before": str(change.before),
        "after": str(change.after),
        "delta": str(change.delta),
        "direction": change.direction,
        "category": change.category,
        "text": change.texts["en"],
        "texts": dict(change.texts),
    }


def history_view(session: Session, user: User, now: datetime) -> dict[str, Any]:
    purge_snapshots(session, user.id)
    rows = list(
        session.execute(
            select(ProfileSnapshot)
            .where(ProfileSnapshot.user_id == user.id)
            .order_by(ProfileSnapshot.taken_at, ProfileSnapshot.id)
        ).scalars()
    )
    snaps = [_snapshot(row) for row in rows]
    steps, since = engine.history_changes(snaps, _month_text, _category_text)
    by_month = {snap.month: row for snap, row in zip(snaps, rows, strict=True)}
    monthly = [by_month[snap.month] for snap in engine.monthly(snaps)]
    facts = []
    for row in rows:
        figures = row.figures or {}
        for key in ("income", "liquid", "essential", "emergency_fund_months", "net_worth"):
            if figures.get(key) is not None:
                facts.append(
                    fact(
                        f"snapshot_{row.id}_{key}",
                        f"{key.replace('_', ' ').capitalize()}, {row.month.strftime(MONTH_FORMAT)} snapshot",
                        figures[key],
                        source=CALCULATION,
                        source_ref=f"profile_snapshots/{row.id}#figures.{key}",
                        observed_at=row.taken_at,
                    )
                )
    for n, change in enumerate([*steps, *since]):
        facts.append(
            fact(
                f"change_{n}",
                change.texts["en"],
                change.delta,
                source=CALCULATION,
                source_ref=f"{engine.ENGINE}:compare ({change.since.isoformat()} -> {change.until.isoformat()})",
                observed_at=now,
            )
        )
    return {
        "as_of": now.astimezone(IST).date().isoformat(),
        "keep_months": engine.profile_rules().keep_months,
        "snapshots": [
            {
                "id": str(row.id),
                "month": row.month.strftime(MONTH_FORMAT),
                "reason": row.reason,
                "taken_at": row.taken_at.isoformat(),
                "figures": row.figures,
                "fixed_costs": str(snap.fixed_costs),
                "variable_spending": str(snap.variable_spending),
            }
            for row, snap in zip(rows, snaps, strict=True)
        ],
        "months": [row.month.strftime(MONTH_FORMAT) for row in monthly],
        "changes": [_change_view(c) for c in steps],
        "since": [_change_view(c) for c in since],
        "rules": {"source": engine.RULES_SOURCE, "last_verified": engine.profile_rules().last_verified},
        "facts": facts,
    }


# --- the budget plan ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PlanLine:
    category: str
    amount: Decimal
    source: str
    set_at: datetime | None


def budget_lines(session: Session, profile: Profile) -> list[PlanLine]:
    """The saved plan, else the default from the profile's averages."""
    rows = list(
        session.execute(
            select(BudgetPlan).where(BudgetPlan.user_id == profile.user.id).order_by(BudgetPlan.category)
        ).scalars()
    )
    if rows:
        return [PlanLine(r.category, r.amount, r.source, r.updated_at) for r in rows]
    default = budget_engine.default_plan(profile.variable)
    return [PlanLine(name, amount, "default", None) for name, amount in default.items()]


def budget_view(session: Session, profile: Profile) -> dict[str, Any]:
    rules = budget_engine.budget_rules()
    lines = budget_lines(session, profile)
    plan = {line.category: line.amount for line in lines}
    averages = profile.variable
    observed = profile.observed
    facts: list[dict[str, Any]] = []
    for line in lines:
        if line.source == "default":
            facts.append(
                fact(
                    f"budget_{line.category}",
                    f"Plan for {category_label(line.category)['en'].lower()} (the average, rounded)",
                    line.amount,
                    source=CALCULATION,
                    source_ref=f"{budget_engine.ENGINE}:round_amount (variable_{line.category}, "
                    f"{budget_engine.RULES_SOURCE}:rounding)",
                    observed_at=observed,
                )
            )
        else:
            facts.append(
                fact(
                    f"budget_{line.category}",
                    f"Plan for {category_label(line.category)['en'].lower()}",
                    line.amount,
                    source=USER_INPUT,
                    source_ref=f"budget_plans/{line.category}" + (" (synthetic seed)" if line.source == "seed" else ""),
                    observed_at=line.set_at or observed,
                )
            )
    facts += [
        f
        for f in profile_facts(profile)
        if f["key"].startswith("variable_")
        or f["key"] in ("income", "fixed_total", "goal_contributions", "override_income", "average_income")
    ]
    check = None
    warnings = []
    if profile.income is not None:
        result = budget_engine.check_plan(profile.income, profile.fixed_total, plan, profile.goal_contributions)
        check = {
            "income": str(result.income),
            "fixed": str(result.fixed),
            "plan": str(result.plan),
            "goal_contributions": str(result.goal_contributions),
            "left_over": str(result.left_over),
            "fits": result.fits,
        }
        ref = f"{budget_engine.ENGINE}:check_plan (income - fixed - plan - goal contributions)"
        facts.append(
            fact("budget_total", "Plan total", result.plan, source=CALCULATION, source_ref=ref, observed_at=observed)
        )
        facts.append(
            fact(
                "budget_left_over",
                "Left over after the plan and goals",
                result.left_over,
                source=CALCULATION,
                source_ref=ref,
                observed_at=observed,
            )
        )
        if not result.fits:
            short = (rules.min_left_over - result.left_over).quantize(engine.CENT)
            facts.append(
                fact(
                    "budget_warning",
                    "The plan and goals are more than you have each month by",
                    short,
                    source=CALCULATION,
                    source_ref=ref,
                    observed_at=observed,
                )
            )
            warnings.append(
                {
                    "code": "plan_over_income",
                    "fact_key": "budget_warning",
                    "text": f"Your plan and goal contributions are {format_inr(short)} a month more than your income "
                    "after fixed costs.",
                }
            )
    source = lines[0].source if lines else "default"
    return {
        "as_of": profile.today.isoformat(),
        "source": source,
        "categories": [
            {
                "category": line.category,
                "label": category_label(line.category),
                "amount": str(line.amount),
                "average": _figure(averages.get(line.category)),
                "source": line.source,
                "fact_key": f"budget_{line.category}",
            }
            for line in lines
        ],
        "unplanned": [
            {"category": name, "label": category_label(name), "average": str(amount)}
            for name, amount in averages.items()
            if name not in plan
        ],
        "total": str(_q(sum(plan.values(), Decimal(0)))),
        "check": check,
        "warnings": warnings,
        "needs": [n for n in profile.needs if n["key"] in ("account_data", "income")],
        "rules": {"source": budget_engine.RULES_SOURCE, "last_verified": rules.last_verified},
        "facts": facts,
    }


def put_budget(
    session: Session, user: User, amounts: Mapping[str, Decimal], now: datetime, *, source: str = "user"
) -> None:
    """Replaces the user's plan. Audited."""
    rules = budget_engine.budget_rules()
    if len(amounts) > rules.max_categories:
        raise ProfileError(f"A plan can hold up to {rules.max_categories} categories.")
    for name, amount in amounts.items():
        if not 0 <= amount <= rules.max_amount:
            raise ProfileError(f"{name}: amounts can be 0 to {format_inr(rules.max_amount)}.")
    session.execute(delete(BudgetPlan).where(BudgetPlan.user_id == user.id))
    for name, amount in sorted(amounts.items()):
        session.add(
            BudgetPlan(
                user_id=user.id,
                category=name,
                amount=Decimal(amount).quantize(engine.CENT),
                source=source,
                created_at=now,
                updated_at=now,
            )
        )
    session.flush()
    append_audit(
        session,
        action="budget.updated",
        actor_user_id=user.id,
        payload={"categories": sorted(amounts), "total": str(sum(amounts.values(), Decimal(0))), "source": source},
    )


def default_amounts(session: Session, user: User, now: datetime) -> dict[str, Decimal]:
    profile = build_profile(session, user, now, with_net_worth=False)
    return budget_engine.default_plan(profile.variable)
