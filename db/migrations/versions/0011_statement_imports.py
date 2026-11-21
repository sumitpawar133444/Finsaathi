"""statement imports: uploads under a statement_import consent, transactions.import_id and fingerprint, and the
investment_advice intent (FinSaathi Coach C0, C1)

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-21 10:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INTENTS_BEFORE = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'goal', 'protection', 'specialist', 'greeting', 'general'"
)
INTENTS_AFTER = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'investment_advice', 'goal', 'protection', 'specialist', 'greeting', 'general'"
)
INTENT_TABLES = ("conversations", "conversation_messages")
PURPOSES_BEFORE = "'credit_report'"
PURPOSES_AFTER = "'credit_report', 'statement_import'"


def _allow_intents(intents: str) -> None:
    for table in INTENT_TABLES:
        name = op.f(f"ck_{table}_intent_allowed")
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(name, type_="check")
            batch_op.create_check_constraint(name, f"intent IN ({intents})")


def _allow_purposes(purposes: str) -> None:
    name = op.f("ck_user_consents_purpose_allowed")
    with op.batch_alter_table("user_consents", schema=None) as batch_op:
        batch_op.drop_constraint(name, type_="check")
        batch_op.create_check_constraint(name, f"purpose IN ({purposes})")


def upgrade() -> None:
    _allow_purposes(PURPOSES_AFTER)
    op.create_table(
        "statement_imports",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("consent_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("original_name", sa.LargeBinary(), nullable=True),
        sa.Column("storage_key", sa.String(length=300), nullable=False),
        sa.Column("content_type", sa.String(length=60), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("profile", sa.String(length=40), nullable=True),
        sa.Column("bank", sa.String(length=120), nullable=True),
        sa.Column("masked_account", sa.String(length=40), nullable=True),
        sa.Column("rows_parsed", sa.Integer(), nullable=False),
        sa.Column("rows_added", sa.Integer(), nullable=False),
        sa.Column("rows_duplicate", sa.Integer(), nullable=False),
        sa.Column("rows_unreadable", sa.Integer(), nullable=False),
        sa.Column("debit_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("credit_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=True),
        sa.Column("date_to", sa.Date(), nullable=True),
        sa.Column("closing_balance", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("errors", sa.LargeBinary(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('csv', 'pdf', 'sms')", name=op.f("ck_statement_imports_kind_allowed")),
        sa.CheckConstraint(
            "status IN ('completed', 'needs_review', 'failed')", name=op.f("ck_statement_imports_status_allowed")
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_statement_imports_account_id_accounts"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["consent_id"],
            ["user_consents.id"],
            name=op.f("fk_statement_imports_consent_id_user_consents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_statement_imports_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_statement_imports")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_statement_imports_storage_key")),
    )
    op.create_index(op.f("ix_statement_imports_account_id"), "statement_imports", ["account_id"], unique=False)
    op.create_index(op.f("ix_statement_imports_consent_id"), "statement_imports", ["consent_id"], unique=False)
    op.create_index(op.f("ix_statement_imports_user_id"), "statement_imports", ["user_id"], unique=False)
    op.create_index("ix_statement_imports_user_sha256", "statement_imports", ["user_id", "file_sha256"], unique=False)
    with op.batch_alter_table("transactions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("import_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("fingerprint", sa.String(length=64), nullable=True))
        batch_op.create_index(batch_op.f("ix_transactions_import_id"), ["import_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_transactions_fingerprint"), ["fingerprint"], unique=False)
        batch_op.create_foreign_key(
            batch_op.f("fk_transactions_import_id_statement_imports"),
            "statement_imports",
            ["import_id"],
            ["id"],
            ondelete="CASCADE",
        )
    _allow_intents(INTENTS_AFTER)


def downgrade() -> None:
    for table in INTENT_TABLES:
        op.execute(f"UPDATE {table} SET intent = 'general' WHERE intent = 'investment_advice'")
    _allow_intents(INTENTS_BEFORE)
    op.execute("DELETE FROM transactions WHERE import_id IS NOT NULL")
    with op.batch_alter_table("transactions", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("fk_transactions_import_id_statement_imports"), type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_transactions_fingerprint"))
        batch_op.drop_index(batch_op.f("ix_transactions_import_id"))
        batch_op.drop_column("fingerprint")
        batch_op.drop_column("import_id")
    op.drop_index("ix_statement_imports_user_sha256", table_name="statement_imports")
    op.drop_index(op.f("ix_statement_imports_user_id"), table_name="statement_imports")
    op.drop_index(op.f("ix_statement_imports_consent_id"), table_name="statement_imports")
    op.drop_index(op.f("ix_statement_imports_account_id"), table_name="statement_imports")
    op.drop_table("statement_imports")
    op.execute("DELETE FROM accounts WHERE source = 'statement'")
    op.execute("DELETE FROM user_consents WHERE purpose = 'statement_import'")
    _allow_purposes(PURPOSES_BEFORE)
