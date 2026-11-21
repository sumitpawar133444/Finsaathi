"""Read-only snapshots of a user's money for the signal engines.

The engines (readiness, EMI predictor, coverage gap, renewal guard) are pure functions over these frozen views, so
they are unit-testable without a database. Every view keeps the evidence of the row it came from.
"""

from __future__ import annotations

import statistics
import uuid
from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from core.clock import IST
from core.signals.payee import payee_from_narration
from db.models import (
    AAConsent,
    Account,
    FamilyCircle,
    FamilyMember,
    FamilyScope,
    Policy,
    PolicyClause,
    StatementImport,
    Transaction,
    User,
    UserConsent,
    VaultDocument,
)


@dataclass(frozen=True)
class Evidence:
    source: str
    source_ref: str
    observed_at: datetime

    def as_dict(self) -> dict[str, Any]:
        return {"source": self.source, "source_ref": self.source_ref, "observed_at": self.observed_at.isoformat()}


@dataclass(frozen=True)
class AccountView:
    id: uuid.UUID
    fip_name: str
    masked_number: str
    balance: Decimal
    as_of: date
    evidence: Evidence


@dataclass(frozen=True)
class TxnView:
    account_id: uuid.UUID
    txn_date: date
    amount: Decimal
    type: str
    mode: str
    category: str | None
    is_recurring: bool
    group_id: uuid.UUID | None
    counterparty: str | None = None
    evidence: Evidence | None = None


@dataclass(frozen=True)
class Stream:
    """A monthly recurring credit or debit, summarised from its transactions."""

    group_id: uuid.UUID
    account_id: uuid.UUID
    type: str
    category: str | None
    mode: str
    amount: Decimal
    day: int
    last_date: date
    occurrences: int
    counterparty: str | None
    evidence: Evidence
    # The latest narration, for a readable name when there's no counterparty (statement uploads). Display only.
    narration: str | None = None

    @property
    def payee(self) -> str | None:
        return self.counterparty or payee_from_narration(self.narration)


@dataclass(frozen=True)
class UserFinance:
    accounts: tuple[AccountView, ...]
    transactions: tuple[TxnView, ...]
    streams: tuple[Stream, ...]

    def account(self, account_id: uuid.UUID) -> AccountView | None:
        return next((account for account in self.accounts if account.id == account_id), None)

    def salary_account_ids(self) -> set[uuid.UUID]:
        return {s.account_id for s in self.streams if s.type == "CREDIT" and s.category == "salary"}

    def account_label(self, account_id: uuid.UUID) -> str:
        return "salary account" if account_id in self.salary_account_ids() else "savings"


@dataclass(frozen=True)
class PolicyView:
    id: uuid.UUID
    owner_user_id: uuid.UUID
    # How the viewer refers to the owner: "Your" for their own policy, else the owner's alias ("Baba").
    owner_label: str
    insurer: str
    sum_insured: Decimal
    room_rent_cap_type: str
    room_rent_cap_value: Decimal | None
    copay_pct: Decimal
    waiting_periods: dict[str, Any]
    renewal_date: date | None
    clauses: tuple[tuple[str, str], ...]
    evidence: Evidence

    @property
    def possessive(self) -> str:
        return "Your" if self.owner_label == "Your" else f"{self.owner_label}'s"


@dataclass(frozen=True)
class Household:
    """What readiness needs beyond money: Family Circle, vault, consents."""

    in_family_circle: bool
    has_nominee_details: bool
    vault_documents: int
    active_alert_consent: bool


def consents_for(session: Session, user_id: uuid.UUID, purpose: str) -> list[uuid.UUID]:
    """The user's active consents whose template lists `purpose` in `used_by` (spec §11 purpose limitation)."""
    from core.consent.templates import UnknownTemplate, get_template

    allowed = []
    for consent in session.execute(
        select(AAConsent).where(AAConsent.user_id == user_id, AAConsent.status == "ACTIVE")
    ).scalars():
        try:
            if consent.template and purpose in get_template(consent.template).used_by:
                allowed.append(consent.id)
        except UnknownTemplate:
            continue
    return allowed


