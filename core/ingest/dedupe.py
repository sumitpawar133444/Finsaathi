"""No double counting across uploads (docs/COACH_BUILD_PLAN.md §2).

A row's fingerprint is a hash of its account, date, type, amount and normalised narration. A new row is a duplicate
when a stored row of the same account has the fingerprint for its date or the day either side (statements and
exports disagree by a day around midnight and value dates). Matching is one-to-one: two identical ₹20 tea payments
on one day in a new file need two stored matches to be skipped, so genuine repeats are kept.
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
