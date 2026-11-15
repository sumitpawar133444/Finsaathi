"""Startup guard: refuse to serve a database that is behind the code's Alembic migrations."""

from __future__ import annotations

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import Engine

from core.config import REPO_ROOT


class DatabaseBehind(RuntimeError):
    pass


def expected_head() -> str | None:
    return ScriptDirectory.from_config(Config(str(REPO_ROOT / "alembic.ini"))).get_current_head()


def ensure_migrated(engine: Engine) -> None:
    """Raise if the database is managed by Alembic but not at the newest revision.

    A schema created without Alembic (no version table, as in the tests) is left alone.
    """
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    if current is None:
        return
    head = expected_head()
    if current != head:
        raise DatabaseBehind(
            f"The database is at migration {current} but this code needs {head}. "
            "Run `make migrate` (alembic upgrade head) and start the API again."
        )
