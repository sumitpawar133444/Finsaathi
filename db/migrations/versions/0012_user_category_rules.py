"""learned categories: user_category_rules and transactions.category_rule_id (FinSaathi Coach C4)

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-21 10:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_category_rules",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("match_kind", sa.String(length=20), nullable=False),
        sa.Column("match_value", sa.LargeBinary(), nullable=False),
        sa.Column("txn_type", sa.String(length=6), nullable=True),
        sa.Column("amount_min", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("amount_max", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("created_from_txn", sa.Uuid(), nullable=True),
        sa.Column("hits", sa.Integer(), nullable=False),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "match_kind IN ('counterparty', 'narration_contains', 'upi_handle')",
            name=op.f("ck_user_category_rules_match_kind_allowed"),
        ),
        sa.CheckConstraint("txn_type IN ('CREDIT', 'DEBIT')", name=op.f("ck_user_category_rules_txn_type_allowed")),
        sa.CheckConstraint("hits >= 0", name=op.f("ck_user_category_rules_hits_nonnegative")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_category_rules_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_category_rules")),
    )
    op.create_index(
        "ix_user_category_rules_user_disabled", "user_category_rules", ["user_id", "disabled_at"], unique=False
    )
    with op.batch_alter_table("transactions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("category_rule_id", sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f("ix_transactions_category_rule_id"), ["category_rule_id"], unique=False)
        batch_op.create_foreign_key(
            batch_op.f("fk_transactions_category_rule_id_user_category_rules"),
            "user_category_rules",
            ["category_rule_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    op.execute("UPDATE transactions SET category_source = 'rules' WHERE category_source IN ('learned', 'user')")
    with op.batch_alter_table("transactions", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("fk_transactions_category_rule_id_user_category_rules"), type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_transactions_category_rule_id"))
        batch_op.drop_column("category_rule_id")
    op.drop_index("ix_user_category_rules_user_disabled", table_name="user_category_rules")
    op.drop_table("user_category_rules")
