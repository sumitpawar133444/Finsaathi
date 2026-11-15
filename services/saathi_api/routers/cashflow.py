"""Cash flow for the next 14 days (spec §6.5; design system §9 "Cash flow, next 14 days" on the web dashboard).

The same deterministic projection the EMI bounce predictor uses (core/signals/cashflow_forecast.py), day by day,
for each account with an EMI. Only data fetched under a consent given for the EMI predictor is used; without one
the list is empty.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.insights import service as insights
from core.insights.views import InsightsInputError, NoAccountData
from core.signals.cashflow_forecast import ENGINE, emi_rules, project_balances
from core.signals.context import Stream, load_finance
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/cashflow", tags=["signals"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
PURPOSE = "emi_bounce_predictor"


class FlowOut(BaseModel):
    label: str
    category: str | None
    amount: Decimal


class DayOut(BaseModel):
    date: date
    balance: Decimal
    emis: list[FlowOut]
    credits: list[FlowOut]


class AccountCashflowOut(BaseModel):
    account_id: uuid.UUID
    account_label: str
    masked_number: str
    as_of: date
    daily_spend: Decimal
    days: list[DayOut]
    source: str
    facts: list[dict[str, Any]]


class CashflowOut(BaseModel):
    horizon_days: int
    accounts: list[AccountCashflowOut]


def _flow(stream: Stream) -> FlowOut:
    return FlowOut(
        label=stream.counterparty or stream.category or stream.mode, category=stream.category, amount=stream.amount
    )


@router.get("/what-if")
def what_if(
    session: SessionDep,
    user: UserDep,
    salary_delay_days: Annotated[int, Query(ge=0, le=20, description="How many days late the salary is")] = 0,
    skip: Annotated[list[str] | None, Query(max_length=30, description="Recurring payment ids to leave out")] = None,
) -> Any:
    """The next 30 days if the salary is late or bills are skipped (M12), from data under the `what_if` consent
    only: day by day, the first shortfall, fixes ranked by cost, the cheapest plan and the cheapest without a new
    loan. `skip` takes the `recurring[].id` values of a previous response, repeated or comma-separated. Without the
    consent: 403 with `{needs_consent: "what_if"}`."""
    ids = [part.strip() for value in (skip or []) for part in value.split(",") if part.strip()]
    try:
        result = insights.what_if_for(session, user, salary_delay_days, ids)
    except InsightsInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except NoAccountData as error:
        raise HTTPException(status_code=404, detail=str(error)) from None
    if isinstance(result, insights.NeedsConsent):
        return JSONResponse(result.body(), status_code=403)
    return result


@router.get("")
def get_cashflow(session: SessionDep, user: UserDep) -> CashflowOut:
    """`balance` is the expected balance that day before any EMI due that day; EMIs leave the next day's balance."""
    finance = load_finance(session, user.id, PURPOSE)
    today = utcnow().date()
    accounts = [
        AccountCashflowOut(
            account_id=projection.account.id,
            account_label=projection.account_label,
            masked_number=projection.account.masked_number,
            as_of=projection.account.as_of,
            daily_spend=projection.daily_spend,
            days=[
                DayOut(
                    date=day.day,
                    balance=day.balance,
                    emis=[_flow(stream) for stream in day.emis],
                    credits=[_flow(stream) for stream in day.credits],
                )
                for day in projection.days
            ],
            source=ENGINE,
            facts=list(projection.facts),
        )
        for projection in project_balances(finance, today)
    ]
    return CashflowOut(horizon_days=emi_rules().horizon_days, accounts=accounts)
