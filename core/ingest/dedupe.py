"""No double counting across uploads (docs/COACH_BUILD_PLAN.md §2).

Same source format: a row's fingerprint is a hash of its account, date, type, amount and normalised narration. A new
row is a duplicate when a stored row of the same account has the fingerprint for its date or the day either side
(statements and exports disagree by a day around midnight and value dates). Matching is one-to-one: two identical
₹20 tea payments on one day in a new file need two stored matches to be skipped, so genuine repeats are kept.

Across sources (C3): an SMS and a statement row (CSV or PDF) or an Account Aggregator row describe one payment in
different words, so the narration fingerprint can't match them. They are the same transaction when all of these hold:
- the same user, and the same account: the same account ending (last 3 or 4 digits; a card's ending only matches a
  card) at any bank name, since an SMS names the bank differently from a statement or the AA;
- the same type (debit or credit) and exactly the same amount;
- dates at most `DAY_TOLERANCE` (1) day apart;
- and the same reference (the SMS's reference number, 6+ digits, appears in the other narration), or a merchant word
  in common (a word of 3+ letters from the SMS's merchant or UPI ID, rails and bank words like UPI, NEFT, YBL left
  out, appears in the other row's narration or counterparty).
This is one-to-one as well, and only pairs an SMS with a non-SMS row: two SMS are matched by their own fingerprint.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from core.ingest.models import RawTxn

DAY_TOLERANCE: Final = 1
_NOT_ALNUM: Final = re.compile(r"[^0-9A-Z]+")


def normalise_narration(narration: str) -> str:
    """Upper case, every run of other characters one space: "UPI/DR/123/Swiggy " -> "UPI DR 123 SWIGGY"."""
    return " ".join(_NOT_ALNUM.sub(" ", narration.upper()).split())


def fingerprint(account_id: uuid.UUID, txn_date: date, txn_type: str, amount: Decimal, narration: str) -> str:
    rupees = amount.quantize(Decimal("0.01"))
    key = f"{account_id}|{txn_date.isoformat()}|{txn_type}|{rupees}|{normalise_narration(narration)}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def candidates(account_id: uuid.UUID, txn: RawTxn) -> list[str]:
    """The row's own fingerprint first, then the days either side."""
    offsets = [0] + [sign * day for day in range(1, DAY_TOLERANCE + 1) for sign in (-1, 1)]
    return [
        fingerprint(account_id, txn.txn_date + timedelta(days=offset), txn.type, txn.amount, txn.narration)
        for offset in offsets
    ]


@dataclass
class DedupeResult:
    # (row, its own fingerprint) to add.
    new: list[tuple[RawTxn, str]] = field(default_factory=list)
    duplicates: list[RawTxn] = field(default_factory=list)


SMS_SOURCE: Final = "sms"
_REF_IN_NARRATION: Final = re.compile(r"\bREF (\d{6,})\b")
_DIGITS: Final = re.compile(r"\d{6,}")
_WORD: Final = re.compile(r"[A-Z]{3,}")
# Rails, bank and UPI-handle words: in every narration, so they say nothing about the merchant.
_NOT_MERCHANT: Final = frozenset(
    {
        "UPI", "NEFT", "IMPS", "RTGS", "NACH", "ACH", "ECS", "POS", "ATM", "REF", "REFNO", "TRF", "TRANSFER", "THE",
        "AND", "FOR", "FROM", "PVT", "LTD", "LIMITED", "BANK", "PAYMENT", "PAYMENTS", "DEBIT", "CREDIT", "INR", "SELF",
        "YBL", "OKAXIS", "OKSBI", "OKICICI", "OKHDFCBANK", "APL", "IBL", "AXL", "PAYTM", "PTYES", "ICICI", "HDFC",
        "HDFCBANK", "AXISBANK", "AXIS", "SBI", "KOTAK", "PNB", "BOB", "INDIA", "AUTOPAY", "ONLINE", "SYNTHETIC",
    }
)  # fmt: skip


