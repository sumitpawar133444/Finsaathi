"""recover: appeal letters, citations and grievance refs; money-owed payee, dispute case and resolution

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-07 15:00:00

ADD COLUMN and CREATE INDEX only. The money_owed -> cases link is enforced in the application (an ALTER that adds
a foreign key would rebuild the table on SQLite).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("appeals", sa.Column("letter_text", sa.LargeBinary(), nullable=True))
    op.add_column(
        "appeals",
        sa.Column(
            "citations",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
            server_default="[]",
        ),
    )
    op.add_column("appeals", sa.Column("drafted_by", sa.String(length=20), nullable=True))
    op.add_column("appeals", sa.Column("grievance_ref", sa.String(length=80), nullable=True))
    op.add_column("money_owed", sa.Column("payee", sa.String(length=160), nullable=True))
    op.add_column("money_owed", sa.Column("case_id", sa.Uuid(), nullable=True))
    op.add_column("money_owed", sa.Column("resolved_on", sa.Date(), nullable=True))
    op.create_index("uq_money_owed_user_txn_ref", "money_owed", ["user_id", "txn_ref"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_money_owed_user_txn_ref", table_name="money_owed")
    for column in ("resolved_on", "case_id", "payee"):
        op.drop_column("money_owed", column)
    for column in ("grievance_ref", "drafted_by", "citations", "letter_text"):
        op.drop_column("appeals", column)
