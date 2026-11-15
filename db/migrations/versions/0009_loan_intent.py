"""assistant: the loan intent (M11)

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-15 14:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BEFORE = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'goal', "
    "'protection', 'specialist', 'greeting', 'general'"
)
AFTER = (
    "'hospital', 'scam', 'refund', 'appeal', 'cashless', 'emi', 'cashflow', 'readiness', 'afford', 'loan', 'goal', "
    "'protection', 'specialist', 'greeting', 'general'"
)
TABLES = ("conversations", "conversation_messages")


def _allow(intents: str) -> None:
    for table in TABLES:
        name = op.f(f"ck_{table}_intent_allowed")
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_constraint(name, type_="check")
            batch_op.create_check_constraint(name, f"intent IN ({intents})")


def upgrade() -> None:
    _allow(AFTER)


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"UPDATE {table} SET intent = 'general' WHERE intent = 'loan'")
    _allow(BEFORE)
