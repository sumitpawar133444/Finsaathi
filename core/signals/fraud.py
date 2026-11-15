"""Fraud shield (spec §6.6): deterministic checks on the user's recent payments and collect requests.

Inputs: payments and collect requests from Paytm (through the gateway), and the user's own UPI history from their
linked bank data as the baseline (95th percentile of amounts, payees they have paid before). Rules and thresholds
are in config/rules/fraud.yaml. A payment is flagged when any rule fires:
- new_payee_large: first payment to this payee, and above the user's 95th percentile;
- rapid_debits: at least `count` debits within `window_minutes`;
- night_debit: between `night.start` and `night.end` (IST) and at least `night.min_amount`.
A pending collect request from a handle the user has never paid is flagged unknown_collect.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

from core.clock import IST
from core.money import format_inr
from core.rules import load_rule_file
from core.signals.context import UserFinance


@dataclass(frozen=True)
class FraudRules:
    lookback_days: int
    baseline_modes: tuple[str, ...]
    percentile: int
    rapid_count: int
    rapid_window: timedelta
    night_start: time
    night_end: time
    night_min_amount: Decimal
    recent: timedelta
    debit_statuses: tuple[str, ...]


@lru_cache
def fraud_config() -> dict[str, Any]:
    return load_rule_file("fraud")


@lru_cache
def fraud_rules() -> FraudRules:
    data = fraud_config()
    return FraudRules(
        lookback_days=int(data["lookback_days"]),
        baseline_modes=tuple(data["baseline_modes"]),
        percentile=int(data["new_payee_percentile"]),
        rapid_count=int(data["rapid_debits"]["count"]),
        rapid_window=timedelta(minutes=int(data["rapid_debits"]["window_minutes"])),
        night_start=time.fromisoformat(data["night"]["start"]),
        night_end=time.fromisoformat(data["night"]["end"]),
        night_min_amount=Decimal(str(data["night"]["min_amount"])),
        recent=timedelta(hours=int(data["recent_hours"])),
        debit_statuses=tuple(data["debit_statuses"]),
    )


@dataclass(frozen=True)
class Payment:
    txn_ref: str
    amount: Decimal
    payee: str
    at: datetime | None
    status: str
    from_account: str | None
    evidence: dict[str, Any]


@dataclass(frozen=True)
class CollectRequest:
    request_ref: str
    amount: Decimal
    from_handle: str
    at: datetime
    note: str | None
    status: str
    evidence: dict[str, Any]


@dataclass(frozen=True)
class Flag:
    code: str
    text: str


@dataclass(frozen=True)
class FlaggedPayment:
    payment: Payment
    flags: tuple[Flag, ...]


@dataclass(frozen=True)
class FlaggedRequest:
    request: CollectRequest
    flags: tuple[Flag, ...]


@dataclass(frozen=True)
class Baseline:
    percentile_amount: Decimal | None
    payments: int
    known_payees: frozenset[str]
    window: tuple[date, date]


@dataclass(frozen=True)
class FraudScan:
    payments: tuple[FlaggedPayment, ...]
    requests: tuple[FlaggedRequest, ...]
    baseline: Baseline

    @property
    def flagged_total(self) -> Decimal:
        return total_of(flagged.payment for flagged in self.payments)


def total_of(payments: Any) -> Decimal:
    return sum((payment.amount for payment in payments), Decimal("0.00"))


def nearest_rank_percentile(values: Sequence[Decimal], percentile: int) -> Decimal | None:
    """The smallest value with at least `percentile`% of values at or below it (nearest-rank method)."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile / 100 * len(ordered)))
    return ordered[rank - 1]


def _key(payee: str | None) -> str:
    return (payee or "").strip().lower()


def baseline(finance: UserFinance, today: date, rules: FraudRules | None = None) -> Baseline:
    rules = rules or fraud_rules()
    start = today - timedelta(days=rules.lookback_days)
    debits = [
        txn
        for txn in finance.transactions
        if txn.type == "DEBIT" and txn.mode in rules.baseline_modes and start <= txn.txn_date <= today
    ]
    known = frozenset(_key(txn.counterparty) for txn in finance.transactions if txn.counterparty)
    return Baseline(
        percentile_amount=nearest_rank_percentile([txn.amount for txn in debits], rules.percentile),
        payments=len(debits),
        known_payees=known,
        window=(start, today),
    )


def clock_text(moment: datetime) -> str:
    """ "1:12 AM" in IST."""
    local = moment.astimezone(IST)
    return f"{local.hour % 12 or 12}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"


def scan(
    payments: Sequence[Payment],
    requests: Sequence[CollectRequest],
    finance: UserFinance,
    now: datetime,
    rules: FraudRules | None = None,
) -> FraudScan:
    rules = rules or fraud_rules()
    base = baseline(finance, now.astimezone(IST).date(), rules)
    since = now - rules.recent
    debits = sorted(
        (p for p in payments if p.status in rules.debit_statuses and p.at is not None and since <= p.at <= now),
        key=lambda p: p.at or now,
    )
    # Payees paid before the scan window count as known, alongside those in the bank history.
    known = base.known_payees | {
        _key(p.payee) for p in payments if p.at is not None and p.at < since and p.status in rules.debit_statuses
    }
    rapid: set[str] = set()
    for i, first in enumerate(debits):
        assert first.at is not None
        burst = [p for p in debits[i:] if p.at is not None and p.at - first.at <= rules.rapid_window]
        if len(burst) >= rules.rapid_count:
            rapid.update(p.txn_ref for p in burst)
    flagged = []
    for payment in debits:
        assert payment.at is not None
        flags = []
        if (
            base.percentile_amount is not None
            and _key(payment.payee) not in known
            and payment.amount > base.percentile_amount
        ):
            flags.append(
                Flag(
                    "new_payee_large",
                    f"First payment to this payee, and more than {format_inr(base.percentile_amount)} "
                    f"({rules.percentile}% of your UPI payments are at or below that)",
                )
            )
        if payment.txn_ref in rapid:
            minutes = int(rules.rapid_window.total_seconds() // 60)
            flags.append(Flag("rapid_debits", f"{rules.rapid_count} or more payments within {minutes} minutes"))
        local = payment.at.astimezone(IST).time()
        if rules.night_start <= local < rules.night_end and payment.amount >= rules.night_min_amount:
            flags.append(Flag("night_debit", f"Paid at {clock_text(payment.at)}, between midnight and 5 AM"))
        if flags:
            flagged.append(FlaggedPayment(payment, tuple(flags)))
    suspicious_requests = [
        FlaggedRequest(
            request,
            (Flag("unknown_collect", f"{request.from_handle} asked you for money, and you have never paid them"),),
        )
        for request in requests
        if request.status == "pending" and since <= request.at <= now and _key(request.from_handle) not in known
    ]
    return FraudScan(tuple(flagged), tuple(suspicious_requests), base)


def fraud_reasons(items: Sequence[FlaggedPayment]) -> list[str]:
    """One line per rule that fired across a group of payments (night-time payments summarised as a range)."""
    reasons = []
    for code in ("new_payee_large", "rapid_debits", "night_debit"):
        hits = [(item.payment, flag) for item in items for flag in item.flags if flag.code == code]
        if not hits:
            continue
        if code == "night_debit" and len(hits) > 1:
            times = sorted(payment.at for payment, _ in hits if payment.at)
            reasons.append(f"Paid between midnight and 5 AM ({clock_text(times[0])} to {clock_text(times[-1])})")
        else:
            reasons.append(hits[0][1].text)
    return reasons
