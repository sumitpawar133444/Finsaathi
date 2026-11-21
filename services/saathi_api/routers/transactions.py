"""The transaction list, category fixes and learned rules (FinSaathi Coach C4).

- GET /transactions?from=&to=&category=&q=&import_id=&page=&page_size=: the user's own transactions (AA data under
  the insights consent, and statement uploads), newest first, with `category` and `category_source`.
- GET /transactions/{id}/similar?category=&amount_min=&amount_max=: preview of "apply to similar".
- PATCH /transactions/{id} `{category, apply_to: "this" | "similar", amount_min?, amount_max?}`.
- GET /categories: the chips (global categories plus the user's own).
- GET /category-rules, DELETE /category-rules/{id}: the learned rules; deleting reverts only what the rule changed.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.transactions import service
from core.transactions.service import AmountBand, ApplyTo, TransactionError
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(tags=["transactions"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
Amount = Annotated[Decimal | None, Query(gt=0, max_digits=14, decimal_places=2)]


class RecategoriseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=2, max_length=40)
    apply_to: ApplyTo = "this"
    amount_min: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    amount_max: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)


def _fail(error: TransactionError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=str(error))


@router.get("/transactions")
def list_transactions(
    session: SessionDep,
    user: UserDep,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    category: Annotated[str | None, Query(max_length=40)] = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    import_id: uuid.UUID | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=service.MAX_PAGE_SIZE)] = 50,
) -> dict[str, Any]:
    try:
        return service.list_transactions(
            session,
            user,
            date_from=date_from,
            date_to=date_to,
            category=category,
            q=q,
            import_id=import_id,
            page=page,
            page_size=page_size,
        )
    except TransactionError as error:
        raise _fail(error) from None


@router.get("/transactions/{txn_id}/similar")
def similar(
    txn_id: uuid.UUID,
    session: SessionDep,
    user: UserDep,
    category: Annotated[str | None, Query(max_length=40)] = None,
    amount_min: Amount = None,
    amount_max: Amount = None,
) -> dict[str, Any]:
    try:
        return service.similar(session, user, txn_id, category=category, band=AmountBand(amount_min, amount_max))
    except TransactionError as error:
        raise _fail(error) from None


@router.patch("/transactions/{txn_id}")
def recategorise(txn_id: uuid.UUID, body: RecategoriseIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        return service.recategorise(
            session,
            user,
            txn_id,
            category=body.category,
            apply_to=body.apply_to,
            band=AmountBand(body.amount_min, body.amount_max),
            now=utcnow(),
        )
    except TransactionError as error:
        raise _fail(error) from None


@router.get("/categories")
def categories(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    return service.categories(session, user)


@router.get("/category-rules")
def list_rules(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    rules = service.list_rules(session, user)
    counts = service.rules_changed_counts(session, [rule.id for rule in rules])
    return [service.rule_view(rule, counts.get(rule.id, 0)) for rule in rules]


@router.delete("/category-rules/{rule_id}")
def delete_rule(rule_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        return service.delete_rule(session, user, rule_id, utcnow())
    except TransactionError as error:
        raise _fail(error) from None
