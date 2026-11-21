"""POST /dev/seed/priya: the synthetic FinSaathi Coach persona (docs/COACH_BUILD_PLAN.md section 5).

Priya Sharma (+91 00000 00301, synthetic) and her two goals, then her statements imported through the same path as
an upload (core/ingest/service.py: a statement_import consent per file, duplicates skipped, categorised, recurring
payments found, a profile snapshot after each), each at the time she would have uploaded it:
- `start` (5 Nov 2026): the 12-month HDFC PDF, the SBI CSV and 20 pasted SMS; her budget plan is then the default
  from her 3-month averages, stored as if she kept it;
- `mid_month` (16 Nov): also the SMS of 5 to 15 Nov (shopping runs ahead of plan: the off-plan nudge);
- `month_end` (1 Dec): also the November HDFC statement (the November review).
`none` seeds Priya and her goals only. Seeding is idempotent: Priya's account and her uploaded files are deleted
first. The fixture clock is not moved; travel to the stage's date to see what she would see then. Files:
data/fixtures/priya (scripts/make_priya_fixtures.py).
"""

from __future__ import annotations

import copy
import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, cast

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.orm import Session

from core.config import REPO_ROOT
from core.gateway.audit import append_audit
from core.ingest import service as ingest
from core.ingest.models import ParseResult
from core.ingest.sms_parser import SmsMessage
from core.profile.service import default_amounts, take_snapshot
from core.security.lookups import phone_lookup
from core.storage.objects import ObjectStore
from db.models import BudgetPlan, Goal, StatementImport, User

FIXTURES: Final = REPO_ROOT / "data" / "fixtures" / "priya"
STAGES: Final = ("start", "mid_month", "month_end")
# "none": Priya and her goals only, for a demo that uploads her files itself.
SEED_STAGES: Final = ("none", *STAGES)
_CONTENT_TYPES: Final = {".pdf": "application/pdf", ".csv": "text/csv"}


@lru_cache
def load_persona(path: Path = FIXTURES / "persona.json") -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def stage_time(stage: str) -> datetime:
    return datetime.fromisoformat(load_persona()["stages"][stage])


@dataclass
class PriyaSeed:
    fixture_id: str
    user_id: uuid.UUID
    phone: str
    stage: str
    stages: dict[str, datetime]
    imports: dict[str, dict[str, Any]]
    goals: dict[str, uuid.UUID]
    budget: dict[str, str]
    replaced_users: int
    counts: dict[str, int] = field(default_factory=dict)


def _remove_existing(session: Session, store: ObjectStore, lookup: str) -> int:
    existing = session.execute(select(User).where(User.phone_lookup == lookup)).scalars().all()
    for user in existing:
        for upload in session.execute(select(StatementImport).where(StatementImport.user_id == user.id)).scalars():
            store.delete(upload.storage_key)
    deleted = cast(CursorResult[Any], session.execute(delete(User).where(User.phone_lookup == lookup)))
    session.expire_all()
    return deleted.rowcount or 0


def _messages(name: str) -> list[SmsMessage]:
    items = json.loads((FIXTURES / name).read_text(encoding="utf-8"))["messages"]
    return [SmsMessage(m["sender"], m["body"], datetime.fromisoformat(m["received_at"])) for m in items]


@lru_cache
def _parsed_statement(name: str) -> ParseResult:
    data = (FIXTURES / name).read_bytes()
    return ingest.parse_upload(ingest.check_upload(data), data)


def parsed_statement(name: str) -> ParseResult:
    """A fixture statement, parsed once per process. Parsing the 12-month PDF takes about a minute on a small
    server; done inside the seed's transaction it held SQLite's write lock that long and every sign-in failed."""
    return copy.deepcopy(_parsed_statement(name))


