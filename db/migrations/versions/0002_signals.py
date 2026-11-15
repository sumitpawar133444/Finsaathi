"""signals: alert de-duplication key and Family Circle owner alias

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-07 14:20:00

Plain ADD COLUMN and CREATE INDEX, which SQLite and Postgres both apply in place (no table rebuild, so the CHECK
constraints from 0001 are untouched).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("alerts", sa.Column("dedupe_key", sa.String(length=200), nullable=True))
    op.create_index("uq_alerts_user_dedupe_key", "alerts", ["user_id", "dedupe_key"], unique=True)
    op.add_column("family_members", sa.Column("owner_alias", sa.String(length=40), nullable=True))


def downgrade() -> None:
    # Plain DROP COLUMN (SQLite 3.35+), not batch mode: a batch rebuild could lose 0001's CHECK constraints.
    op.drop_column("family_members", "owner_alias")
    op.drop_index("uq_alerts_user_dedupe_key", table_name="alerts")
    op.drop_column("alerts", "dedupe_key")