def account_ending(masked: str | None) -> tuple[bool, str] | None:
    """("XXXX4521") -> (False, "4521"); ("CARD5678") -> (True, "5678"); None when there are no digits."""
    if not masked:
        return None
    digits = re.sub(r"\D", "", masked)
    return (masked.upper().startswith("CARD"), digits[-4:]) if len(digits) >= 3 else None


def same_account(a: str | None, b: str | None) -> bool:
    left, right = account_ending(a), account_ending(b)
    if left is None or right is None or left[0] != right[0]:
        return False
    shorter = min(len(left[1]), len(right[1]))
    return left[1][-shorter:] == right[1][-shorter:]


@dataclass(frozen=True)
class HeldTxn:
    """A stored transaction as the cross-source check needs it."""

    id: uuid.UUID
    account_masked: str
    txn_date: date
    type: str
    amount: Decimal
    narration: str
    counterparty: str | None
    source: str

    @property
    def is_sms(self) -> bool:
        return self.source == SMS_SOURCE


def _merchant_words(counterparty: str | None) -> set[str]:
    return {w for w in _WORD.findall(normalise_narration(counterparty or "")) if w not in _NOT_MERCHANT}


def _words(*texts: str | None) -> set[str]:
    return {w for text in texts for w in _WORD.findall(normalise_narration(text or ""))}


def _sms_ref(narration: str, reference: str | None) -> str | None:
    if reference and re.fullmatch(r"\d{6,}", reference):
        return reference
    found = _REF_IN_NARRATION.search(narration)
    return found.group(1) if found else None


def describes_same(sms: tuple[str, str | None, str | None], other: tuple[str, str | None, str | None]) -> bool:
    """(narration, counterparty, reference) of an SMS row and of a statement/AA row: the same reference, or a
    merchant word in common. Amount, type, date and account are checked by the caller."""
    narration, counterparty, reference = sms
    other_narration, other_counterparty, other_reference = other
    ref = _sms_ref(narration, reference)
    if ref:
        numbers = set(_DIGITS.findall(f"{other_narration} {other_reference or ''}"))
        if any(ref in number for number in numbers):
            return True
    return bool(_merchant_words(counterparty) & _words(other_narration, other_counterparty))


def cross_source_duplicates(
    rows: Sequence[tuple[RawTxn, str | None]], held: Iterable[HeldTxn], *, rows_are_sms: bool
) -> list[bool]:
    """For each new (row, its account's masked number): True when a held row from the other kind of source (SMS
    versus statement/AA) is the same transaction. One held row matches one new row."""
    pool = [txn for txn in held if txn.is_sms != rows_are_sms]
    used: set[uuid.UUID] = set()
    found: list[bool] = []
    for row, masked in rows:
        match = None
        for txn in pool:
            if (
                txn.id in used
                or txn.type != row.type
                or txn.amount != row.amount
                or abs((txn.txn_date - row.txn_date).days) > DAY_TOLERANCE
                or not same_account(masked, txn.account_masked)
            ):
                continue
            new_side = (row.narration, row.counterparty, row.reference)
            held_side = (txn.narration, txn.counterparty, None)
            pair = (new_side, held_side) if rows_are_sms else (held_side, new_side)
            if describes_same(*pair):
                match = txn
                break
        if match is not None:
            used.add(match.id)
        found.append(match is not None)
    return found


def remove_duplicates(account_id: uuid.UUID, rows: Sequence[RawTxn], existing: Iterable[str | None]) -> DedupeResult:
    """Split `rows` into new rows and duplicates of the `existing` fingerprints (one stored row matches one new
    row, the same day preferred)."""
    stored = Counter(fp for fp in existing if fp)
    result = DedupeResult()
    for row in rows:
        options = candidates(account_id, row)
        hit = next((fp for fp in options if stored[fp] > 0), None)
        if hit is None:
            result.new.append((row, options[0]))
        else:
            stored[hit] -= 1
            result.duplicates.append(row)
    return result
