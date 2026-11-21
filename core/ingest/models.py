"""The one shape every statement parser produces (docs/COACH_BUILD_PLAN.md §2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

TxnType = Literal["DEBIT", "CREDIT"]


class ImportFileError(Exception):
    """An upload Saathi can't take: the HTTP status says why (413 too big, 415 wrong type, 422 unreadable). `code`
    names the cases an app handles on its own (`pdf_password_required`: ask for the PDF's password)."""

    def __init__(self, message: str, status: int = 422, code: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class RawTxn:
    """One transaction as read from a statement, before categories and duplicates are worked out.

    `row` is the 1-based line of the file it came from; the service turns it into the source_ref
    `imports/<id>#row=<n>`. Parsers that know a finer place set `locator` instead ("page=2&line=14" for a PDF,
    "sms=7" for the 7th SMS of a batch), giving `imports/<id>#<locator>`.
    """

    row: int
    txn_date: date
    amount: Decimal
    type: TxnType
    narration: str
    mode: str
    balance: Decimal | None = None
    reference: str | None = None
    value_date: date | None = None
    account_hint: str | None = None
    # Statements don't state a counterparty separately; only the narration has it. SMS name the merchant or UPI ID.
    counterparty: str | None = None
    locator: str | None = None
    # The bank the row's account is with, when one upload spans several (an SMS batch); else the upload's bank.
    bank: str | None = None


@dataclass(frozen=True)
class UnreadableRow:
    row: int
    reason: str
    text: str
    locator: str | None = None

    def as_dict(self) -> dict[str, object]:
        found: dict[str, object] = {"row": self.row, "reason": self.reason, "text": self.text}
        if self.locator:
            found["where"] = self.locator
        return found


@dataclass
class ParseResult:
    kind: str
    profile: str
    bank: str | None
    account_hint: str | None
    rows: list[RawTxn] = field(default_factory=list)
    unreadable: list[UnreadableRow] = field(default_factory=list)
    # Opening/closing balance lines, totals and footers: skipped, not errors.
    ignored: int = 0
    header_row: int = 0
    delimiter: str = ","
    encoding: str = "utf-8"
    # Printed on the statement (PDF): the balance before the first and after the last transaction.
    opening_balance: Decimal | None = None
    stated_closing_balance: Decimal | None = None
    # Why the import needs a person to look at it (a balance check that failed, a scan with no text): each entry has
    # a `code`, a `detail` and the numbers behind it.
    review: list[dict[str, Any]] = field(default_factory=list)
    pages: int = 0

    @property
    def debit_total(self) -> Decimal:
        return sum((row.amount for row in self.rows if row.type == "DEBIT"), Decimal("0"))

    @property
    def credit_total(self) -> Decimal:
        return sum((row.amount for row in self.rows if row.type == "CREDIT"), Decimal("0"))

    @property
    def closing_balance(self) -> Decimal | None:
        """The balance on the latest row that has one. Same-day rows are ordered as the statement lists them
        (oldest first, or newest first when the statement runs backwards)."""
        with_balance = [row for row in self.rows if row.balance is not None]
        if not with_balance:
            return self.stated_closing_balance
        backwards = with_balance[0].txn_date > with_balance[-1].txn_date
        return max(with_balance, key=lambda row: (row.txn_date, -row.row if backwards else row.row)).balance
