from __future__ import annotations

import re

from sqlalchemy import ForeignKeyConstraint, LargeBinary

import db.models  # noqa: F401
from db.base import Base
from db.types import EncryptedDate, EncryptedJSON, EncryptedString

TABLES = Base.metadata.tables

SPEC_TABLES = {
    "users",
    "family_circles",
    "family_members",
    "family_scopes",
    "aa_consents",
    "fi_snapshots",
    "accounts",
    "transactions",
    "policies",
    "policy_clauses",
    "cases",
    "case_facts",
    "case_options",
    "approvals",
    "actions",
    "timeline_events",
    "alerts",
    "readiness_scores",
    "money_owed",
    "appeals",
    "vault_documents",
    "audit_log",
}


def test_every_spec_table_exists() -> None:
    # Not in the §4 table list: otp_challenges (§6.3 owner OTP acceptance, sign-in), auth_sessions (§9 Auth),
    # vault_shares (§6.4 sharing with Family Circle members), the M9 assistant's conversations, M10 goals, and M12's
    # holdings, consents outside the AA and credit reports.
    assert set(TABLES) == SPEC_TABLES | {
        "otp_challenges",
        "auth_sessions",
        "vault_shares",
        "conversations",
        "conversation_messages",
        "goals",
        "holdings",
        "user_consents",
        "credit_reports",
        # FinSaathi Coach C1 and C4: statement uploads and learned category rules.
        "statement_imports",
        "user_category_rules",
        # C5: the user's answers about their subscriptions.
        "subscription_feedback",
        # C6 and C7: profile edits and snapshots, the budget plan and saved scenarios.
        "profile_overrides",
        "profile_snapshots",
        "budget_plans",
        "plan_scenarios",
        # C8: when the coach last nudged the user about a category or goal (the weekly limit).
        "nudge_log",
        # G3: every NHCX message with its audit entry, and the hospital's claim details for a case.
        "nhcx_messages",
        "nhcx_case_details",
        # G4: strict approvals (devices, challenges, approval requests, action intents, single-use tokens).
        "approval_devices",
        "approval_challenges",
        "approval_requests",
        "action_intents",
        "approval_tokens",
        # G7: what each voice session cost, and each "Try the demo" family.
        "voice_sessions",
        "demo_workspaces",
    }


def test_every_table_has_uuid_id_and_timestamps() -> None:
    for name, table in TABLES.items():
        assert {"id", "created_at", "updated_at"} <= set(table.columns.keys()), name
        assert [column.name for column in table.primary_key.columns] == ["id"], name


def test_no_commission_payout_or_margin_columns_anywhere() -> None:
    # AGENTS rule 3: ranking never sees partner economics, so the schema never stores them next to options.
    forbidden = re.compile(r"commission|payout|margin|incentive|brokerage", re.IGNORECASE)
    offenders = [f"{t}.{c.name}" for t, table in TABLES.items() for c in table.columns if forbidden.search(c.name)]
    assert offenders == []


def test_sensitive_columns_are_encrypted_at_rest() -> None:
    encrypted = {
        f"{name}.{column.name}"
        for name, table in TABLES.items()
        for column in table.columns
        if isinstance(column.type, (EncryptedString, EncryptedDate, EncryptedJSON))
    }
    assert encrypted == {
        "users.phone",
        "users.name",
        "users.dob",
        "fi_snapshots.payload_encrypted",
        "transactions.narration",
        "transactions.counterparty",
        "appeals.draft_text",
        "appeals.letter_text",
        "vault_documents.title",
        "conversations.title",
        "conversation_messages.text",
        "conversation_messages.payload",
        "goals.name",
        "credit_reports.payload_encrypted",
        "statement_imports.original_name",
        "statement_imports.errors",
        "user_category_rules.match_value",
        "subscription_feedback.merchant",
        "profile_snapshots.figures",
        "plan_scenarios.name",
        "plan_scenarios.scenarios",
        "nhcx_messages.content_encrypted",
        "nhcx_case_details.details_encrypted",
        "approval_requests.transcript_encrypted",
    }
    for column_ref in encrypted:
        table, column = column_ref.split(".")
        # The encryption context is the column itself, so a ciphertext cannot be moved to another column.
        assert TABLES[table].columns[column].type.context == column_ref  # type: ignore[attr-defined]
        assert isinstance(TABLES[table].columns[column].type.impl_instance, LargeBinary)  # type: ignore[attr-defined]


def test_user_facing_fact_tables_carry_evidence() -> None:
    for name in ("accounts", "transactions", "policies", "case_facts", "money_owed", "holdings", "credit_reports"):
        columns = TABLES[name].columns
        for evidence in ("source", "source_ref", "observed_at"):
            assert not columns[evidence].nullable, f"{name}.{evidence}"


def test_aa_derived_rows_are_deleted_with_their_consent() -> None:
    for name in ("fi_snapshots", "accounts", "policies", "holdings"):
        fks = [fk for fk in TABLES[name].foreign_keys if fk.column.table.name == "aa_consents"]
        assert [fk.ondelete for fk in fks] == ["CASCADE"], name
    report_fk = next(fk for fk in TABLES["credit_reports"].foreign_keys if fk.column.table.name == "user_consents")
    assert report_fk.ondelete == "CASCADE"
    transactions_fk = next(fk for fk in TABLES["transactions"].foreign_keys if fk.column.table.name == "accounts")
    assert transactions_fk.ondelete == "CASCADE"


def test_audit_log_has_no_foreign_keys() -> None:
    assert not [c for c in TABLES["audit_log"].constraints if isinstance(c, ForeignKeyConstraint)]


def test_family_scope_constraint_never_allows_moving_owner_money() -> None:
    check = next(c for c in TABLES["family_scopes"].constraints if c.name and "scope_grantable" in str(c.name))
    sql = str(check.sqltext)  # type: ignore[attr-defined]
    assert "view_policy" in sql
    assert "move_owner_money" not in sql
