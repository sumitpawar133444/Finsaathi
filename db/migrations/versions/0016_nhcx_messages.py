"""nhcx messages and case details: every NHCX message with its audit entry; the encrypted claim details (G3)

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-01 18:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "nhcx_messages",
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("direction", sa.String(length=10), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("path", sa.String(length=80), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("api_call_id", sa.String(length=64), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("workflow_id", sa.String(length=10), nullable=True),
        sa.Column("protocol_status", sa.String(length=40), nullable=True),
        sa.Column("sender_code", sa.String(length=80), nullable=True),
        sa.Column("recipient_code", sa.String(length=80), nullable=True),
        sa.Column("outcome", sa.String(length=30), nullable=True),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("authenticated", sa.Boolean(), nullable=False),
        sa.Column("content_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column("audit_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("direction IN ('outbound', 'inbound')", name=op.f("ck_nhcx_messages_direction_allowed")),
        sa.CheckConstraint("kind IN ('eligibility', 'preauth', 'error')", name=op.f("ck_nhcx_messages_kind_allowed")),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_nhcx_messages_case_id_cases"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["audit_id"], ["audit_log.id"], name=op.f("fk_nhcx_messages_audit_id_audit_log")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nhcx_messages")),
        sa.UniqueConstraint("api_call_id", name=op.f("uq_nhcx_messages_api_call_id")),
    )
    op.create_index(op.f("ix_nhcx_messages_case_id"), "nhcx_messages", ["case_id"], unique=False)
    op.create_index("ix_nhcx_messages_correlation", "nhcx_messages", ["correlation_id", "created_at"], unique=False)
    op.create_table(
        "nhcx_case_details",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("details_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("saved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_nhcx_case_details_case_id_cases"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["saved_by_user_id"],
            ["users.id"],
            name=op.f("fk_nhcx_case_details_saved_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nhcx_case_details")),
        sa.UniqueConstraint("case_id", name=op.f("uq_nhcx_case_details_case_id")),
    )


def downgrade() -> None:
    op.drop_table("nhcx_case_details")
    op.drop_index("ix_nhcx_messages_correlation", table_name="nhcx_messages")
    op.drop_index(op.f("ix_nhcx_messages_case_id"), table_name="nhcx_messages")
    op.drop_table("nhcx_messages")
