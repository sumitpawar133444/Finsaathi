from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Final

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from core.config import get_settings

# SQLite allows one writer at a time; Python's default wait for the lock is 5 s, after which the request fails. A
# sign-in that lands during a demo seed or the signals job should wait for it instead.
SQLITE_BUSY_TIMEOUT_SECONDS: Final = 30.0


def make_engine(url: str, *, sqlite_busy_timeout: float = SQLITE_BUSY_TIMEOUT_SECONDS, **kwargs: Any) -> Engine:
    if url.startswith("sqlite"):
        kwargs.setdefault("connect_args", {"check_same_thread": False, "timeout": sqlite_busy_timeout})
    engine = create_engine(url, **kwargs)
    if engine.dialect.name == "sqlite":
        in_memory = engine.url.database in (None, "", ":memory:")

        @event.listens_for(engine, "connect")
        def _configure_sqlite(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            # SQLite ignores ON DELETE CASCADE (consent revocation relies on it) unless this is on.
            cursor.execute("PRAGMA foreign_keys=ON")
            if not in_memory:
                # WAL: reads (/me, the home page) carry on while a write is in progress.
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return engine


def is_database_busy(error: BaseException) -> bool:
    """SQLite's "database is locked": another write held the lock for longer than the busy timeout."""
    return isinstance(error, OperationalError) and "database is locked" in str(error.orig or error)


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = make_engine(get_settings().sqlalchemy_url, pool_pre_ping=True)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _session_factory


def configure(engine: Engine | None) -> None:
    """Point the app at a specific engine (tests), or back to settings with None."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = None


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
