"""approvals: devices, challenges, approval requests, action intents and single-use approval tokens (G4)

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-02 15:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "approval_devices",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("platform", sa.String(length=10), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("credential_id", sa.String(length=512), nullable=False),
        sa.Column("public_key", sa.Text(), nullable=False),
        sa.Column("sign_count", sa.Integer(), nullable=False),
        sa.Column(
            "attestation", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False
        ),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("platform IN ('android', 'ios', 'web')", name=op.f("ck_approval_devices_platform_allowed")),
        sa.CheckConstraint("status IN ('active', 'revoked')", name=op.f("ck_approval_devices_status_allowed")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_approval_devices_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_approval_devices")),
        sa.UniqueConstraint("credential_id", name=op.f("uq_approval_devices_credential_id")),
    )
    with op.batch_alter_table("approval_devices", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_approval_devices_user_id"), ["user_id"], unique=False)

    op.create_table(
        "approval_requests",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("option_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("required_approver_user_id", sa.Uuid(), nullable=False),
        sa.Column("bundle_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("read_back", sa.Text(), nullable=False),
        sa.Column("amounts", sa.JSON().with_variant(postgresql.ARRAY(sa.String()), "postgresql"), nullable=False),
        sa.Column("kfs", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=True),
        sa.Column("kfs_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("spoken_attempts", sa.Integer(), nullable=False),
        sa.Column("transcript_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column("transcript_sha256", sa.String(length=64), nullable=True),
        sa.Column("audio_sha256", sa.String(length=64), nullable=True),
        sa.Column("spoken_source", sa.String(length=20), nullable=True),
        sa.Column("spoken_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("device_id", sa.Uuid(), nullable=True),
        sa.Column("signature_sha256", sa.String(length=64), nullable=True),
        sa.Column("signed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('awaiting_kfs', 'awaiting_spoken', 'awaiting_signature', 'approved', 'executed', "
            "'cancelled', 'expired')",
            name=op.f("ck_approval_requests_status_allowed"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], name=op.f("fk_approval_requests_actor_user_id_users"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_approval_requests_case_id_cases"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["device_id"], ["approval_devices.id"], name=op.f("fk_approval_requests_device_id_approval_devices")
        ),
        sa.ForeignKeyConstraint(
            ["option_id"], ["case_options.id"], name=op.f("fk_approval_requests_option_id_case_options")
        ),
        sa.ForeignKeyConstraint(
            ["required_approver_user_id"],
            ["users.id"],
            name=op.f("fk_approval_requests_required_approver_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["signed_by_user_id"],
            ["users.id"],
            name=op.f("fk_approval_requests_signed_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_approval_requests")),
        sa.UniqueConstraint("bundle_hash", name=op.f("uq_approval_requests_bundle_hash")),
    )
    with op.batch_alter_table("approval_requests", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_approval_requests_actor_user_id"), ["actor_user_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_approval_requests_case_id"), ["case_id"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_approval_requests_required_approver_user_id"), ["required_approver_user_id"], unique=False
        )

    op.create_table(
        "action_intents",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("tool", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("counterparty", sa.String(length=160), nullable=False),
        sa.Column("account_or_policy_ref", sa.String(length=120), nullable=True),
        sa.Column("acting_for_user_id", sa.Uuid(), nullable=True),
        sa.Column("nonce", sa.String(length=64), nullable=False),
        sa.Column("intent_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "args", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False
        ),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False),
        sa.Column("canonical", sa.Text(), nullable=False),
        sa.Column("intent_hash", sa.String(length=64), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], name=op.f("fk_action_intents_case_id_cases"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["approval_requests.id"],
            name=op.f("fk_action_intents_request_id_approval_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_action_intents")),
        sa.UniqueConstraint("intent_hash", name=op.f("uq_action_intents_intent_hash")),
    )
    with op.batch_alter_table("action_intents", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_action_intents_case_id"), ["case_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_action_intents_idempotency_key"), ["idempotency_key"], unique=False)
        batch_op.create_index(batch_op.f("ix_action_intents_request_id"), ["request_id"], unique=False)

    op.create_table(
        "approval_challenges",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.String(length=10), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=True),
        sa.Column("device_id", sa.Uuid(), nullable=True),
        sa.Column("platform", sa.String(length=10), nullable=True),
        sa.Column("challenge", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("purpose IN ('register', 'sign')", name=op.f("ck_approval_challenges_purpose_allowed")),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["approval_devices.id"],
            name=op.f("fk_approval_challenges_device_id_approval_devices"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["approval_requests.id"],
            name=op.f("fk_approval_challenges_request_id_approval_requests"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_approval_challenges_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_approval_challenges")),
        sa.UniqueConstraint("challenge", name=op.f("uq_approval_challenges_challenge")),
    )
    with op.batch_alter_table("approval_challenges", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_approval_challenges_request_id"), ["request_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_approval_challenges_user_id"), ["user_id"], unique=False)

    op.create_table(
        "approval_tokens",
        sa.Column("intent_id", sa.Uuid(), nullable=False),
        sa.Column("intent_hash", sa.String(length=64), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["intent_id"],
            ["action_intents.id"],
            name=op.f("fk_approval_tokens_intent_id_action_intents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_approval_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_approval_tokens_token_hash")),
    )
    with op.batch_alter_table("approval_tokens", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_approval_tokens_intent_id"), ["intent_id"], unique=False)

    with op.batch_alter_table("actions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("approval_token_id", sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f("ix_actions_approval_token_id"), ["approval_token_id"], unique=False)
        batch_op.create_foreign_key(
            batch_op.f("fk_actions_approval_token_id_approval_tokens"), "approval_tokens", ["approval_token_id"], ["id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("actions", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("fk_actions_approval_token_id_approval_tokens"), type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_actions_approval_token_id"))
        batch_op.drop_column("approval_token_id")

    with op.batch_alter_table("approval_tokens", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_approval_tokens_intent_id"))

    op.drop_table("approval_tokens")
    with op.batch_alter_table("approval_challenges", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_approval_challenges_user_id"))
        batch_op.drop_index(batch_op.f("ix_approval_challenges_request_id"))

    op.drop_table("approval_challenges")
    with op.batch_alter_table("action_intents", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_action_intents_request_id"))
        batch_op.drop_index(batch_op.f("ix_action_intents_case_id"))
        batch_op.drop_index(batch_op.f("ix_action_intents_idempotency_key"))

    op.drop_table("action_intents")
    with op.batch_alter_table("approval_requests", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_approval_requests_required_approver_user_id"))
        batch_op.drop_index(batch_op.f("ix_approval_requests_case_id"))
        batch_op.drop_index(batch_op.f("ix_approval_requests_actor_user_id"))

    op.drop_table("approval_requests")
    with op.batch_alter_table("approval_devices", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_approval_devices_user_id"))

    op.drop_table("approval_devices")
