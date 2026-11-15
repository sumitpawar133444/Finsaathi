"""Spending insights, "Saathi noticed" tips, the financial health score and net worth (M12).

- GET /insights?month=YYYY-MM: income, spending by category, savings, upcoming obligations, EMIs, the change from
  the month before, tips and the health score, from data under the `insights` consent only.
- GET /net-worth: assets, liabilities, net worth, allocation and liquid money, from the `net_worth` consent (and the
  credit report, when the credit_report consent allows it).
Without the consent: 403 with `{needs_consent: <template>}` and nothing is read. Every number has a fact.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from core.insights import service
from core.insights.views import InsightsInputError, NoAccountData
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(tags=["insights"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
Month = Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM; the last whole month")]


def respond(result: dict[str, Any] | service.NeedsConsent) -> Any:
    if isinstance(result, service.NeedsConsent):
        return JSONResponse(result.body(), status_code=403)
    return result


@router.get("/insights")
def get_insights(session: SessionDep, user: UserDep, month: Month = None) -> Any:
    try:
        return respond(service.insights_for(session, user, month))
    except InsightsInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except NoAccountData as error:
        raise HTTPException(status_code=404, detail=str(error)) from None


@router.get("/net-worth")
def get_net_worth(session: SessionDep, user: UserDep) -> Any:
    return respond(service.net_worth_for(session, user))