def _statement_imports(session: Session, user_id: uuid.UUID, purposes: Collection[str]) -> list[StatementImport]:
    wanted = set(purposes)
    rows = session.execute(
        select(StatementImport, UserConsent.used_by)
        .join(UserConsent, StatementImport.consent_id == UserConsent.id)
        .where(StatementImport.user_id == user_id, UserConsent.revoked_at.is_(None))
        .order_by(StatementImport.imported_at.desc())
    ).all()
    return [row for row, used_by in rows if wanted & set(used_by or [])]


def import_ids_for(session: Session, user_id: uuid.UUID, purposes: Collection[str]) -> list[uuid.UUID]:
    """The user's statement uploads (C1) whose `statement_import` consent is active and lists one of `purposes` in
    `used_by`. Uploads are the user's own data under their own consent; they never widen an AA consent."""
    return [row.id for row in _statement_imports(session, user_id, purposes)]


def statement_consent_for(session: Session, user_id: uuid.UUID, purposes: Collection[str]) -> uuid.UUID | None:
    """The newest active statement_import consent (with an upload) that allows one of `purposes`, if any."""
    found = _statement_imports(session, user_id, purposes)
    return found[0].consent_id if found else None


def finance_rows(
    session: Session, user_id: uuid.UUID, purpose: str | Collection[str] | None = None
) -> tuple[Sequence[Account], Sequence[Transaction]]:
    """The user's accounts and their transactions (by date). With a purpose (or several), only data fetched under a
    consent given for one of them: AA accounts under an AA consent whose template allows it, and transactions from
    statement uploads whose own consent allows it (C1; an SMS batch can put rows in several accounts, C3)."""
    query = select(Account).where(Account.user_id == user_id)
    imports: list[uuid.UUID] = []
    if purpose is not None:
        purposes = [purpose] if isinstance(purpose, str) else sorted(purpose)
        allowed = {consent_id for name in purposes for consent_id in consents_for(session, user_id, name)}
        imports = import_ids_for(session, user_id, purposes)
        if imports:
            uploaded = select(StatementImport.account_id).where(StatementImport.id.in_(imports))
            filled = select(Transaction.account_id).where(Transaction.import_id.in_(imports))
            query = query.where(or_(Account.consent_id.in_(allowed), Account.id.in_(uploaded), Account.id.in_(filled)))
        else:
            query = query.where(Account.consent_id.in_(allowed))
    accounts = session.execute(query).scalars().all()
    account_ids = [account.id for account in accounts]
    txn_query = select(Transaction).where(Transaction.account_id.in_(account_ids))
    if imports:
        txn_query = txn_query.where(or_(Transaction.import_id.is_(None), Transaction.import_id.in_(imports)))
    rows = session.execute(txn_query.order_by(Transaction.txn_date)).scalars().all() if account_ids else []
    return accounts, rows


def load_finance(session: Session, user_id: uuid.UUID, purpose: str | Collection[str] | None = None) -> UserFinance:
    """The user's accounts and transactions as frozen views, under `purpose` like finance_rows."""
    accounts, rows = finance_rows(session, user_id, purpose)
    views = tuple(
        AccountView(
            id=account.id,
            fip_name=account.fip_name,
            masked_number=account.masked_number,
            balance=account.current_balance,
            as_of=account.as_of.astimezone(IST).date(),
            evidence=Evidence(account.source, account.source_ref, account.observed_at),
        )
        for account in accounts
    )
    transactions = tuple(
        TxnView(
            row.account_id,
            row.txn_date,
            row.amount,
            row.type,
            row.mode,
            row.category,
            row.is_recurring,
            row.recurring_group_id,
            counterparty=row.counterparty,
            evidence=Evidence(row.source, row.source_ref, row.observed_at),
        )
        for row in rows
    )
    return UserFinance(accounts=views, transactions=transactions, streams=tuple(_streams(rows)))


