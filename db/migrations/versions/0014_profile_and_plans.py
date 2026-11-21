"""profile and plans: profile_overrides, profile_snapshots, budget_plans, plan_scenarios and the scenario intent
(FinSaathi Coach C6, C7)

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-21 18:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INTENTS_BEFORE = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'investment_advice', 'subscriptions', 'goal', 'protection', 'specialist', "
    "'greeting', 'general'"
)
INTENTS_AFTER = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'investment_advice', 'subscriptions', 'scenario', 'goal', 'protection', "
    "'specialist', 'greeting', 'general'"
)
INTENT_TABLES = ("conversations", "conversation_messages")


def _json() -> sa.types.TypeEngine[object]:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _allow_intents(intents: str) -> None:
    for table in INTENT_TABLES:
        name = op.f(f"ck_{table}_intent_allowed")
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(name, type_="check")
            batch_op.create_check_constraint(name, f"intent IN ({intents})")


def _record_columns() -> list[sa.Column[object]]:
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def _user_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["user_id"], ["users.id"], name=op.f(f"fk_{table}_user_id_users"), ondelete="CASCADE"
    )


def upgrade() -> None:
    op.create_table(
        "profile_overrides",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("value", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("set_at", sa.DateTime(timezone=True), nullable=False),
        *_record_columns(),
        sa.CheckConstraint(
            "key IN ('income', 'rent', 'emergency_fund_target_months')", name=op.f("ck_profile_overrides_key_allowed")
        ),
        sa.CheckConstraint("value >= 0", name=op.f("ck_profile_overrides_value_nonnegative")),
        _user_fk("profile_overrides"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profile_overrides")),
        sa.UniqueConstraint("user_id", "key", name=op.f("uq_profile_overrides_user_id_key")),
    )
    op.create_index(op.f("ix_profile_overrides_user_id"), "profile_overrides", ["user_id"], unique=False)

    op.create_table(
        "profile_snapshots",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("reason", sa.String(length=10), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("figures", sa.LargeBinary(), nullable=False),
        sa.Column("consent_refs", _json(), nullable=False),
        *_record_columns(),
        sa.CheckConstraint("reason IN ('monthly', 'import', 'edit')", name=op.f("ck_profile_snapshots_reason_allowed")),
        _user_fk("profile_snapshots"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profile_snapshots")),
    )
    op.create_index("ix_profile_snapshots_user_month", "profile_snapshots", ["user_id", "month"], unique=False)

    op.create_table(
        "budget_plans",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("source", sa.String(length=10), nullable=False),
        *_record_columns(),
        sa.CheckConstraint("source IN ('user', 'seed')", name=op.f("ck_budget_plans_source_allowed")),
        sa.CheckConstraint("amount >= 0", name=op.f("ck_budget_plans_amount_nonnegative")),
        _user_fk("budget_plans"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_budget_plans")),
        sa.UniqueConstraint("user_id", "category", name=op.f("uq_budget_plans_user_id_category")),
    )
    op.create_index(op.f("ix_budget_plans_user_id"), "budget_plans", ["user_id"], unique=False)

    op.create_table(
        "plan_scenarios",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.LargeBinary(), nullable=False),
        sa.Column("scenarios", sa.LargeBinary(), nullable=False),
        sa.Column("allocate_to", sa.Uuid(), nullable=True),
        *_record_columns(),
        _user_fk("plan_scenarios"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plan_scenarios")),
    )
    op.create_index(op.f("ix_plan_scenarios_user_id"), "plan_scenarios", ["user_id"], unique=False)
    _allow_intents(INTENTS_AFTER)


def downgrade() -> None:
    for table in INTENT_TABLES:
        op.execute(f"UPDATE {table} SET intent = 'general' WHERE intent = 'scenario'")
    _allow_intents(INTENTS_BEFORE)
    op.drop_index(op.f("ix_plan_scenarios_user_id"), table_name="plan_scenarios")
    op.drop_table("plan_scenarios")
    op.drop_index(op.f("ix_budget_plans_user_id"), table_name="budget_plans")
    op.drop_table("budget_plans")
    op.drop_index("ix_profile_snapshots_user_month", table_name="profile_snapshots")
    op.drop_table("profile_snapshots")
    op.drop_index(op.f("ix_profile_overrides_user_id"), table_name="profile_overrides")
    op.drop_table("profile_overrides")
