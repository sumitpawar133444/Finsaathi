from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from db.schema_check import DatabaseBehind, ensure_migrated, expected_head


def _engine_at(tmp_path: Path, revision: str | None):  # type: ignore[no-untyped-def]
    engine = create_engine(f"sqlite:///{(tmp_path / 'db.sqlite3').as_posix()}")
    if revision is not None:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            connection.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": revision})
    return engine


def test_a_database_behind_the_code_stops_the_api_with_a_clear_message(tmp_path: Path) -> None:
    with pytest.raises(DatabaseBehind, match="Run `make migrate`"):
        ensure_migrated(_engine_at(tmp_path, "0006"))


def test_an_up_to_date_database_is_fine(tmp_path: Path) -> None:
    head = expected_head()
    assert head is not None
    ensure_migrated(_engine_at(tmp_path, head))


def test_a_schema_not_managed_by_alembic_is_left_alone(tmp_path: Path) -> None:
    ensure_migrated(_engine_at(tmp_path, None))
