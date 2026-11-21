"""Sign-in while SQLite's single write lock is taken (the live demo on Render, which runs on SQLite).

A Priya seed used to hold the lock for over a minute while it parsed her PDF; every code request in that time
waited Python's default 5 s for the lock and failed with a bare 500.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError

from core.ingest.models import ParseResult
from db import session as db_session
from db.session import SQLITE_BUSY_TIMEOUT_SECONDS, is_database_busy, make_engine
from saathi_api.routers import dev
from saathi_api.seed import priya

PHONE = "+91 98765 01001"


def _database_file(engine: Engine) -> str:
    assert engine.url.database
    return engine.url.database


@contextmanager
def write_lock(path: str, *, release_after: float | None = None) -> Iterator[None]:
    """Takes SQLite's write lock from another connection, like a long seed or the signals job."""
    holder = sqlite3.connect(path, timeout=0, check_same_thread=False)
    holder.execute("BEGIN IMMEDIATE")
    timer = threading.Timer(release_after, holder.rollback) if release_after is not None else None
    if timer:
        timer.start()
    try:
        yield
    finally:
        if timer:
            timer.join()
        else:
            holder.rollback()
        holder.close()


def can_write(path: str) -> bool:
    probe = sqlite3.connect(path, timeout=0)
    try:
        probe.execute("BEGIN IMMEDIATE")
        probe.rollback()
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        probe.close()


def test_sqlite_waits_for_the_write_lock_and_reads_in_wal_mode(engine: Engine) -> None:
    assert SQLITE_BUSY_TIMEOUT_SECONDS >= 30
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_an_in_memory_database_still_works() -> None:
    memory = make_engine("sqlite://")
    with memory.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
    memory.dispose()


def test_a_code_request_waits_while_another_write_finishes(client: TestClient, engine: Engine) -> None:
    started = time.monotonic()
    with write_lock(_database_file(engine), release_after=1.0):
        response = client.post("/auth/otp/request", json={"phone": PHONE}, headers={"X-Saathi-Client": "web"})
    assert response.status_code == 202, response.text
    assert time.monotonic() - started >= 0.9


def test_reads_carry_on_while_a_write_holds_the_lock(client: TestClient, engine: Engine) -> None:
    with write_lock(_database_file(engine)):
        assert client.get("/dev/audit/verify").status_code == 200


@pytest.fixture
def impatient_engine(engine: Engine) -> Iterator[Engine]:
    """The test database with a 0.2 s wait for the lock, so a held lock fails fast."""
    quick = make_engine(f"sqlite:///{Path(_database_file(engine)).as_posix()}", sqlite_busy_timeout=0.2)
    db_session.configure(quick)
    yield quick
    db_session.configure(engine)
    quick.dispose()


def test_a_locked_database_answers_503_busy_not_500(client: TestClient, impatient_engine: Engine) -> None:
    with write_lock(_database_file(impatient_engine)):
        response = client.post("/auth/otp/request", json={"phone": PHONE}, headers={"X-Saathi-Client": "web"})
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "5"
    assert response.json()["detail"]["code"] == "busy"
    # Nothing was half-written: the same request works once the lock is free.
    again = client.post("/auth/otp/request", json={"phone": PHONE}, headers={"X-Saathi-Client": "web"})
    assert again.status_code == 202


def test_only_a_locked_database_counts_as_busy() -> None:
    assert is_database_busy(OperationalError("INSERT", {}, sqlite3.OperationalError("database is locked")))
    assert not is_database_busy(OperationalError("SELECT", {}, sqlite3.OperationalError("no such table: users")))
    assert not is_database_busy(ValueError("database is locked"))


def test_a_second_seed_while_one_runs_is_refused_at_once(client: TestClient) -> None:
    assert dev._seeding.acquire(blocking=False)
    try:
        for path in ("/dev/seed/priya?stage=none", "/dev/seed/rahul"):
            response = client.post(path)
            assert response.status_code == 409
            assert response.json()["detail"]["code"] == "seed_running"
    finally:
        dev._seeding.release()
    assert client.post("/dev/seed/priya?stage=none").status_code == 200


def test_the_priya_seed_parses_her_statements_before_it_takes_the_write_lock(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _database_file(engine)
    client.post("/auth/otp/request", json={"phone": PHONE})  # an earlier write on the same connection pool
    free_while_parsing: list[bool] = []
    original = priya.parsed_statement

    def parse_and_check(name: str) -> ParseResult:
        free_while_parsing.append(can_write(path))
        return original(name)

    monkeypatch.setattr(priya, "parsed_statement", parse_and_check)
    response = client.post("/dev/seed/priya?stage=start")
    assert response.status_code == 200, response.text
    assert free_while_parsing and all(free_while_parsing)
    assert response.json()["counts"]["imports"] == 3
