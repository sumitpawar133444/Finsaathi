"""money picture: holdings, consents outside the AA, credit reports, and the what_if, net_worth and credit intents (M12)

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-15 18:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', 'goal', "
    "'protection', 'specialist', 'greeting', 'general'"
)
AFTER = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'goal', 'protection', 'specialist', 'greeting', 'general'"
)
INTENT_TABLES = ("conversations", "conversation_messages")
NEW_INTENTS = ("what_if", "net_worth", "credit")
CLASSES = "'fixed_deposit', 'mutual_fund', 'equity', 'gold', 'retirement'"


def _json() -> sa.types.TypeEngine[object]:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _string_list() -> sa.types.TypeEngine[object]:
    return sa.JSON().with_variant(postgresql.ARRAY(sa.String()), "postgresql")


def _allow(intents: str) -> None:
    for table in INTENT_TABLES:
        name = op.f(f"ck_{table}_intent_allowed")
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(name, type_="check")
            batch_op.create_check_constraint(name, f"intent IN ({intents})")


def upgrade() -> None:
    op.create_table(
        "holdings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("consent_id", sa.Uuid(), nullable=False),
        sa.Column("fi_type", sa.String(length=40), nullable=False),
        sa.Column("asset_class", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("institution", sa.String(length=120), nullable=False),
        sa.Column("masked_ref", sa.String(length=40), nullable=False),
        sa.Column("units", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("current_value", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("cost_value", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("valued_on", sa.Date(), nullable=False),
        sa.Column("details", _json(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("source_ref", sa.String(length=300), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"asset_class IN ({CLASSES})", name=op.f("ck_holdings_asset_class_allowed")),
        sa.CheckConstraint("current_value >= 0", name=op.f("ck_holdings_value_nonnegative")),
        sa.ForeignKeyConstraint(
            ["consent_id"], ["aa_consents.id"], name=op.f("fk_holdings_consent_id_aa_consents"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_holdings_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_holdings")),
    )
    op.create_index(op.f("ix_holdings_consent_id"), "holdings", ["consent_id"], unique=False)
    op.create_index(op.f("ix_holdings_user_id"), "holdings", ["user_id"], unique=False)

    op.create_table(
        "user_consents",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("used_by", _string_list(), nullable=False),
        sa.Column("text_version", sa.String(length=20), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("purpose IN ('credit_report')", name=op.f("ck_user_consents_purpose_allowed")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_consents_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_consents")),
    )
    op.create_index("ix_user_consents_user_purpose", "user_consents", ["user_id", "purpose"], unique=False)

    op.create_table(
        "credit_reports",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("consent_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("report_ref", sa.String(length=80), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("payload_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("source_ref", sa.String(length=300), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["consent_id"],
            ["user_consents.id"],
            name=op.f("fk_credit_reports_consent_id_user_consents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_credit_reports_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_reports")),
    )
    op.create_index(op.f("ix_credit_reports_consent_id"), "credit_reports", ["consent_id"], unique=False)
    op.create_index(op.f("ix_credit_reports_user_id"), "credit_reports", ["user_id"], unique=False)

    _allow(AFTER)


def downgrade() -> None:
    for table in INTENT_TABLES:
        listed = ", ".join(f"'{intent}'" for intent in NEW_INTENTS)
        op.execute(f"UPDATE {table} SET intent = 'general' WHERE intent IN ({listed})")
    _allow(BEFORE)
    op.drop_index(op.f("ix_credit_reports_user_id"), table_name="credit_reports")
    op.drop_index(op.f("ix_credit_reports_consent_id"), table_name="credit_reports")
    op.drop_table("credit_reports")
    op.drop_index("ix_user_consents_user_purpose", table_name="user_consents")
    op.drop_table("user_consents")
    op.drop_index(op.f("ix_holdings_user_id"), table_name="holdings")
    op.drop_index(op.f("ix_holdings_consent_id"), table_name="holdings")
    op.drop_table("holdings")
