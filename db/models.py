"""Saathi 2.0 data model (spec §4).

Conventions:
- Every table has `id`, `created_at`, `updated_at` (RecordMixin).
- Rupee amounts are Numeric(14, 2) decimals.
- Sensitive columns are encrypted in the application (EncryptedString/Date/JSON); lookups use HMAC blind indexes.
- Rows derived from Account Aggregator data carry `consent_id` with ON DELETE CASCADE, so revoking a consent and
  deleting its row removes everything fetched under it (AGENTS rule 4).
- `audit_log` has no foreign keys on purpose: the ledger must outlive the rows it describes.
- No table has commission, payout or margin columns; tests/unit/test_models.py fails if one appears (AGENTS rule 3).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.assistant.intents import INTENT_NAMES
from core.decision.goals import GOAL_PRIORITIES, GOAL_STATUSES, GOAL_TYPES
from core.family.scopes import GRANTABLE_SCOPES
from db.base import Base, EvidenceMixin, RecordMixin, one_of
from db.types import (
    EmbeddingType,
    EncryptedDate,
    EncryptedJSON,
    EncryptedString,
    JSONType,
    Money,
    StringList,
    UTCDateTime,
)

LANGUAGES: Final = ("en", "hi", "mr", "hinglish")
MEMBER_STATUSES: Final = ("invited", "active", "revoked")
# Consent artefact lifecycle, matching Setu's notification statuses (docs.setu.co, notifications page). Setu's
# INITIATED (FIP-selector flow) is stored as PENDING: both mean the customer has not acted yet.
CONSENT_STATUSES: Final = ("PENDING", "ACTIVE", "PAUSED", "REJECTED", "REVOKED", "EXPIRED")
TXN_TYPES: Final = ("CREDIT", "DEBIT")
ROOM_RENT_CAP_TYPES: Final = ("none", "percent_of_sum_insured", "fixed_per_day")
URGENCIES: Final = ("low", "medium", "high")
APPROVAL_METHODS: Final = ("tap", "otp", "biometric")
ALERT_STATUSES: Final = ("new", "seen", "acted", "dismissed")
MONEY_OWED_KINDS: Final = ("failed_upi_p2p", "failed_upi_merchant", "refund", "claim_payout")
APPEAL_STAGES: Final = ("insurer", "bima_bharosa", "ombudsman")
MESSAGE_ROLES: Final = ("user", "saathi")
# What a holding fetched through the Account Aggregator is (M12 net worth). Bank balances are Account rows.
HOLDING_CLASSES: Final = ("fixed_deposit", "mutual_fund", "equity", "gold", "retirement")
# Consents the user gives Saathi directly, outside the Account Aggregator (M12; statement uploads, C1).
USER_CONSENT_PURPOSES: Final = ("credit_report", "statement_import")
# Statement uploads (C1: CSV; C2 and C3 add PDF and SMS).
IMPORT_KINDS: Final = ("csv", "pdf", "sms")
# "needs_review": parsed, but a check failed (the PDF balance check, C2).
IMPORT_STATUSES: Final = ("completed", "needs_review", "failed")
# How a learned category rule recognises a transaction (C4).
RULE_MATCH_KINDS: Final = ("counterparty", "narration_contains", "upi_handle")
# The user's answer to "still using it?" for a subscription (C5).
SUBSCRIPTION_ANSWERS: Final = ("using", "not_using", "ignore")
# Figures the user can set in their profile (C6), why a profile snapshot was taken, and who set a budget amount.
PROFILE_OVERRIDE_KEYS: Final = ("income", "rent", "emergency_fund_target_months")
SNAPSHOT_REASONS: Final = ("monthly", "import", "edit")
BUDGET_SOURCES: Final = ("user", "seed")
# Off-plan nudges (C8): a category over its pace, or a goal pushed back by this month's spending.
NUDGE_KINDS: Final = ("budget_drift", "goal_slip")


def _user_fk(ondelete: str = "CASCADE") -> ForeignKey:
    return ForeignKey("users.id", ondelete=ondelete)


# --- People and Family Circle ---------------------------------------------------------------------------------


class User(RecordMixin, Base):
    __tablename__ = "users"
    __table_args__ = (one_of("language", LANGUAGES),)

    phone: Mapped[str] = mapped_column(EncryptedString("users.phone"), nullable=False)
    # HMAC of the E.164 phone number: OTP login looks users up by this, and it keeps phone numbers unique.
    phone_lookup: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(EncryptedString("users.name"), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    dob: Mapped[date | None] = mapped_column(EncryptedDate("users.dob"))
    city: Mapped[str | None] = mapped_column(String(80))
    # The most the user wants to pay from their own money in an emergency (spec §6.9: pay now "capped by user
    # preference"). None means no cap.
    pay_now_cap: Mapped[Decimal | None] = mapped_column(Money())


class OtpChallenge(RecordMixin, Base):
    """A one-time code sent to `user_id`'s phone for one purpose and subject (for example a Family Circle invite).
    Only an HMAC of the code is stored."""

    __tablename__ = "otp_challenges"
    __table_args__ = (Index("ix_otp_challenges_subject", "purpose", "subject_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class AuthSession(RecordMixin, Base):
    """A signed-in device. Only an HMAC of its refresh token is stored; each refresh rotates to a new session."""

    __tablename__ = "auth_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    refresh_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    device: Mapped[str | None] = mapped_column(String(80))


class FamilyCircle(RecordMixin, Base):
    __tablename__ = "family_circles"

    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, unique=True)


class FamilyMember(RecordMixin, Base):
    __tablename__ = "family_members"
    __table_args__ = (
        UniqueConstraint("circle_id", "member_user_id"),
        one_of("status", MEMBER_STATUSES),
    )

    circle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("family_circles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    relation: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="invited")
    # What the member calls the owner in the app ("Baba"); falls back to the owner's first name.
    owner_alias: Mapped[str | None] = mapped_column(String(40))


class FamilyScope(RecordMixin, Base):
    __tablename__ = "family_scopes"
    __table_args__ = (
        UniqueConstraint("member_id", "scope"),
        # move_owner_money is absent from GRANTABLE_SCOPES, so the database itself refuses it.
        one_of("scope", GRANTABLE_SCOPES, name="scope_grantable"),
    )

    member_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("family_members.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scope: Mapped[str] = mapped_column(String(40), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# --- Account Aggregator data ----------------------------------------------------------------------------------


class AAConsent(RecordMixin, Base):
    __tablename__ = "aa_consents"
    __table_args__ = (
        one_of("status", CONSENT_STATUSES),
        CheckConstraint("data_range_from <= data_range_to", name="data_range_ordered"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    template: Mapped[str | None] = mapped_column(String(40))
    consent_handle: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    # The provider's consent artefact id, known once the user approves.
    consent_id: Mapped[str | None] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="PENDING")
    purpose_code: Mapped[str] = mapped_column(String(10), nullable=False)
    fi_types: Mapped[list[str]] = mapped_column(StringList, nullable=False)
    data_range_from: Mapped[date] = mapped_column(Date, nullable=False)
    data_range_to: Mapped[date] = mapped_column(Date, nullable=False)
    # ISO 8601 durations, for example "P90D" (data life) and "P1D" (fetch frequency).
    data_life: Mapped[str] = mapped_column(String(20), nullable=False)
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    playbook: Mapped[str | None] = mapped_column(String(80))


class FISnapshot(RecordMixin, Base):
    __tablename__ = "fi_snapshots"

    consent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("aa_consents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fip_id: Mapped[str] = mapped_column(String(80), nullable=False)
    fi_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[Any] = mapped_column(
        "payload_encrypted", EncryptedJSON("fi_snapshots.payload_encrypted"), nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    delete_after: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, index=True)


class Account(RecordMixin, EvidenceMixin, Base):
    """A bank account: fetched through the AA (consent_id set), or one the user uploaded statements for (source
    "statement", no consent_id; its transactions belong to the statement imports)."""

    __tablename__ = "accounts"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    consent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("aa_consents.id", ondelete="CASCADE"), index=True
    )
    fi_type: Mapped[str] = mapped_column(String(40), nullable=False)
    masked_number: Mapped[str] = mapped_column(String(40), nullable=False)
    fip_name: Mapped[str] = mapped_column(String(120), nullable=False)
    current_balance: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    as_of: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Transaction(RecordMixin, EvidenceMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        one_of("type", TXN_TYPES),
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_transactions_account_date", "account_id", "txn_date"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    txn_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    type: Mapped[str] = mapped_column(String(6), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    narration: Mapped[str | None] = mapped_column(EncryptedString("transactions.narration"))
    counterparty: Mapped[str | None] = mapped_column(EncryptedString("transactions.counterparty"))
    category: Mapped[str | None] = mapped_column(String(40))
    # "rules", "llm", "fallback" or "fixture" (spec §5.5); "user" when the user fixed this one transaction, "learned"
    # when one of their category rules set it (C4).
    category_source: Mapped[str | None] = mapped_column(String(20))
    is_recurring: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recurring_group_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    # The statement upload this row came from (C1); deleting the import deletes it.
    import_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("statement_imports.id", ondelete="CASCADE"), index=True
    )
    # Duplicate check across uploads (core/ingest/dedupe.py): account, date, amount, normalised narration.
    fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    # The learned rule that set `category` (category_source "learned"), so deleting the rule reverts only these.
    category_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("user_category_rules.id", ondelete="SET NULL"), index=True
    )


class Holding(RecordMixin, EvidenceMixin, Base):
    """A fixed deposit, mutual fund, share or other investment fetched through the Account Aggregator (M12)."""

    __tablename__ = "holdings"
    __table_args__ = (
        one_of("asset_class", HOLDING_CLASSES),
        CheckConstraint("current_value >= 0", name="value_nonnegative"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    consent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("aa_consents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fi_type: Mapped[str] = mapped_column(String(40), nullable=False)
    asset_class: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    institution: Mapped[str] = mapped_column(String(120), nullable=False)
    # Folio, account or demat reference, masked as the FIP sends it.
    masked_ref: Mapped[str] = mapped_column(String(40), nullable=False)
    units: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    current_value: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    cost_value: Mapped[Decimal | None] = mapped_column(Money())
    valued_on: Mapped[date] = mapped_column(Date, nullable=False)
    # Maturity date and rate of a deposit, the SIP of a fund... as the FIP sends them.
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)


# --- Insurance ------------------------------------------------------------------------------------------------


class Policy(RecordMixin, EvidenceMixin, Base):
    __tablename__ = "policies"
    __table_args__ = (
        one_of("room_rent_cap_type", ROOM_RENT_CAP_TYPES),
        CheckConstraint("copay_pct >= 0 AND copay_pct <= 100", name="copay_pct_range"),
    )

    # The policyholder.
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    consent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("aa_consents.id", ondelete="CASCADE"), index=True
    )
    insurer: Mapped[str] = mapped_column(String(120), nullable=False)
    policy_number_masked: Mapped[str] = mapped_column(String(40), nullable=False)
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    sum_insured: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    room_rent_cap_type: Mapped[str] = mapped_column(String(30), nullable=False, default="none")
    # Percent of sum insured per day, or rupees per day, depending on room_rent_cap_type.
    room_rent_cap_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    copay_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))
    waiting_periods: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    renewal_date: Mapped[date | None] = mapped_column(Date)


class PolicyClause(RecordMixin, Base):
    __tablename__ = "policy_clauses"
    __table_args__ = (UniqueConstraint("policy_id", "clause_ref"),)

    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("policies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clause_ref: Mapped[str] = mapped_column(String(40), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingType)


# --- Cases, options, approvals and actions --------------------------------------------------------------------


class Case(RecordMixin, Base):
    __tablename__ = "cases"
    __table_args__ = (one_of("urgency", URGENCIES),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    # Set when a Family Circle member acts on the owner's behalf; the owner is acting_for_user_id.
    acting_for_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _user_fk("SET NULL"), index=True)
    playbook: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="open")
    urgency: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")
    sentiment: Mapped[str | None] = mapped_column(String(30))
    summary: Mapped[str | None] = mapped_column(Text)


def _case_fk() -> ForeignKey:
    return ForeignKey("cases.id", ondelete="CASCADE")


class CaseFact(RecordMixin, EvidenceMixin, Base):
    __tablename__ = "case_facts"
    __table_args__ = (CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),)

    case_id: Mapped[uuid.UUID] = mapped_column(Uuid, _case_fk(), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    value: Mapped[Any] = mapped_column(JSONType, nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, default=Decimal("1"))


class CaseOption(RecordMixin, Base):
    __tablename__ = "case_options"

    case_id: Mapped[uuid.UUID] = mapped_column(Uuid, _case_fk(), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    components: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    flags: Mapped[list[str]] = mapped_column(StringList, nullable=False, default=list)
    evidence_refs: Mapped[list[str]] = mapped_column(StringList, nullable=False, default=list)


class Approval(RecordMixin, Base):
    __tablename__ = "approvals"
    __table_args__ = (one_of("method", APPROVAL_METHODS),)

    case_id: Mapped[uuid.UUID] = mapped_column(Uuid, _case_fk(), nullable=False, index=True)
    option_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("case_options.id", ondelete="CASCADE"), nullable=False, index=True
    )
    approved_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    signature: Mapped[str] = mapped_column(String(512), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class Action(RecordMixin, Base):
    __tablename__ = "actions"

    case_id: Mapped[uuid.UUID] = mapped_column(Uuid, _case_fk(), nullable=False, index=True)
    # The fresh approval this write runs under (AGENTS rule 6).
    approval_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("approvals.id"), index=True)
    tool: Mapped[str] = mapped_column(String(120), nullable=False)
    args_redacted: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="prepared")
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    result_ref: Mapped[str | None] = mapped_column(String(200))


class TimelineEvent(RecordMixin, Base):
    __tablename__ = "timeline_events"
    __table_args__ = (Index("ix_timeline_events_case_at", "case_id", "at"),)

    case_id: Mapped[uuid.UUID] = mapped_column(Uuid, _case_fk(), nullable=False)
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


# --- Signals and recovery -------------------------------------------------------------------------------------


class Alert(RecordMixin, Base):
    __tablename__ = "alerts"
    __table_args__ = (
        one_of("status", ALERT_STATUSES),
        Index("ix_alerts_user_status", "user_id", "status"),
        # One alert per condition: the signals job updates it instead of adding duplicates.
        Index("uq_alerts_user_dedupe_key", "user_id", "dedupe_key", unique=True),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(String(200))
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="new")
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class ReadinessScore(RecordMixin, Base):
    __tablename__ = "readiness_scores"
    __table_args__ = (
        CheckConstraint("score >= 0 AND score <= 100", name="score_range"),
        Index("ix_readiness_scores_user_computed", "user_id", "computed_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    components: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    fixes: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class MoneyOwed(RecordMixin, EvidenceMixin, Base):
    __tablename__ = "money_owed"
    __table_args__ = (
        one_of("kind", MONEY_OWED_KINDS),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("compensation_due >= 0", name="compensation_nonnegative"),
        Index("uq_money_owed_user_txn_ref", "user_id", "txn_ref", unique=True),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    txn_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    txn_date: Mapped[date] = mapped_column(Date, nullable=False)
    tat_deadline: Mapped[date] = mapped_column(Date, nullable=False)
    compensation_due: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    payee: Mapped[str | None] = mapped_column(String(160))
    # The dispute case, once the user raises one (checked by core.recover.money_owed, not a database FK).
    case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    resolved_on: Mapped[date | None] = mapped_column(Date)


class VaultDocument(RecordMixin, Base):
    __tablename__ = "vault_documents"

    # Who uploaded it, and whose document it is (they differ when a Family Circle member uploads for the owner).
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(40), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(300), nullable=False, unique=True)
    encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tags: Mapped[list[str]] = mapped_column(StringList, nullable=False, default=list)
    title: Mapped[str | None] = mapped_column(EncryptedString("vault_documents.title"))
    content_type: Mapped[str | None] = mapped_column(String(60))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    # Of the plaintext: lets the app tell whether its offline copy is current.
    sha256: Mapped[str | None] = mapped_column(String(64))


class VaultShare(RecordMixin, Base):
    """The owner shares one document with one Family Circle member (spec §6.4). Only counts while the member is
    still active in the owner's circle."""

    __tablename__ = "vault_shares"
    __table_args__ = (UniqueConstraint("document_id", "member_user_id"),)

    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("vault_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    shared_by_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Appeal(RecordMixin, Base):
    __tablename__ = "appeals"
    __table_args__ = (
        one_of("stage", APPEAL_STAGES),
        CheckConstraint("deducted_amount >= 0", name="deducted_nonnegative"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(Uuid, _case_fk(), nullable=False, index=True)
    letter_doc_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("vault_documents.id", ondelete="SET NULL"))
    deducted_amount: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    reason_extracted: Mapped[str | None] = mapped_column(Text)
    clause_refs: Mapped[list[str]] = mapped_column(StringList, nullable=False, default=list)
    grounds: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    draft_text: Mapped[str | None] = mapped_column(EncryptedString("appeals.draft_text"))
    # The insurer's letter as received (it names the patient and their treatment).
    letter_text: Mapped[str | None] = mapped_column(EncryptedString("appeals.letter_text"))
    # [F<n>] markers in draft_text -> case fact ids.
    citations: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    drafted_by: Mapped[str | None] = mapped_column(String(20))
    grievance_ref: Mapped[str | None] = mapped_column(String(80))
    stage: Mapped[str] = mapped_column(String(20), nullable=False, default="insurer")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    next_action_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# --- Assistant (M9) -------------------------------------------------------------------------------------------


class Conversation(RecordMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        one_of("intent", INTENT_NAMES),
        Index("ix_conversations_user_updated", "user_id", "updated_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    # The first message, trimmed: it is the user's own words.
    title: Mapped[str] = mapped_column(EncryptedString("conversations.title"), nullable=False)
    # The latest message's intent.
    intent: Mapped[str] = mapped_column(String(20), nullable=False, default="general")
    # What an afford or goal question has collected so far (amount, item, target month, with where each came from).
    slots: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)


class ConversationMessage(RecordMixin, Base):
    __tablename__ = "conversation_messages"
    __table_args__ = (
        one_of("role", MESSAGE_ROLES),
        one_of("intent", INTENT_NAMES),
        UniqueConstraint("conversation_id", "seq"),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Order within the conversation (timestamps tie under a frozen fixture clock).
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    text: Mapped[str] = mapped_column(EncryptedString("conversation_messages.text"), nullable=False)
    intent: Mapped[str | None] = mapped_column(String(20))
    # Facts (with evidence), actions and the card shown with a reply. Can echo the user's words (an SOS action
    # carries the message text), so it is sealed like the text.
    payload: Mapped[dict[str, Any]] = mapped_column(
        EncryptedJSON("conversation_messages.payload"), nullable=False, default=dict
    )


# --- Goals (M10) ----------------------------------------------------------------------------------------------


class Goal(RecordMixin, Base):
    """A savings goal the user set. The amounts are their own inputs; progress and the monthly need are computed on
    read by core.decision.goals, never stored."""

    __tablename__ = "goals"
    __table_args__ = (
        one_of("type", GOAL_TYPES),
        one_of("priority", GOAL_PRIORITIES),
        one_of("status", GOAL_STATUSES),
        CheckConstraint("target_amount > 0", name="target_positive"),
        CheckConstraint("current_savings >= 0", name="savings_nonnegative"),
        CheckConstraint("monthly_contribution >= 0", name="contribution_nonnegative"),
        Index("ix_goals_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    # The user's own words ("Riya's college"), so sealed like other free text.
    name: Mapped[str] = mapped_column(EncryptedString("goals.name"), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    target_date: Mapped[date | None] = mapped_column(Date)
    current_savings: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0"))
    monthly_contribution: Mapped[Decimal | None] = mapped_column(Money())
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="active")


# --- Consents outside the Account Aggregator, and credit reports (M12) ----------------------------------------


class UserConsent(RecordMixin, Base):
    """A consent the user gives Saathi directly (fetching their credit report), with the words they agreed to.
    Revoking keeps the record (with `revoked_at`) and deletes what was fetched under it."""

    __tablename__ = "user_consents"
    __table_args__ = (
        one_of("purpose", USER_CONSENT_PURPOSES),
        Index("ix_user_consents_user_purpose", "user_id", "purpose"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # What the data may be used for (as an AA template's used_by), fixed when the consent was given.
    used_by: Mapped[list[str]] = mapped_column(StringList, nullable=False)
    # The rule file's last_verified when the user agreed, so a later wording change is visible.
    text_version: Mapped[str] = mapped_column(String(20), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class CreditReport(RecordMixin, EvidenceMixin, Base):
    """A credit report fetched under a `credit_report` consent. Deleted with the consent."""

    __tablename__ = "credit_reports"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    consent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("user_consents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    report_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    as_of: Mapped[date] = mapped_column(Date, nullable=False)
    payload: Mapped[Any] = mapped_column(
        "payload_encrypted", EncryptedJSON("credit_reports.payload_encrypted"), nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


# --- Statement uploads and learned categories (FinSaathi Coach C1, C4) ----------------------------------------


class StatementImport(RecordMixin, Base):
    """A bank statement the user uploaded, under its own `statement_import` consent (the words they agreed to).
    Its transactions reference it, so deleting the import deletes them (and the stored file)."""

    __tablename__ = "statement_imports"
    __table_args__ = (
        one_of("kind", IMPORT_KINDS),
        one_of("status", IMPORT_STATUSES),
        Index("ix_statement_imports_user_sha256", "user_id", "file_sha256"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    consent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("user_consents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The account its transactions went to (found or created per bank and account number hint).
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("accounts.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    # The user's file name can carry their name, so it is sealed.
    original_name: Mapped[str | None] = mapped_column(EncryptedString("statement_imports.original_name"))
    storage_key: Mapped[str] = mapped_column(String(300), nullable=False, unique=True)
    content_type: Mapped[str | None] = mapped_column(String(60))
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    # The bank layout the file matched (config/ingest/csv_profiles.yaml).
    profile: Mapped[str | None] = mapped_column(String(40))
    bank: Mapped[str | None] = mapped_column(String(120))
    masked_account: Mapped[str | None] = mapped_column(String(40))
    rows_parsed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_added: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_duplicate: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_unreadable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Of every row read (duplicates included).
    debit_total: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0"))
    credit_total: Mapped[Decimal] = mapped_column(Money(), nullable=False, default=Decimal("0"))
    date_from: Mapped[date | None] = mapped_column(Date)
    date_to: Mapped[date | None] = mapped_column(Date)
    # The balance on the statement's last row, when it has a balance column.
    closing_balance: Mapped[Decimal | None] = mapped_column(Money())
    # Rows that couldn't be read, with the reason and the row text (which can hold narrations, so sealed).
    errors: Mapped[list[dict[str, Any]]] = mapped_column(
        EncryptedJSON("statement_imports.errors"), nullable=False, default=list
    )
    imported_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    # Why the upload has status "needs_review" (C2): a failed balance check with the gap, a scan without text.
    # Codes and amounts only, no narrations.
    review: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)


class UserCategoryRule(RecordMixin, Base):
    """A category the user taught Saathi (C4): their rules run before the global ones in categories.yaml.
    Deleting one sets `disabled_at` and reverts only the transactions it categorised."""

    __tablename__ = "user_category_rules"
    __table_args__ = (
        one_of("match_kind", RULE_MATCH_KINDS),
        one_of("txn_type", TXN_TYPES),
        CheckConstraint("hits >= 0", name="hits_nonnegative"),
        Index("ix_user_category_rules_user_disabled", "user_id", "disabled_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    match_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    # A merchant or a person's name, as it appears in their narrations: sealed.
    match_value: Mapped[str] = mapped_column(EncryptedString("user_category_rules.match_value"), nullable=False)
    # Only transactions of this type (the corrected one's), when set.
    txn_type: Mapped[str | None] = mapped_column(String(6))
    amount_min: Mapped[Decimal | None] = mapped_column(Money())
    amount_max: Mapped[Decimal | None] = mapped_column(Money())
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    # The transaction the user corrected (checked in code, not a database FK: transactions point back at rules).
    created_from_txn: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    disabled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# --- Subscriptions (FinSaathi Coach C5) -----------------------------------------------------------------------


class SubscriptionFeedback(RecordMixin, Base):
    """The user's answer about one subscription in their register (core/signals/subscriptions.py): still using it,
    not using it (Saathi keeps a cancel reminder with the yearly cost), or ignore (no more alerts about it). The
    register itself is recomputed from transactions; only answers are stored. One row per subscription, updated
    when the user answers again; each answer is audited."""

    __tablename__ = "subscription_feedback"
    __table_args__ = (
        one_of("answer", SUBSCRIPTION_ANSWERS),
        UniqueConstraint("user_id", "subscription_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    # The register's stable id for the subscription (from the user, the account and the merchant).
    subscription_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    answer: Mapped[str] = mapped_column(String(10), nullable=False)
    answered_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    # What the subscription was when the user answered, so the cancel reminder survives the charges stopping.
    merchant: Mapped[str] = mapped_column(EncryptedString("subscription_feedback.merchant"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    cadence: Mapped[str] = mapped_column(String(10), nullable=False)
    yearly_cost: Mapped[Decimal] = mapped_column(Money(), nullable=False)


# --- Profile, budget plan and saved scenarios (FinSaathi Coach C6, C7) ----------------------------------------


class ProfileOverride(RecordMixin, Base):
    """A figure the user set themselves (monthly income, rent, emergency-fund target in months). It replaces the
    computed one in the profile (core/profile/service.py) and is shown as a `user_input` fact."""

    __tablename__ = "profile_overrides"
    __table_args__ = (
        one_of("key", PROFILE_OVERRIDE_KEYS),
        UniqueConstraint("user_id", "key"),
        CheckConstraint("value >= 0", name="value_nonnegative"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(40), nullable=False)
    value: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    set_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)


class ProfileSnapshot(RecordMixin, Base):
    """The profile's figures at one moment (monthly, and after each statement upload), kept `snapshots.keep_months`
    (config/rules/profile.yaml). `consent_refs` names the consents whose data it was computed from; a snapshot is
    deleted once any of them is revoked or ends (AGENTS rule 4)."""

    __tablename__ = "profile_snapshots"
    __table_args__ = (
        one_of("reason", SNAPSHOT_REASONS),
        Index("ix_profile_snapshots_user_month", "user_id", "month"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    # The first day of the month the snapshot stands for.
    month: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(10), nullable=False)
    taken_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    figures: Mapped[dict[str, Any]] = mapped_column(EncryptedJSON("profile_snapshots.figures"), nullable=False)
    consent_refs: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)


class BudgetPlan(RecordMixin, Base):
    """One category of the user's monthly budget plan (C6). Without rows, the plan is the default from the profile's
    3-month averages (config/rules/budget.yaml), computed on read and never stored."""

    __tablename__ = "budget_plans"
    __table_args__ = (
        one_of("source", BUDGET_SOURCES),
        UniqueConstraint("user_id", "category"),
        CheckConstraint("amount >= 0", name="amount_nonnegative"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money(), nullable=False)
    source: Mapped[str] = mapped_column(String(10), nullable=False, default="user")


class PlanScenario(RecordMixin, Base):
    """A named what-if the user saved (C7): the scenario list as POST /plan/simulate takes it. The name and the list
    are the user's own words and numbers, so both are sealed."""

    __tablename__ = "plan_scenarios"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False, index=True)
    name: Mapped[str] = mapped_column(EncryptedString("plan_scenarios.name"), nullable=False)
    scenarios: Mapped[list[dict[str, Any]]] = mapped_column(
        EncryptedJSON("plan_scenarios.scenarios"), nullable=False, default=list
    )
    # The goal freed money goes to first, when the user chose one (no FK: a deleted goal leaves the scenario as is).
    allocate_to: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class NudgeLog(RecordMixin, Base):
    """When the coach nudged the user about a category or a goal (C8, core/signals/drift.py), so the limit of one
    nudge per key per `nudges.per_key_days` (config/rules/budget.yaml) holds even after the alert itself is gone.
    No amounts are kept: the alert holds those."""

    __tablename__ = "nudge_log"
    __table_args__ = (
        one_of("kind", NUDGE_KINDS),
        Index("ix_nudge_log_user_key", "user_id", "key"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, _user_fk(), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    # "budget_drift:shopping", "goal_slip:<goal id>".
    key: Mapped[str] = mapped_column(String(120), nullable=False)
    sent_on: Mapped[date] = mapped_column(Date, nullable=False)
    alert_key: Mapped[str] = mapped_column(String(200), nullable=False)


# --- Audit ledger ---------------------------------------------------------------------------------------------


class AuditLog(RecordMixin, Base):
    """Append-only, hash-chained: hash = sha256(prev_hash + canonical_json(entry)). See core/gateway/audit.py."""

    __tablename__ = "audit_log"

    seq: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), nullable=False, unique=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    on_behalf_of_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    tool: Mapped[str | None] = mapped_column(String(120))
    consent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    case_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    payload_hash: Mapped[str | None] = mapped_column(String(64))
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