def import_file(
    session: Session,
    store: ObjectStore,
    user: User,
    name: str,
    now: datetime,
    parsed: ParseResult | None = None,
) -> StatementImport:
    """One fixture file, uploaded at `now` like POST /imports or POST /imports/sms (then a profile snapshot)."""
    path = FIXTURES / name
    if path.suffix == ".json":
        row = ingest.import_sms(session, store, user, messages=_messages(name), now=now)
    else:
        row = ingest.import_statement(
            session,
            store,
            user,
            data=path.read_bytes(),
            filename=name,
            content_type=_CONTENT_TYPES[path.suffix],
            now=now,
            parsed=parsed if parsed is not None else parsed_statement(name),
        )
    take_snapshot(session, user, now, "import")
    return row


def seed_priya(session: Session, store: ObjectStore, *, stage: str = "start") -> PriyaSeed:
    if stage not in SEED_STAGES:
        raise ValueError(f"stage must be one of {list(SEED_STAGES)}")
    persona = load_persona()
    stages = STAGES[: STAGES.index(stage) + 1] if stage != "none" else ()
    # Parse before the first write, so SQLite's write lock is held only for the inserts.
    statements = {
        name: parsed_statement(name)
        for current in stages
        for name in persona["files"][current]
        if not name.endswith(".json")
    }
    spec = persona["user"]
    lookup = phone_lookup(spec["phone"])
    replaced = _remove_existing(session, store, lookup)
    start = stage_time("start")
    user = User(
        id=uuid.uuid4(),
        phone=spec["phone"],
        phone_lookup=lookup,
        name=spec["name"],
        language=spec["language"],
        dob=date.fromisoformat(spec["dob"]),
        city=spec["city"],
    )
    session.add(user)
    session.flush()
    goals: dict[str, uuid.UUID] = {}
    for goal_spec in persona["goals"]:
        goal = Goal(
            id=uuid.uuid4(),
            user_id=user.id,
            name=goal_spec["name"],
            type=goal_spec["type"],
            target_amount=Decimal(goal_spec["target_amount"]),
            target_date=date.fromisoformat(goal_spec["target_date"]),
            current_savings=Decimal(goal_spec["current_savings"]),
            monthly_contribution=Decimal(goal_spec["monthly_contribution"]),
            priority=goal_spec["priority"],
            status="active",
            created_at=start,
            updated_at=start,
        )
        session.add(goal)
        goals[goal_spec["key"]] = goal.id
    session.flush()
    imports: dict[str, dict[str, Any]] = {}
    budget: dict[str, str] = {}
    for current in stages:
        when = stage_time(current)
        for name in persona["files"][current]:
            row = import_file(session, store, user, name, when, statements.get(name))
            imports[name] = {
                "id": str(row.id),
                "kind": row.kind,
                "status": row.status,
                "rows_parsed": row.rows_parsed,
                "rows_added": row.rows_added,
                "rows_duplicate": row.rows_duplicate,
                "imported_at": row.imported_at.isoformat(),
            }
        if current == "start":
            # Her budget plan: the default from her 3-month averages, as if she kept it (C6).
            for category, amount in sorted(default_amounts(session, user, when).items()):
                session.add(
                    BudgetPlan(
                        user_id=user.id,
                        category=category,
                        amount=amount,
                        source="seed",
                        created_at=when,
                        updated_at=when,
                    )
                )
                budget[category] = str(amount)
            session.flush()
    counts = {
        "goals": len(goals),
        "imports": len(imports),
        "rows_added": sum(int(item["rows_added"]) for item in imports.values()),
        "rows_duplicate": sum(int(item["rows_duplicate"]) for item in imports.values()),
        "budget_categories": len(budget),
    }
    append_audit(
        session,
        action="dev.seed.priya",
        payload={"fixture_id": persona["fixture_id"], "stage": stage, "counts": counts},
    )
    return PriyaSeed(
        fixture_id=str(persona["fixture_id"]),
        user_id=user.id,
        phone=str(spec["phone"]),
        stage=stage,
        stages={name: stage_time(name) for name in STAGES},
        imports=imports,
        goals=goals,
        budget=budget,
        replaced_users=replaced,
        counts=counts,
    )
