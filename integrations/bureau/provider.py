"""Credit bureau interface (M12).

Saathi reads a credit report only through `BureauProvider`, and only under the user's `credit_report` consent
(core/credit/service.py). Adapters translate the bureau's report into the models below.

TODO(verify): there is no real adapter. TransUnion CIBIL, Experian, Equifax and CRIF High Mark are credit
information companies licensed under the Credit Information Companies (Regulation) Act, 2005; they share reports
only with their members or through a licensed partner, under a contract that defines the API, the identifiers the
bureau matches on (PAN, name, date of birth, phone, address), the consent the user must give and the purpose codes.
Nothing here describes any bureau's API: write the adapter from the partner's documentation once a contract exists.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class BureauError(Exception):
    """The bureau could not return a report. `retryable` for timeouts and outages."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class BureauUnavailable(BureauError):
    """No bureau is configured for this environment (production refuses the mock)."""


class BureauAccount(_Frozen):
    # Masked as on the report (the last few characters only).
    account_id: str
    # credit_card, home_loan, personal_loan, auto_loan, two_wheeler_loan, gold_loan, education_loan, ...
    type: str
    secured: bool
    lender: str
    opened: date
    closed: date | None = None
    sanctioned: Decimal | None = Field(default=None, ge=0)
    limit: Decimal | None = Field(default=None, ge=0)
    outstanding: Decimal = Field(ge=0)
    emi: Decimal | None = Field(default=None, ge=0)
    status: Literal["active", "closed"]


class LatePayment(_Frozen):
    account_id: str
    dpd: int = Field(ge=1, description="Days past due")
    months_ago: int = Field(ge=0)


class PaymentHistory(_Frozen):
    on_time_payments: int = Field(ge=0)
    late_payments: tuple[LatePayment, ...] = ()


class CreditReportData(_Frozen):
    report_id: str
    as_of: date
    bureau: str
    synthetic: bool = False
    accounts: tuple[BureauAccount, ...]
    payment_history: PaymentHistory
    enquiries_6m: int = Field(ge=0)
    new_accounts_6m: int = Field(ge=0)


class BureauSubject(_Frozen):
    """Who the report is for. TODO(verify): the identifiers a real bureau matches on come from its contract."""

    phone: str
    name: str
    dob: date | None = None


class BureauProvider(Protocol):
    name: str

    def fetch_report(self, subject: BureauSubject, *, purpose: str) -> CreditReportData | None:
        """The subject's report, or None when the bureau has no credit history for them."""
        ...
