"""Subscriptions (FinSaathi Coach C5): the register of recurring subscription charges, and the user's answers.

- GET /subscriptions: every subscription found in the user's consented accounts and uploads (merchant, kind, price,
  cadence, next expected charge, first and last seen, status), possible duplicates, and the monthly and yearly
  totals as server-computed facts.
- PATCH /subscriptions/{id} {feedback: using | not_using | ignore}: the user's answer to "still using it?".
  `not_using` raises a cancel reminder alert with the yearly cost; `ignore` silences the subscription; `using`
  closes its check-in. The answer is stored and respected by the daily signals job.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.clock import IST, utcnow
from core.signals import subscriptions
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


class FeedbackIn(BaseModel):
    feedback: Literal["using", "not_using", "ignore"]


@router.get("")
def list_subscriptions(session: SessionDep, user: UserDep) -> dict[str, Any]:
    register, has_data = subscriptions.load_register(session, user, utcnow())
    return subscriptions.register_view(register, has_data)


@router.patch("/{subscription_id}")
def answer(subscription_id: uuid.UUID, body: FeedbackIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    now = utcnow()
    try:
        sub = subscriptions.record_answer(session, user, subscription_id, body.feedback, now)
    except subscriptions.SubscriptionNotFound:
        raise HTTPException(status_code=404, detail="Subscription not found.") from None
    return subscriptions.subscription_view(sub, now.astimezone(IST).date())
