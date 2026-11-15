"""Loan maths: reducing-balance EMI, total interest and cost. Exact decimals; EMI rounded to the rupee (half up)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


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
        return (principal / months).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    rate = annual_rate_pct / Decimal(1200)
    growth = (1 + rate) ** months
    return (principal * rate * growth / (growth - 1)).quantize(Decimal(1), rounding=ROUND_HALF_UP)


def loan_cost(principal: Decimal, annual_rate_pct: Decimal, months: int, fee_pct: Decimal) -> LoanCost:
    monthly = emi(principal, annual_rate_pct, months)
    interest = max(Decimal(0), monthly * months - principal)
    fee = (principal * fee_pct / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return LoanCost(principal, annual_rate_pct, months, monthly, interest, fee)
