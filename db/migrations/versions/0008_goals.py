"""goals: savings goals (M10)

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-15 12:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TYPES = (
    "'emergency_fund', 'home', 'vehicle', 'education', 'wedding', 'travel', 'retirement', 'debt_repayment', 'custom'"
)


def upgrade() -> None:
    op.create_table(
        "goals",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.LargeBinary(), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("target_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("current_savings", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("monthly_contribution", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("priority", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"type IN ({TYPES})", name=op.f("ck_goals_type_allowed")),
        sa.CheckConstraint("priority IN ('high', 'medium', 'low')", name=op.f("ck_goals_priority_allowed")),
        sa.CheckConstraint("status IN ('active', 'paused', 'completed')", name=op.f("ck_goals_status_allowed")),
        sa.CheckConstraint("target_amount > 0", name=op.f("ck_goals_target_positive")),
        sa.CheckConstraint("current_savings >= 0", name=op.f("ck_goals_savings_nonnegative")),
        sa.CheckConstraint("monthly_contribution >= 0", name=op.f("ck_goals_contribution_nonnegative")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_goals_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_goals")),
    )
    op.create_index("ix_goals_user_status", "goals", ["user_id", "status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_goals_user_status", table_name="goals")
    op.drop_table("goals")
