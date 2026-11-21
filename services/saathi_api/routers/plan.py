"""The goal planner and what-if simulator (FinSaathi Coach C7). Modelling, never advice.

- POST /plan/simulate {scenarios: [...], horizon_months?, allocate_to?}: baseline against the combined scenarios,
  month by month (free cash, bank balance, emergency-fund months), each goal's finish date and its change, and the
  30-day day-by-day balance (under the what-if consent).
- POST /plan/scenarios {name, scenarios, allocate_to?}, GET /plan/scenarios, DELETE /plan/scenarios/{id}: named
  scenarios the user keeps.
- POST /plan/goals/{id}/on-track {categories?}: the cheapest category cuts (within config/rules/plan.yaml's caps)
  that bring the goal back on track.
Scenario types: category_change, fixed_cost_change, income_change, one_off, contribution_change, pause_subscription
(core/decision/scenarios.py). Months are YYYY-MM.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.decision.scenarios import ScenarioError
from core.profile import plan
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/plan", tags=["plan"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
Month = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


class ScenarioIn(BaseModel):
    type: Literal[
        "category_change",
        "fixed_cost_change",
        "income_change",
        "one_off",
        "contribution_change",
        "pause_subscription",
    ]
    category: str | None = Field(default=None, max_length=40)
    stream_id: str | None = Field(default=None, max_length=80)
    goal_id: uuid.UUID | None = None
    subscription_id: uuid.UUID | None = None
    pct: Decimal | None = None
    amount: Decimal | None = None
    delta: Decimal | None = None
    from_month: Month | None = None
    month: Month | None = None
    label: str | None = Field(default=None, max_length=80)
    direction: Literal["expense", "income"] | None = None

    def raw(self) -> dict[str, Any]:
        return {k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in self.model_dump(exclude_none=True).items()}


class SimulateIn(BaseModel):
    scenarios: list[ScenarioIn] = Field(max_length=20)
    horizon_months: int | None = Field(default=None, ge=1, le=120)
    allocate_to: uuid.UUID | None = None


class SaveIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    scenarios: list[ScenarioIn] = Field(min_length=1, max_length=20)
    allocate_to: uuid.UUID | None = None


class OnTrackIn(BaseModel):
    categories: list[str] | None = Field(default=None, max_length=40)
    horizon_months: int | None = Field(default=None, ge=1, le=120)


def _unavailable(error: plan.PlanUnavailable) -> JSONResponse:
    return JSONResponse(error.body, status_code=error.status)


@router.post("/simulate")
def simulate(body: SimulateIn, session: SessionDep, user: UserDep) -> Any:
    try:
        return plan.simulate_view(
            session,
            user,
            utcnow(),
            [item.raw() for item in body.scenarios],
            horizon=body.horizon_months,
            allocate_to=str(body.allocate_to) if body.allocate_to else None,
        )
    except plan.PlanUnavailable as error:
        return _unavailable(error)
    except ScenarioError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@router.post("/scenarios", status_code=201)
def save(body: SaveIn, session: SessionDep, user: UserDep) -> Any:
    try:
        row = plan.save_scenario(
            session, user, utcnow(), body.name, [item.raw() for item in body.scenarios], body.allocate_to
        )
    except plan.PlanUnavailable as error:
        return _unavailable(error)
    except ScenarioError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return plan.scenario_view(row)


@router.get("/scenarios")
def list_saved(session: SessionDep, user: UserDep) -> dict[str, Any]:
    return {"scenarios": [plan.scenario_view(row) for row in plan.list_scenarios(session, user)]}


@router.delete("/scenarios/{scenario_id}", status_code=204)
def delete_saved(scenario_id: uuid.UUID, session: SessionDep, user: UserDep) -> None:
    try:
        plan.delete_scenario(session, user, scenario_id)
    except plan.ScenarioNotFound:
        raise HTTPException(status_code=404, detail="Scenario not found.") from None


@router.post("/goals/{goal_id}/on-track")
def goal_on_track(goal_id: uuid.UUID, body: OnTrackIn, session: SessionDep, user: UserDep) -> Any:
    try:
        return plan.on_track_view(session, user, utcnow(), goal_id, body.categories, body.horizon_months)
    except plan.ScenarioNotFound:
        raise HTTPException(status_code=404, detail="Goal not found.") from None
    except plan.PlanUnavailable as error:
        return _unavailable(error)
    except ScenarioError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
