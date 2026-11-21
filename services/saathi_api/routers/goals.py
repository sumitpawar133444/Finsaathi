"""Savings goals (M10, docs/V1_TO_V2_PARITY.md §5): create, list, edit, pause, complete and delete.

Every response carries the computed progress, monthly need, expected finish and on-track flag
(core/decision/goals.py), each with a fact naming its source. "Today" is the fixture clock, so time travel works.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from core.clock import IST, utcnow
from core.goals import service
from core.goals.service import GoalError
from db.models import Goal, User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/goals", tags=["goals"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]

GoalType = Literal[
    "emergency_fund", "home", "vehicle", "education", "wedding", "travel", "retirement", "debt_repayment", "custom"
]
Priority = Literal["high", "medium", "low"]
Status = Literal["active", "paused", "completed"]
Name = Annotated[str, Field(min_length=1, max_length=60, description="Trimmed; 1 to 60 characters")]
Target = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2, description="Rupees, above 0, up to the cap")]
Amount = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2, description="Rupees, 0 or more")]
TargetDate = Annotated[date, Field(description="After today; month precision is fine (use the month's last day)")]


class GoalIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Name
    type: GoalType
    target_amount: Target
    target_date: TargetDate | None = None
    current_savings: Amount = Decimal(0)
    monthly_contribution: Amount | None = None
    priority: Priority = "medium"


class GoalPatch(BaseModel):
    """Any field, including status. Send only what changes; target_date and monthly_contribution can be null."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Name | None = None
    type: GoalType | None = None
    target_amount: Target | None = None
    target_date: TargetDate | None = None
    current_savings: Amount | None = None
    monthly_contribution: Amount | None = None
    priority: Priority | None = None
    status: Status | None = None

    @model_validator(mode="after")
    def _required_fields_are_not_null(self) -> Self:
        nullable = {"target_date", "monthly_contribution"}
        cleared = [key for key in self.model_fields_set - nullable if getattr(self, key) is None]
        if cleared:
            raise ValueError(f"{', '.join(sorted(cleared))} cannot be null")
        return self


class FactOut(BaseModel):
    key: str
    label: str
    value: Any
    source: str
    source_ref: str
    observed_at: str


class GoalOut(BaseModel):
    id: uuid.UUID
    name: str
    type: str
    target_amount: Decimal
    target_date: date | None
    current_savings: Decimal
    monthly_contribution: Decimal | None
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime
    remaining: Decimal
    progress_pct: int
    months_left: int | None
    required_monthly: Decimal | None = Field(description="null without a target date")
    expected_completion: date | None = Field(description="null unless active with a monthly contribution")
    on_track: bool | None = Field(description="null without a target date or a monthly contribution")
    facts: list[FactOut]


def _today() -> date:
    return utcnow().astimezone(IST).date()


def _out(goal: Goal) -> GoalOut:
    return GoalOut.model_validate(service.goal_view(goal, _today(), utcnow()))


def _error(error: GoalError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=str(error))


@router.get("")
def list_goals(session: SessionDep, user: UserDep) -> list[GoalOut]:
    """Active first, then paused, then completed."""
    return [_out(goal) for goal in service.list_goals(session, user)]


@router.post("", status_code=201)
def create_goal(body: GoalIn, session: SessionDep, user: UserDep) -> GoalOut:
    """A goal whose savings already reach the target starts completed."""
    try:
        goal = service.create_goal(session, user, body.model_dump(), _today())
    except GoalError as error:
        raise _error(error) from None
    return _out(goal)


@router.get("/{goal_id}")
def get_goal(goal_id: uuid.UUID, session: SessionDep, user: UserDep) -> GoalOut:
    try:
        return _out(service.get_goal(session, user, goal_id))
    except GoalError as error:
        raise _error(error) from None


@router.patch("/{goal_id}")
def update_goal(goal_id: uuid.UUID, body: GoalPatch, session: SessionDep, user: UserDep) -> GoalOut:
    try:
        goal = service.update_goal(session, user, goal_id, body.model_dump(exclude_unset=True), _today())
    except GoalError as error:
        raise _error(error) from None
    return _out(goal)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(goal_id: uuid.UUID, session: SessionDep, user: UserDep) -> Response:
    try:
        service.delete_goal(session, user, goal_id)
    except GoalError as error:
        raise _error(error) from None
    return Response(status_code=204)
