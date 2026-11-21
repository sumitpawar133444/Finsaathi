"""vault: document title, type, size and hash; shares with Family Circle members

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-07 18:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("vault_documents", sa.Column("title", sa.LargeBinary(), nullable=True))
    op.add_column("vault_documents", sa.Column("content_type", sa.String(length=60), nullable=True))
    op.add_column("vault_documents", sa.Column("size_bytes", sa.Integer(), nullable=True))
    op.add_column("vault_documents", sa.Column("sha256", sa.String(length=64), nullable=True))
    op.create_table(
        "vault_shares",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("member_user_id", sa.Uuid(), nullable=False),
        sa.Column("shared_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["vault_documents.id"],
            name=op.f("fk_vault_shares_document_id_vault_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["member_user_id"], ["users.id"], name=op.f("fk_vault_shares_member_user_id_users"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["shared_by_user_id"],
            ["users.id"],
            name=op.f("fk_vault_shares_shared_by_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vault_shares")),
        sa.UniqueConstraint("document_id", "member_user_id", name=op.f("uq_vault_shares_document_id_member_user_id")),
    )
    op.create_index(op.f("ix_vault_shares_document_id"), "vault_shares", ["document_id"], unique=False)
    op.create_index(op.f("ix_vault_shares_member_user_id"), "vault_shares", ["member_user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_vault_shares_member_user_id"), table_name="vault_shares")
    op.drop_index(op.f("ix_vault_shares_document_id"), table_name="vault_shares")
    op.drop_table("vault_shares")
    for column in ("sha256", "size_bytes", "content_type", "title"):
        op.drop_column("vault_documents", column)
