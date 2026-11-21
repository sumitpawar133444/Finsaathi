"""The living financial profile and the budget plan (FinSaathi Coach C6).

- GET /profile: income, fixed costs, variable spending, emergency fund, debts, goals and net worth, each number with
  a fact; data only under the insights or what-if consent (and uploads for them), net worth under its own consent;
  what is missing is listed in `needs`.
- PATCH /profile {income?, rent?, emergency_fund_target_months?}: the user's own figures (null removes one); they
  win over the computed ones. A snapshot is taken after the edit.
- GET /profile/history: snapshots and the changes between them ("Fixed costs up ₹2,400 since September 2026").
- GET /budget, PUT /budget {categories: [{category, amount}]}: the monthly plan per category (default: the
  3-month averages rounded by config/rules/budget.yaml), checked against income, fixed costs and goals.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.profile import service
from core.transactions.service import TransactionError, check_category
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(tags=["profile"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


class ProfilePatch(BaseModel):
    income: Decimal | None = Field(default=None, ge=0, description="Monthly income; null removes your figure")
    rent: Decimal | None = Field(default=None, ge=0, description="Monthly rent; null removes your figure")
    emergency_fund_target_months: Decimal | None = Field(default=None, gt=0, le=120)


class BudgetLine(BaseModel):
    category: str = Field(min_length=2, max_length=40)
    amount: Decimal = Field(ge=0)


class BudgetIn(BaseModel):
    categories: list[BudgetLine] = Field(max_length=100)


@router.get("/profile")
def get_profile(session: SessionDep, user: UserDep) -> dict[str, Any]:
    return service.profile_view(service.build_profile(session, user, utcnow()))


@router.patch("/profile")
def patch_profile(body: ProfilePatch, session: SessionDep, user: UserDep) -> dict[str, Any]:
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Change at least one of income, rent or the fund target.")
    now = utcnow()
    try:
        changed = service.set_overrides(session, user, changes, now)
    except service.ProfileError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    if changed:
        service.take_snapshot(session, user, now, "edit")
    return service.profile_view(service.build_profile(session, user, now))


@router.get("/profile/history")
def get_history(session: SessionDep, user: UserDep) -> dict[str, Any]:
    return service.history_view(session, user, utcnow())


@router.get("/budget")
def get_budget(session: SessionDep, user: UserDep) -> dict[str, Any]:
    profile = service.build_profile(session, user, utcnow(), with_net_worth=False)
    return service.budget_view(session, profile)


@router.put("/budget")
def put_budget(body: BudgetIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    amounts: dict[str, Decimal] = {}
    try:
        for line in body.categories:
            name = check_category(line.category)
            if name in amounts:
                raise HTTPException(status_code=422, detail=f"{name} is in the plan twice.")
            amounts[name] = line.amount
    except TransactionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    now = utcnow()
    try:
        service.put_budget(session, user, amounts, now)
    except service.ProfileError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return service.budget_view(session, service.build_profile(session, user, now, with_net_worth=False))
