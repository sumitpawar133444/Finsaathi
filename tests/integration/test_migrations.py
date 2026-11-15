from __future__ import annotations

import io
import uuid
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError

from tests.conftest import alembic_config, sqlite_url


def test_upgrade_creates_every_table(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names())
    assert {"users", "audit_log", "policy_clauses", "transactions", "alembic_version"} <= tables


def test_models_and_migrations_agree(migrated_template: Path) -> None:
    # Fails if a model changes without a migration (alembic check runs autogenerate against the migrated DB).
    command.check(alembic_config(sqlite_url(migrated_template)))


def test_downgrade_and_upgrade_round_trip(tmp_path: Path) -> None:
    config = alembic_config(sqlite_url(tmp_path / "roundtrip.sqlite3"))
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")


def test_postgres_sql_enables_pgvector_and_append_only_triggers() -> None:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        command.upgrade(alembic_config("postgresql+psycopg://user:pw@localhost/saathi"), "head", sql=True)
    sql = buffer.getvalue()
    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql
    assert "embedding VECTOR(1536)" in sql
    assert "BEFORE UPDATE OR DELETE ON audit_log" in sql
    assert "BEFORE TRUNCATE ON audit_log" in sql
    assert "phone BYTEA NOT NULL" in sql
    assert "fi_types VARCHAR[] NOT NULL" in sql


def test_database_refuses_the_never_grantable_scope(engine: Engine) -> None:
    now = datetime.now(UTC).replace(tzinfo=None).isoformat(sep=" ")
    with engine.begin() as connection:
        user, circle, member = (uuid.uuid4().hex for _ in range(3))
        connection.execute(
            text(
                "INSERT INTO users (id, phone, phone_lookup, name, language, created_at, updated_at) "
                "VALUES (:id, x'00', :lookup, x'00', 'en', :now, :now)"
            ),
            {"id": user, "lookup": "lookup-" + user, "now": now},
        )
        connection.execute(
            text("INSERT INTO family_circles (id, owner_user_id, created_at, updated_at) VALUES (:id, :u, :now, :now)"),
            {"id": circle, "u": user, "now": now},
        )
        connection.execute(
            text(
                "INSERT INTO family_members (id, circle_id, member_user_id, relation, status, created_at, updated_at)"
                " VALUES (:id, :c, :u, 'son', 'active', :now, :now)"
            ),
            {"id": member, "c": circle, "u": user, "now": now},
        )
    with pytest.raises(IntegrityError, match="scope_grantable"), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO family_scopes (id, member_id, scope, granted_at, created_at, updated_at) "
                "VALUES (:id, :m, 'move_owner_money', :now, :now, :now)"
            ),
            {"id": uuid.uuid4().hex, "m": member, "now": now},
        )
