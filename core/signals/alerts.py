"""Stores signal output as alerts (spec §4 `alerts`), one per condition, keyed by `dedupe_key`.

Each run reconciles a user's alerts of the given types with what the engines produced now: new conditions are
inserted, existing ones refreshed (their status is kept, so dismissed stays dismissed), and unacted alerts whose
condition no longer holds are removed. Acted and dismissed alerts stay as history.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import Alert


@dataclass(frozen=True)
class AlertDraft:
    type: str
    dedupe_key: str
    severity: str
    title: str
    body: str
    data: dict[str, Any] = field(default_factory=dict)
    due_at: datetime | None = None
    # False keeps an existing alert fresh without creating a new one (for example, too late to raise).
    may_create: bool = True


@dataclass
class SyncResult:
    created: int = 0
    updated: int = 0
    removed: int = 0


def sync_alerts(session: Session, user_id: uuid.UUID, types: Iterable[str], drafts: list[AlertDraft]) -> SyncResult:
    result = SyncResult()
    existing = {
        alert.dedupe_key: alert
        for alert in session.execute(
            select(Alert).where(Alert.user_id == user_id, Alert.type.in_(list(types)))
        ).scalars()
    }
    produced = set()
    for draft in drafts:
        produced.add(draft.dedupe_key)
        alert = existing.get(draft.dedupe_key)
        if alert is None:
            if not draft.may_create:
                continue
            session.add(
                Alert(
                    user_id=user_id,
                    type=draft.type,
                    dedupe_key=draft.dedupe_key,
                    severity=draft.severity,
                    title=draft.title,
                    body=draft.body,
                    data=draft.data,
                    due_at=draft.due_at,
                    status="new",
                )
            )
            result.created += 1
            continue
        alert.severity, alert.title, alert.body = draft.severity, draft.title, draft.body
        alert.data, alert.due_at = draft.data, draft.due_at
        result.updated += 1
    for key, alert in existing.items():
        if key not in produced and alert.status in ("new", "seen"):
            session.delete(alert)
            result.removed += 1
    session.flush()
    return result
