"""Loan maths: reducing-balance EMI, total interest and cost, processing fees, APR, and the honest comparison (M11).

Exact decimals; EMIs, fees and costs are rounded to the rupee (half up), APRs to 0.01%.
- emi = P x r x (1 + r)^n / ((1 + r)^n - 1), r = annual rate / 1200; P / n at 0%
- total_interest = max(emi x n - P, 0)
- processing_fee: a percentage of P floored by min_inr and capped by max_inr, or a flat amount; GST on top when the
  lender quotes it before GST
- total_cost = total_interest + processing_fee (what borrowing costs on top of the principal)
- apr: the yearly rate at which the EMIs repay what actually reaches the borrower (P - fee), found by bisection
  (ported from v1's calculateApr in services/api/src/decision.ts)
- compare: every catalogue product of a category quoted at its best and worst published rate and fee, ranked by
  config/rules/lenders.yaml `ranking` (worst-case total cost) through `rank`, which only ever sees `RankMetrics`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Final, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from core.loans.catalogue import Catalogue, Category, FeeSlab, Lender, ProcessingFee, Product, load_catalogue
from core.money import format_inr

ENGINE: Final = "core.decision.loans"
RUPEE: Final = Decimal(1)
APR_STEP: Final = Decimal("0.01")
_BISECTION_STEPS: Final = 64
T = TypeVar("T")


def _rupees(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class LoanCost:
    principal: Decimal
    annual_rate_pct: Decimal
    months: int
    emi: Decimal
    total_interest: Decimal
    processing_fee: Decimal

    @property
    def extra_cost(self) -> Decimal:
        """What borrowing costs on top of the principal."""
        return self.total_interest + self.processing_fee


def emi(principal: Decimal, annual_rate_pct: Decimal, months: int) -> Decimal:
    if principal <= 0 or months <= 0:
        return Decimal(0)
    if annual_rate_pct == 0:
        return _rupees(principal / months)
    rate = annual_rate_pct / Decimal(1200)
    growth = (1 + rate) ** months
    return _rupees(principal * rate * growth / (growth - 1))


def total_interest(principal: Decimal, annual_rate_pct: Decimal, months: int) -> Decimal:
    return max(Decimal(0), emi(principal, annual_rate_pct, months) * months - principal)


def loan_cost(principal: Decimal, annual_rate_pct: Decimal, months: int, fee_pct: Decimal) -> LoanCost:
    monthly = emi(principal, annual_rate_pct, months)
    interest = max(Decimal(0), monthly * months - principal)
    fee = _rupees(principal * fee_pct / 100)
    return LoanCost(principal, annual_rate_pct, months, monthly, interest, fee)


def processing_fee(principal: Decimal, rule: FeeSlab, *, worst: bool) -> Decimal:
    """One fee rule's best (`worst=False`) or worst case before GST."""
    if rule.pct_min is not None and rule.pct_max is not None:
        fee = principal * (rule.pct_max if worst else rule.pct_min) / 100
        if rule.min_inr is not None:
            fee = max(fee, rule.min_inr)
        if rule.max_inr is not None:
            fee = min(fee, rule.max_inr)
        return _rupees(fee)
    flat = rule.flat_inr_max if worst else rule.flat_inr_min
    return _rupees(flat or Decimal(0))


def with_gst(fee: Decimal, gst_pct: Decimal) -> Decimal:
    return _rupees(fee * (1 + gst_pct / 100))


def fee_range(principal: Decimal, fee: ProcessingFee, gst_pct: Decimal) -> tuple[Decimal, Decimal]:
    """(best, worst) processing fee for this loan amount, with GST when the lender quotes it before GST."""
    rule = fee.slab_for(principal)
    low, high = processing_fee(principal, rule, worst=False), processing_fee(principal, rule, worst=True)
    if fee.plus_gst:
        return with_gst(low, gst_pct), with_gst(high, gst_pct)
    return low, high


def total_cost(interest: Decimal, fee: Decimal) -> Decimal:
    return interest + fee


def apr(principal: Decimal, fee: Decimal, monthly: Decimal, months: int) -> Decimal:
    """Annual percentage rate including fees; 0 when the EMIs don't repay more than was received."""
    received = principal - fee
    if received <= 0 or monthly <= 0 or months <= 0 or monthly * months <= received:
        return Decimal(0)

    def present_value(rate: Decimal) -> Decimal:
        return monthly * (1 - (1 + rate) ** -months) / rate

    low, high = Decimal("1e-9"), Decimal(1)
    for _ in range(_BISECTION_STEPS):
        mid = (low + high) / 2
        if present_value(mid) > received:
            low = mid
        else:
            high = mid
    return ((low + high) / 2 * 1200).quantize(APR_STEP, rounding=ROUND_HALF_UP)


# --- ranking --------------------------------------------------------------------------------------------------


