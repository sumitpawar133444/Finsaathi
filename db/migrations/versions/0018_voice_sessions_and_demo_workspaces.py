"""voice sessions and demo workspaces: what each Gemini Live session cost, and each "Try the demo" family (G7)

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-02 18:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "demo_workspaces",
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("people", _JSON, nullable=False),
        sa.Column("aa_mode", sa.String(length=10), nullable=False),
        sa.Column("storage_keys", sa.JSON().with_variant(postgresql.ARRAY(sa.String()), "postgresql"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("aa_mode IN ('sandbox', 'synthetic')", name=op.f("ck_demo_workspaces_aa_mode_allowed")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demo_workspaces")),
        sa.UniqueConstraint("number", name=op.f("uq_demo_workspaces_number")),
    )
    with op.batch_alter_table("demo_workspaces", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_demo_workspaces_expires_at"), ["expires_at"], unique=False)

    op.create_table(
        "voice_sessions",
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("session_id", sa.String(length=64), nullable=False),
        sa.Column("trace_id", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_reason", sa.String(length=20), nullable=True),
        sa.Column("turns", sa.Integer(), nullable=False),
        sa.Column("input_audio_seconds", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("output_audio_seconds", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("tokens", _JSON, nullable=False),
        sa.Column("cost_usd", sa.Numeric(precision=10, scale=4), nullable=False),
        sa.Column("cost_basis", sa.String(length=10), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "cost_basis IN ('usage', 'estimate', 'mixed')", name=op.f("ck_voice_sessions_cost_basis_allowed")
        ),
        sa.CheckConstraint(
            "end_reason IN ('client_closed', 'cost_cap', 'duration_cap', 'input_audio_cap', 'turns_cap', 'failed')",
            name=op.f("ck_voice_sessions_end_reason_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_voice_sessions_user_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voice_sessions")),
    )
    with op.batch_alter_table("voice_sessions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_voice_sessions_started_at"), ["started_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_voice_sessions_user_id"), ["user_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("voice_sessions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_voice_sessions_user_id"))
        batch_op.drop_index(batch_op.f("ix_voice_sessions_started_at"))
    op.drop_table("voice_sessions")
    with op.batch_alter_table("demo_workspaces", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_demo_workspaces_expires_at"))
    op.drop_table("demo_workspaces")
