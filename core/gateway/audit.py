"""Hash-chained, append-only audit log (spec §6.17).

    hash = sha256(prev_hash + canonical_json(entry))

`entry` is every stored field except `hash` and `prev_hash` (which is the prefix). The first entry chains from
GENESIS_HASH. Payloads are never stored, only their hash, so the log holds no document contents or PII.

The database also blocks UPDATE and DELETE on audit_log (triggers in the initial migration). The chain catches what
the triggers cannot: edits by someone who can drop them. Truncating the newest entries leaves a valid shorter
chain, so anchor `head_hash` somewhere outside the database (the daily verification job in M8) to detect that.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.security.canonical import canonical_json, payload_hash, sha256_hex
from db.models import AuditLog

GENESIS_HASH = "0" * 64
# Postgres advisory lock key that serialises appends so two writers never extend the same head.
_APPEND_LOCK_KEY = 0x5AA7_0A0D


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def _opt(value: uuid.UUID | None) -> str | None:
    return None if value is None else str(value)


def entry_fields(row: AuditLog) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "seq": row.seq,
        "at": _iso(row.created_at),
        "actor_user_id": _opt(row.actor_user_id),
        "on_behalf_of_user_id": _opt(row.on_behalf_of_user_id),
        "action": row.action,
        "tool": row.tool,
        "consent_id": _opt(row.consent_id),
        "case_id": _opt(row.case_id),
        "payload_hash": row.payload_hash,
    }


def compute_hash(prev_hash: str, fields: Mapping[str, Any]) -> str:
    return sha256_hex(prev_hash + canonical_json(dict(fields)))


def append_audit(
    session: Session,
    *,
    action: str,
    actor_user_id: uuid.UUID | None = None,
    on_behalf_of_user_id: uuid.UUID | None = None,
    tool: str | None = None,
    consent_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
    payload: Any = None,
) -> AuditLog:
    """Append one entry and flush it. The caller's transaction commits it together with the change it records."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _APPEND_LOCK_KEY})
    head = session.execute(select(AuditLog).order_by(AuditLog.seq.desc()).limit(1)).scalar_one_or_none()
    now = utcnow()
    row = AuditLog(
        id=uuid.uuid4(),
        seq=1 if head is None else head.seq + 1,
        created_at=now,
        updated_at=now,
        actor_user_id=actor_user_id,
        on_behalf_of_user_id=on_behalf_of_user_id,
        action=action,
        tool=tool,
        consent_id=consent_id,
        case_id=case_id,
        payload_hash=None if payload is None else payload_hash(payload),
        prev_hash=GENESIS_HASH if head is None else head.hash,
        hash="",
    )
    row.hash = compute_hash(row.prev_hash, entry_fields(row))
    session.add(row)
    session.flush()
    return row


@dataclass(frozen=True)
class ChainVerification:
    ok: bool
    checked: int
    head_seq: int | None
    head_hash: str | None
    first_bad_seq: int | None = None
    reason: str | None = None


def verify_audit_chain(session: Session, *, batch_size: int = 1000) -> ChainVerification:
    expected_prev = GENESIS_HASH
    expected_seq = 1
    checked = 0
    head_hash: str | None = None
    last_seq = 0
    while True:
        rows = (
            session.execute(select(AuditLog).where(AuditLog.seq > last_seq).order_by(AuditLog.seq).limit(batch_size))
            .scalars()
            .all()
        )
        if not rows:
            break
        for row in rows:
            failure = _check_row(row, expected_seq, expected_prev)
            if failure:
                return ChainVerification(False, checked, row.seq - 1 if checked else None, head_hash, row.seq, failure)
            checked += 1
            expected_prev = head_hash = row.hash
            expected_seq += 1
            last_seq = row.seq
    return ChainVerification(True, checked, last_seq or None, head_hash)


def _check_row(row: AuditLog, expected_seq: int, expected_prev: str) -> str | None:
    if row.seq != expected_seq:
        return f"sequence gap: expected {expected_seq}, found {row.seq} (an entry was removed or inserted)"
    if row.prev_hash != expected_prev:
        return "prev_hash does not match the previous entry's hash"
    if compute_hash(row.prev_hash, entry_fields(row)) != row.hash:
        return "entry contents do not match its hash (the entry was modified)"
    return None
