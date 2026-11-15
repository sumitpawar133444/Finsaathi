"""Honest loan comparison and "Can I afford it?" (M11, docs/V1_TO_V2_PARITY.md §7).

- GET /lenders: the catalogue (config/rules/lenders.yaml) with the disclaimer and ranking rule.
- GET /loans/compare: every lender's product for a category, quoted at its best and worst published rate and fee,
  ranked by worst-case total cost (core/decision/loans.py).
- POST /afford: verdict, scenarios, lender quotes and goal impact (core/decision/afford.py). Uses account data only
  under a consent for affordability checks; otherwise the numbers the user typed; with neither, `verdict` is null and
  `needs` says what to ask.
Every response carries the disclaimer, and every quote its lender page (`url`) and `last_verified`.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from core.clock import IST, utcnow
from core.loans import service
from core.loans.catalogue import Category
from core.loans.service import AffordInputError, AffordRequest, Given
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(tags=["loans"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
Rupees = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Price = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2, description="Rupees, above 0")]
MAX_AMOUNT = Decimal("1000000000000")


class FactOut(BaseModel):
    key: str
    label: str
    value: Any
    source: str
    source_ref: str
    observed_at: str


class QuoteOut(BaseModel):
    rank: int
    lender_id: str
    lender_name: str
    lender_kind: str
    product: str
    category: str
    principal: Decimal
    tenure_months: int
    rate_min: Decimal
    rate_max: Decimal | None = Field(description="null when the lender publishes only a 'from' rate")
    rate_basis: str
    rate_note: str | None
    emi_min: Decimal
    emi_max: Decimal | None
    interest_min: Decimal
    interest_max: Decimal | None
    fee_min: Decimal
    fee_max: Decimal
    fee_plus_gst: bool
    total_cost_min: Decimal = Field(description="Interest plus processing fee at the lowest rate and fee")
    total_cost_max: Decimal | None = Field(description="Interest plus processing fee at the highest rate and fee")
    apr_min: Decimal
    apr_max: Decimal | None
    eligible: bool
    ineligible_reason: str | None
    url: str
    also_from: list[str]
    last_verified: date
    source_ref: str


class CatalogueHeader(BaseModel):
    disclaimer: str
    ranking: str
    ranking_rationale: str
    gst_pct: Decimal
    catalogue_last_verified: date


class CompareOut(CatalogueHeader):
    category: str
    amount: Decimal
    tenure_months: int
    quotes: list[QuoteOut]


class LenderRef(BaseModel):
    lender_id: str
    lender_name: str
    product: str
    rate_min: Decimal
    rate_max: Decimal | None
    url: str
    last_verified: date


class ScenarioOut(BaseModel):
    id: str
    kind: Literal["cash", "wait", "loan"]
    status: Literal["comfortable", "manageable", "high_stress", "not_possible"]
    reason: str | None
    upfront: Decimal
    savings_after: Decimal
    down_payment: Decimal | None
    principal: Decimal | None
    tenure_months: int | None
    emi_min: Decimal | None
    emi_max: Decimal | None
    total_cost_min: Decimal | None
    total_cost_max: Decimal | None
    emi_to_income: Decimal | None
    wait_months: int | None
    monthly_saving: Decimal | None
    lender: LenderRef | None


class ContextOut(BaseModel):
    free_cash: Decimal
    safety_buffer: Decimal
    spare_savings: Decimal
    max_new_emi: Decimal
    monthly_saving: Decimal


class GoalImpactOut(BaseModel):
    goal_id: str
    goal_name: str
    contribution: Decimal
    monthly_room: Decimal
    reduced_contribution: Decimal
    affected: bool
    commitment_months: int
    months_before: int
    months_after: int
    delay_months: int
    finish_before: date | None
    finish_after: date | None


class AffordIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    item: str = Field(min_length=1, max_length=60)
    price: Price
    category: Category | None = Field(default=None, description="Inferred from the item when left out")
    down_payment: Rupees | None = None
    monthly_income: Rupees | None = None
    monthly_expenses: Rupees | None = Field(default=None, description="Monthly spending, without EMIs")
    existing_emis: Rupees | None = None
    savings: Rupees | None = None


class AffordOut(CatalogueHeader):
    item: str
    category: str
    price: Decimal
    down_payment: Decimal | None
    tenure_months: int
    verdict: Literal["yes", "yes_with_plan", "not_now"] | None
    recommended: str | None
    scenarios: list[ScenarioOut]
    context: ContextOut | None
    goal_impact: GoalImpactOut | None
    quotes: list[QuoteOut]
    data_source: Literal["accounts", "you_entered", "mixed"] | None
    needs: list[str]
    rules_source: str
    facts: list[FactOut]


@router.get("/lenders")
def get_lenders(_: UserDep) -> dict[str, Any]:
    """The lender catalogue: each product's published rate range, fees, limits, page and check date."""
    return service.lenders_view()


@router.get("/loans/compare")
def compare_loans(
    _: UserDep,
    category: Category,
    amount: Annotated[Decimal, Query(gt=0, le=MAX_AMOUNT, description="Loan amount in rupees")],
    tenure_months: Annotated[int | None, Query(description="Defaults to the category's usual tenure")] = None,
) -> CompareOut:
    low, high = service.tenure_limits()
    if tenure_months is not None and not low <= tenure_months <= high:
        raise HTTPException(status_code=422, detail=f"tenure_months must be between {low} and {high}.")
    return CompareOut.model_validate(service.compare_view(category, amount, tenure_months))


@router.post("/afford")
def afford(body: AffordIn, session: SessionDep, user: UserDep) -> AffordOut:
    now = utcnow()

    def given(key: str) -> Given | None:
        value = getattr(body, key)
        return None if value is None else Given(value, source_ref=f"POST /afford#{key}", observed_at=now)

    request = AffordRequest(
        item=body.item,
        price=Given(body.price, source_ref="POST /afford#price", observed_at=now),
        category=body.category,
        down_payment=given("down_payment"),
        monthly_income=given("monthly_income"),
        monthly_expenses=given("monthly_expenses"),
        existing_emis=given("existing_emis"),
        savings=given("savings"),
    )
    try:
        _, view = service.assess_for_user(session, user, request, now.astimezone(IST).date(), now)
    except AffordInputError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return AffordOut.model_validate(view)
