from __future__ import annotations

import uuid
from datetime import datetime
from itertools import pairwise

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session

from core.clock import IST, get_clock
from core.gateway.audit import GENESIS_HASH, append_audit, compute_hash, entry_fields, verify_audit_chain
from core.security.canonical import payload_hash
from db.models import AuditLog


def write_chain(session: Session, count: int = 5) -> list[AuditLog]:
    case_id = uuid.uuid4()
    rows = [
        append_audit(
            session,
            action=f"test.event.{n}",
            actor_user_id=uuid.uuid4(),
            case_id=case_id,
            tool="insurer.get_policy",
            payload={"n": n, "amount": "14200.00"},
        )
        for n in range(count)
    ]
    session.commit()
    return rows


def drop_guards(engine: Engine) -> None:
    """Simulate an attacker with database access: remove the append-only triggers first."""
    with engine.begin() as connection:
        connection.execute(text("DROP TRIGGER audit_log_no_update"))
        connection.execute(text("DROP TRIGGER audit_log_no_delete"))


def test_chain_links_every_entry(session: Session) -> None:
    rows = write_chain(session)
    assert rows[0].prev_hash == GENESIS_HASH
    for previous, current in pairwise(rows):
        assert current.prev_hash == previous.hash
        assert current.seq == previous.seq + 1
    for row in rows:
        assert row.hash == compute_hash(row.prev_hash, entry_fields(row))
    result = verify_audit_chain(session)
    assert (result.ok, result.checked, result.head_seq, result.head_hash) == (True, 5, 5, rows[-1].hash)


def test_stores_only_the_payload_hash(session: Session) -> None:
    row = append_audit(session, action="test.payload", payload={"phone": "+910000000101"})
    assert row.payload_hash == payload_hash({"phone": "+910000000101"})
    assert "+910000000101" not in str(entry_fields(row))


def test_empty_chain_verifies(session: Session) -> None:
    assert verify_audit_chain(session).ok


def test_hash_uses_the_fixture_clock(session: Session) -> None:
    get_clock().travel_to(datetime(2026, 12, 9, 2, 10, tzinfo=IST), freeze=True)
    row = append_audit(session, action="test.clock")
    assert row.created_at == datetime(2026, 12, 9, 2, 10, tzinfo=IST)
    assert entry_fields(row)["at"] == "2026-12-08T20:40:00.000000+00:00"
    session.commit()
    assert verify_audit_chain(session).ok


def test_database_blocks_updates_and_deletes(engine: Engine, session: Session) -> None:
    write_chain(session, 2)
    for statement in ("UPDATE audit_log SET action = 'x' WHERE seq = 1", "DELETE FROM audit_log WHERE seq = 1"):
        with pytest.raises(DatabaseError, match="append-only"), engine.begin() as connection:
            connection.execute(text(statement))


def test_tampering_with_an_entry_is_detected(engine: Engine, session: Session) -> None:
    write_chain(session)
    drop_guards(engine)
    with engine.begin() as connection:
        connection.execute(text("UPDATE audit_log SET action = 'test.innocent' WHERE seq = 3"))
    session.expire_all()
    result = verify_audit_chain(session)
    assert (result.ok, result.first_bad_seq, result.checked) == (False, 3, 2)
    assert "modified" in (result.reason or "")


def test_rehashing_a_tampered_entry_breaks_the_next_link(engine: Engine, session: Session) -> None:
    write_chain(session)
    drop_guards(engine)
    session.expire_all()
    target = session.execute(select(AuditLog).where(AuditLog.seq == 3)).scalar_one()
    forged = compute_hash(target.prev_hash, {**entry_fields(target), "action": "test.innocent"})
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE audit_log SET action = 'test.innocent', hash = :h WHERE seq = 3"), {"h": forged}
        )
    session.expire_all()
    result = verify_audit_chain(session)
    assert (result.ok, result.first_bad_seq) == (False, 4)
    assert "prev_hash" in (result.reason or "")


def test_deleting_an_entry_is_detected(engine: Engine, session: Session) -> None:
    write_chain(session)
    drop_guards(engine)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM audit_log WHERE seq = 2"))
    session.expire_all()
    result = verify_audit_chain(session)
    assert (result.ok, result.first_bad_seq) == (False, 3)
    assert "sequence gap" in (result.reason or "")


def test_changing_a_payload_hash_is_detected(engine: Engine, session: Session) -> None:
    write_chain(session)
    drop_guards(engine)
    with engine.begin() as connection:
        connection.execute(text("UPDATE audit_log SET payload_hash = :h WHERE seq = 5"), {"h": "f" * 64})
    session.expire_all()
    assert verify_audit_chain(session).first_bad_seq == 5