class RankMetrics(BaseModel):
    """Everything the ranking may look at. Any other field (commission, payout, margin) is refused."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    eligible: bool
    worst_case_total_cost: Decimal | None = Field(ge=0, description="None when the lender publishes no highest rate")
    best_case_total_cost: Decimal = Field(ge=0)
    name: str


def rank(entries: Sequence[tuple[T, RankMetrics]]) -> list[T]:
    """Eligible first; then known worst case before unknown; then worst-case total cost, best-case cost, name."""

    def key(entry: tuple[T, RankMetrics]) -> tuple[bool, bool, Decimal, Decimal, str]:
        metrics = entry[1]
        worst = metrics.worst_case_total_cost
        return (
            not metrics.eligible,
            worst is None,
            worst if worst is not None else Decimal(0),
            metrics.best_case_total_cost,
            metrics.name,
        )

    return [item for item, _ in sorted(entries, key=key)]


# --- comparison -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class LenderQuote:
    lender_id: str
    lender_name: str
    lender_kind: str
    product: str
    category: Category
    principal: Decimal
    tenure_months: int
    rate_min: Decimal
    rate_max: Decimal | None
    rate_basis: str
    rate_note: str | None
    emi_min: Decimal
    emi_max: Decimal | None
    interest_min: Decimal
    interest_max: Decimal | None
    fee_min: Decimal
    fee_max: Decimal
    fee_plus_gst: bool
    total_cost_min: Decimal
    total_cost_max: Decimal | None
    apr_min: Decimal
    apr_max: Decimal | None
    url: str
    also_from: tuple[str, ...]
    last_verified: date
    eligible: bool
    ineligible_reason: str | None
    rank: int = 0

    @property
    def source_ref(self) -> str:
        return f"config/rules/lenders.yaml#{self.lender_id}/{self.category}/{self.product}"


def ineligible_reason(product: Product, amount: Decimal, tenure_months: int) -> str | None:
    if product.amount_min is not None and amount < product.amount_min:
        return f"Below this lender's smallest loan of {format_inr(product.amount_min)}."
    if product.amount_max is not None and amount > product.amount_max:
        return f"Above this lender's largest loan of {format_inr(product.amount_max)}."
    low, high = product.tenure_months_min, product.tenure_months_max
    if (low is not None and tenure_months < low) or (high is not None and tenure_months > high):
        if low is not None and high is not None:
            return f"This loan runs for {low} to {high} months."
        if high is not None:
            return f"This loan runs for at most {high} months."
        return f"This loan runs for at least {low} months."
    return None


def quote(
    lender: Lender, product: Product, amount: Decimal, tenure_months: int, gst_pct: Decimal
) -> tuple[LenderQuote, RankMetrics]:
    fee_min, fee_max = fee_range(amount, product.processing_fee, gst_pct)
    emi_min = emi(amount, product.rate_min_pct, tenure_months)
    interest_min = total_interest(amount, product.rate_min_pct, tenure_months)
    cost_min = total_cost(interest_min, fee_min)
    emi_max = interest_max = cost_max = apr_max = None
    if product.rate_max_pct is not None:
        emi_max = emi(amount, product.rate_max_pct, tenure_months)
        interest_max = total_interest(amount, product.rate_max_pct, tenure_months)
        cost_max = total_cost(interest_max, fee_max)
        apr_max = apr(amount, fee_max, emi_max, tenure_months)
    reason = ineligible_reason(product, amount, tenure_months)
    result = LenderQuote(
        lender_id=lender.id,
        lender_name=lender.name,
        lender_kind=lender.kind,
        product=product.name,
        category=product.category,
        principal=amount,
        tenure_months=tenure_months,
        rate_min=product.rate_min_pct,
        rate_max=product.rate_max_pct,
        rate_basis=product.rate_basis,
        rate_note=product.rate_note,
        emi_min=emi_min,
        emi_max=emi_max,
        interest_min=interest_min,
        interest_max=interest_max,
        fee_min=fee_min,
        fee_max=fee_max,
        fee_plus_gst=product.processing_fee.plus_gst,
        total_cost_min=cost_min,
        total_cost_max=cost_max,
        apr_min=apr(amount, fee_min, emi_min, tenure_months),
        apr_max=apr_max,
        url=product.url,
        also_from=product.also_from,
        last_verified=product.last_verified,
        eligible=reason is None,
        ineligible_reason=reason,
    )
    metrics = RankMetrics(
        eligible=reason is None,
        worst_case_total_cost=cost_max,
        best_case_total_cost=cost_min,
        name=f"{lender.name} {product.name}",
    )
    return result, metrics


def compare(
    category: Category, amount: Decimal, tenure_months: int, catalogue: Catalogue | None = None
) -> list[LenderQuote]:
    """Every product of the category, ranked (rank 1 is best); products that can't lend this amount or tenure come
    last with the reason."""
    book = catalogue or load_catalogue()
    entries = [
        quote(lender, product, amount, tenure_months, book.gst_pct) for lender, product in book.products(category)
    ]
    return [replace(item, rank=position) for position, item in enumerate(rank(entries), start=1)]


def best_eligible(quotes: Sequence[LenderQuote]) -> LenderQuote | None:
    """The top-ranked quote this amount and tenure can get whose worst case is known (else any eligible one)."""
    eligible = [q for q in quotes if q.eligible]
    return next((q for q in eligible if q.rate_max is not None), eligible[0] if eligible else None)