def _streams(rows: Sequence[Transaction]) -> list[Stream]:
    groups: dict[uuid.UUID, list[Transaction]] = defaultdict(list)
    for row in rows:
        if row.is_recurring and row.recurring_group_id is not None:
            groups[row.recurring_group_id].append(row)
    streams = []
    for group_id, members in groups.items():
        latest = max(members, key=lambda row: row.txn_date)
        streams.append(
            Stream(
                group_id=group_id,
                account_id=latest.account_id,
                type=latest.type,
                category=latest.category,
                mode=latest.mode,
                amount=Decimal(statistics.median(row.amount for row in members)),
                day=int(statistics.median_low(row.txn_date.day for row in members)),
                last_date=latest.txn_date,
                occurrences=len(members),
                counterparty=latest.counterparty,
                evidence=Evidence(latest.source, latest.source_ref, latest.observed_at),
                narration=latest.narration,
            )
        )
    return sorted(streams, key=lambda stream: (stream.account_id, stream.day, stream.type))


def _active_member_rows(session: Session, user_id: uuid.UUID) -> list[FamilyMember]:
    return list(
        session.execute(
            select(FamilyMember).where(FamilyMember.member_user_id == user_id, FamilyMember.status == "active")
        ).scalars()
    )


def _has_scope(session: Session, member_id: uuid.UUID, scope: str, now: datetime) -> bool:
    return (
        session.execute(
            select(FamilyScope.id).where(
                FamilyScope.member_id == member_id,
                FamilyScope.scope == scope,
                or_(FamilyScope.expires_at.is_(None), FamilyScope.expires_at > now),
            )
        ).first()
        is not None
    )


def visible_policies(session: Session, user: User, now: datetime) -> list[PolicyView]:
    """The user's own policies, plus those of Family Circle owners who granted them view_policy."""
    owners: dict[uuid.UUID, str] = {user.id: "Your"}
    for member in _active_member_rows(session, user.id):
        if not _has_scope(session, member.id, "view_policy", now):
            continue
        circle = session.get(FamilyCircle, member.circle_id)
        if circle is None:
            continue
        owner = session.get(User, circle.owner_user_id)
        if owner is not None:
            owners[owner.id] = member.owner_alias or owner.name.split()[0]
    policies = session.execute(select(Policy).where(Policy.user_id.in_(owners))).scalars().all()
    views = []
    for policy in policies:
        clauses = session.execute(
            select(PolicyClause.clause_ref, PolicyClause.text).where(PolicyClause.policy_id == policy.id)
        ).all()
        views.append(
            PolicyView(
                id=policy.id,
                owner_user_id=policy.user_id,
                owner_label=owners[policy.user_id],
                insurer=policy.insurer,
                sum_insured=policy.sum_insured,
                room_rent_cap_type=policy.room_rent_cap_type,
                room_rent_cap_value=policy.room_rent_cap_value,
                copay_pct=policy.copay_pct,
                waiting_periods=dict(policy.waiting_periods or {}),
                renewal_date=policy.renewal_date,
                clauses=tuple(sorted((ref, text) for ref, text in clauses)),
                evidence=Evidence(policy.source, policy.source_ref, policy.observed_at),
            )
        )
    return sorted(views, key=lambda view: (view.owner_label != "Your", view.owner_label, str(view.id)))


def load_household(session: Session, user: User) -> Household:
    owns_circle = session.execute(select(FamilyCircle.id).where(FamilyCircle.owner_user_id == user.id)).first()
    has_members = (
        owns_circle is not None
        and session.execute(
            select(FamilyMember.id).where(FamilyMember.circle_id == owns_circle[0], FamilyMember.status == "active")
        ).first()
    )
    in_circle = bool(has_members) or bool(_active_member_rows(session, user.id))
    documents = (
        session.execute(
            select(VaultDocument).where(or_(VaultDocument.user_id == user.id, VaultDocument.owner_user_id == user.id))
        )
        .scalars()
        .all()
    )
    alert_consent = session.execute(
        select(AAConsent.id).where(
            AAConsent.user_id == user.id, AAConsent.template == "cashflow_alerts", AAConsent.status == "ACTIVE"
        )
    ).first()
    return Household(
        in_family_circle=in_circle,
        has_nominee_details=any(document.doc_type == "nominee_details" for document in documents),
        vault_documents=len(documents),
        active_alert_consent=alert_consent is not None,
    )
