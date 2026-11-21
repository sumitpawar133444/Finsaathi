"""Dev-only endpoints (spec §9): seed the Rahul scenario and the Priya coach persona, and move the fixture clock.
Never mounted in production."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.clock import IST, ClockState, get_clock, parse_travel_target
from core.gateway.audit import append_audit, verify_audit_chain
from core.signals.jobs import run_signals
from core.storage.objects import ObjectStore, get_object_store
from saathi_api.deps import get_session
from saathi_api.seed.priya import seed_priya
from saathi_api.seed.rahul import seed_rahul

router = APIRouter(prefix="/dev", tags=["dev"])

# One seed at a time: two at once fight over SQLite's write lock and one fails, and a double click is common.
_seeding = threading.Lock()


@contextmanager
def _one_seed_at_a_time() -> Iterator[None]:
    if not _seeding.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail={"code": "seed_running", "message": "Demo data is already loading. Wait for it to finish."},
        )
    try:
        yield
    finally:
        _seeding.release()


class ClockOut(BaseModel):
    mode: Literal["real", "offset", "frozen"]
    now: datetime
    now_ist: datetime
    offset_seconds: float

    @classmethod
    def of(cls, state: ClockState) -> ClockOut:
        return cls(
            mode=state.mode, now=state.now, now_ist=state.now.astimezone(IST), offset_seconds=state.offset_seconds
        )


class SeedOut(BaseModel):
    fixture_id: str
    anchor: datetime
    timeline: dict[str, datetime]
    users: dict[str, uuid.UUID]
    family_circle_id: uuid.UUID | None
    consents: dict[str, uuid.UUID]
    accounts: dict[str, uuid.UUID]
    policies: dict[str, uuid.UUID]
    vault_documents: dict[str, uuid.UUID]
    counts: dict[str, int]
    replaced_users: int
    audit_seq: int
    clock: ClockOut


class AuditVerifyOut(BaseModel):
    ok: bool
    checked: int
    head_seq: int | None
    head_hash: str | None
    first_bad_seq: int | None
    reason: str | None


@router.post("/seed/rahul")
def seed_rahul_scenario(
    session: Annotated[Session, Depends(get_session)],
    family_circle: Annotated[
        bool, Query(description="Seed Baba's Family Circle with Rahul. Use false to set it up live in the demo.")
    ] = True,
) -> SeedOut:
    with _one_seed_at_a_time():
        summary = seed_rahul(session, include_family_circle=family_circle)
        session.commit()
    return SeedOut(
        fixture_id=summary.fixture_id,
        anchor=summary.anchor,
        timeline=summary.timeline,
        users=summary.users,
        family_circle_id=summary.family_circle_id,
        consents=summary.consents,
        accounts=summary.accounts,
        policies=summary.policies,
        vault_documents=summary.vault_documents,
        counts=summary.counts,
        replaced_users=summary.replaced_users,
        audit_seq=summary.audit_seq,
        clock=ClockOut.of(get_clock().state()),
    )


class PriyaSeedOut(BaseModel):
    fixture_id: str
    user_id: uuid.UUID
    phone: str
    stage: str
    stages: dict[str, datetime]
    imports: dict[str, dict[str, Any]]
    goals: dict[str, uuid.UUID]
    budget: dict[str, str]
    counts: dict[str, int]
    replaced_users: int
    clock: ClockOut


@router.post("/seed/priya")
def seed_priya_persona(
    session: Annotated[Session, Depends(get_session)],
    store: Annotated[ObjectStore, Depends(get_object_store)],
    stage: Annotated[
        Literal["none", "start", "mid_month", "month_end"],
        Query(
            description="none: Priya and her goals only; start: statements and the first SMS (5 Nov 2026); "
            "mid_month: also the SMS to 15 Nov (16 Nov); month_end: also the November statement (1 Dec)."
        ),
    ] = "start",
) -> PriyaSeedOut:
    """The FinSaathi Coach persona Priya (synthetic). Sign in as +910000000301 with code 123456 outside production."""
    with _one_seed_at_a_time():
        seeded = seed_priya(session, store, stage=stage)
        session.commit()
    return PriyaSeedOut(
        fixture_id=seeded.fixture_id,
        user_id=seeded.user_id,
        phone=seeded.phone,
        stage=seeded.stage,
        stages=seeded.stages,
        imports=seeded.imports,
        goals=seeded.goals,
        budget=seeded.budget,
        counts=seeded.counts,
        replaced_users=seeded.replaced_users,
        clock=ClockOut.of(get_clock().state()),
    )


@router.post("/time-travel")
def time_travel(
    session: Annotated[Session, Depends(get_session)],
    date: Annotated[
        str,
        Query(
            description='"2026-12-02" (09:00 IST that day), "2026-12-09T02:10" (IST), or an ISO datetime with offset.'
        ),
    ],
    freeze: Annotated[bool, Query(description="Stop the clock at the target instead of letting it run.")] = False,
) -> ClockOut:
    try:
        target = parse_travel_target(date)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    state = get_clock().travel_to(target, freeze=freeze)
    append_audit(session, action="dev.time_travel", payload={"to": target, "freeze": freeze})
    return ClockOut.of(state)


@router.delete("/time-travel")
def time_travel_reset(session: Annotated[Session, Depends(get_session)]) -> ClockOut:
    state = get_clock().reset()
    append_audit(session, action="dev.time_travel_reset")
    return ClockOut.of(state)


@router.get("/clock")
def clock() -> ClockOut:
    return ClockOut.of(get_clock().state())


@router.post("/signals/run")
def run_signals_now(session: Annotated[Session, Depends(get_session)]) -> dict[str, Any]:
    """Run the daily signals job immediately (readiness, EMI, coverage and renewal alerts) at fixture time."""
    return run_signals(session).as_dict()


@router.get("/audit/verify")
def audit_verify(session: Annotated[Session, Depends(get_session)]) -> AuditVerifyOut:
    result = verify_audit_chain(session)
    return AuditVerifyOut(
        ok=result.ok,
        checked=result.checked,
        head_seq=result.head_seq,
        head_hash=result.head_hash,
        first_bad_seq=result.first_bad_seq,
        reason=result.reason,
    )
