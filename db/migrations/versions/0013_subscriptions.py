"""subscriptions and statement review: subscription_feedback, statement_imports.review and the subscriptions intent
(FinSaathi Coach C2, C5)

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-21 15:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INTENTS_BEFORE = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'investment_advice', 'goal', 'protection', 'specialist', 'greeting', 'general'"
)
INTENTS_AFTER = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', "
    "'what_if', 'net_worth', 'credit', 'investment_advice', 'subscriptions', 'goal', 'protection', 'specialist', "
    "'greeting', 'general'"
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


def upgrade() -> None:
    op.create_table(
        "subscription_feedback",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("subscription_id", sa.Uuid(), nullable=False),
        sa.Column("answer", sa.String(length=10), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("merchant", sa.LargeBinary(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("cadence", sa.String(length=10), nullable=False),
        sa.Column("yearly_cost", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "answer IN ('using', 'not_using', 'ignore')", name=op.f("ck_subscription_feedback_answer_allowed")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_subscription_feedback_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subscription_feedback")),
        sa.UniqueConstraint(
            "user_id", "subscription_id", name=op.f("uq_subscription_feedback_user_id_subscription_id")
        ),
    )
    op.create_index(op.f("ix_subscription_feedback_user_id"), "subscription_feedback", ["user_id"], unique=False)
    with op.batch_alter_table("statement_imports", schema=None) as batch_op:
        batch_op.add_column(sa.Column("review", _json(), nullable=False, server_default=sa.text("'[]'")))
    with op.batch_alter_table("statement_imports", schema=None) as batch_op:
        batch_op.alter_column("review", server_default=None)
    _allow_intents(INTENTS_AFTER)


def downgrade() -> None:
    for table in INTENT_TABLES:
        op.execute(f"UPDATE {table} SET intent = 'general' WHERE intent = 'subscriptions'")
    _allow_intents(INTENTS_BEFORE)
    with op.batch_alter_table("statement_imports", schema=None) as batch_op:
        batch_op.drop_column("review")
    op.drop_index(op.f("ix_subscription_feedback_user_id"), table_name="subscription_feedback")
    op.drop_table("subscription_feedback")
