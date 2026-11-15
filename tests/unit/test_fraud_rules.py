"""Fraud shield rules (spec §6.6) and the Scam SOS honesty rule, without a database."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from core.clock import IST
from core.orchestrator.scam_sos import block_outcome
from core.signals.context import TxnView, UserFinance
from core.signals.fraud import CollectRequest, Payment, fraud_reasons, nearest_rank_percentile, scan, total_of

NOW = datetime(2026, 12, 26, 1, 30, tzinfo=IST)
ACCOUNT = uuid.uuid4()
EVIDENCE = {"source": "mcp:payments", "source_ref": "test", "observed_at": NOW.isoformat()}


def upi(day: date, amount: str, payee: str) -> TxnView:
    return TxnView(ACCOUNT, day, Decimal(amount), "DEBIT", "UPI", "discretionary", False, None, counterparty=payee)


def history(amounts: list[str], payee: str = "Demo Grocery Mart") -> UserFinance:
    """UPI debits spread over the 60 days before 1 Dec, inside the 90-day baseline window."""
    start = date(2026, 12, 1)
    rows = tuple(upi(start - timedelta(days=i % 60), amount, payee) for i, amount in enumerate(amounts))
    return UserFinance(accounts=(), transactions=rows, streams=())


def pay(
    ref: str, minute: int, amount: str, payee: str = "stranger@synupi", hour: int = 1, status: str = "success"
) -> Payment:
    return Payment(
        txn_ref=ref,
        amount=Decimal(amount),
        payee=payee,
        at=datetime(2026, 12, 26, hour, minute, tzinfo=IST),
        status=status,
        from_account="XXXX4521",
        evidence=EVIDENCE,
    )


def codes(result: object, ref: str) -> set[str]:
    payments = result.payments  # type: ignore[attr-defined]
    return {flag.code for item in payments if item.payment.txn_ref == ref for flag in item.flags}


def test_nearest_rank_percentile() -> None:
    values = [Decimal(n) for n in range(1, 101)]
    assert nearest_rank_percentile(values, 95) == Decimal(95)
    assert nearest_rank_percentile([Decimal(400)] * 3 + [Decimal(21000)], 95) == Decimal(21000)
    assert nearest_rank_percentile([], 95) is None


def test_a_new_payee_above_the_95th_percentile_is_flagged() -> None:
    finance = history(["400"] * 94 + ["8000"] * 6)
    result = scan([pay("A", 0, "9999", hour=14), pay("B", 0, "500", hour=15)], [], finance, NOW.replace(hour=16))
    assert codes(result, "A") == {"new_payee_large"}
    assert codes(result, "B") == set()
    assert result.baseline.percentile_amount == Decimal("8000")


def test_a_known_payee_is_not_new() -> None:
    finance = history(["400"] * 99 + ["300"], payee="landlord@synupi")
    result = scan([pay("A", 0, "21000", payee="Landlord@SYNUPI", hour=14)], [], finance, NOW.replace(hour=16))
    assert result.payments == ()


def test_three_debits_within_ten_minutes_are_flagged_together() -> None:
    finance = history(["400"] * 50)
    payments = [pay("A", 0, "100", hour=12), pay("B", 4, "100", hour=12), pay("C", 9, "100", hour=12)]
    result = scan(payments, [], finance, NOW.replace(hour=13))
    assert all(codes(result, ref) == {"rapid_debits"} for ref in "ABC")
    spread = [pay("A", 0, "100", hour=12), pay("B", 6, "100", hour=12), pay("C", 11, "100", hour=12)]
    assert scan(spread, [], finance, NOW.replace(hour=13)).payments == ()


def test_night_debits_above_the_threshold() -> None:
    finance = history(["400"] * 50, payee="stranger@synupi")
    result = scan([pay("A", 12, "2000"), pay("B", 13, "1999")], [], finance, NOW)
    assert codes(result, "A") == {"night_debit"}
    assert codes(result, "B") == set()
    assert scan([pay("C", 0, "5000", hour=5)], [], finance, NOW.replace(hour=6)).payments == ()


def test_failed_old_and_future_payments_are_ignored() -> None:
    finance = history(["400"] * 50)
    failed = pay("F", 12, "9999", status="debited_not_confirmed")
    future = pay("X", 45, "9999")
    old = Payment("O", Decimal("9999"), "x@synupi", NOW - timedelta(days=5), "success", None, EVIDENCE)
    assert scan([failed, future, old], [], finance, NOW).payments == ()


def test_without_bank_history_the_percentile_rule_is_skipped() -> None:
    empty = UserFinance(accounts=(), transactions=(), streams=())
    result = scan([pay("A", 0, "99999", hour=14)], [], empty, NOW.replace(hour=16))
    assert result.payments == ()
    assert result.baseline.percentile_amount is None


def test_collect_requests_from_strangers_are_flagged() -> None:
    finance = history(["400"] * 10, payee="friend@synupi")
    at = NOW - timedelta(minutes=5)
    stranger = CollectRequest("R1", Decimal("15000"), "kyc-desk@synupi", at, "KYC fee", "pending", EVIDENCE)
    friend = CollectRequest("R2", Decimal("500"), "friend@synupi", at, None, "pending", EVIDENCE)
    declined = CollectRequest("R3", Decimal("900"), "other@synupi", at, None, "declined", EVIDENCE)
    result = scan([], [stranger, friend, declined], finance, NOW)
    assert [item.request.request_ref for item in result.requests] == ["R1"]


def test_totals_and_reasons() -> None:
    finance = history(["400"] * 94 + ["8000"] * 6)
    payments = [pay("A", 12, "9999"), pay("B", 15, "9999"), pay("C", 18, "4999")]
    result = scan(payments, [], finance, NOW)
    assert total_of(item.payment for item in result.payments) == Decimal("24997")
    assert fraud_reasons(result.payments) == [
        "First payment to this payee, and more than ₹8,000 (95% of your UPI payments are at or below that)",
        "3 or more payments within 10 minutes",
        "Paid between midnight and 5 AM (1:12 AM to 1:18 AM)",
    ]


# --- honesty --------------------------------------------------------------------------------------------------


def test_blocked_only_with_the_partners_status_and_reference() -> None:
    confirmed = block_outcome("Demo Bank", "XX7710", "FIP", {"channel": "upi", "status": "blocked", "reference": "R1"})
    assert confirmed["state"] == "blocked" and "confirmed by Demo Bank" in confirmed["text"]
    assert confirmed["steps"] == []


@pytest.mark.parametrize(
    "result",
    [
        {"channel": "upi", "status": "blocked", "reference": None},
        {"channel": "upi", "status": "blocked", "reference": ""},
        {"channel": "upi", "status": "not_supported", "reference": None},
        {"channel": "upi", "status": "error"},
        {"channel": "upi"},
        None,
    ],
)
def test_anything_else_is_reported_as_not_blocked(result: dict[str, object] | None) -> None:
    outcome = block_outcome("Demo Bank", "XX4521", "FIP", result)
    assert outcome["state"] == "not_blocked"
    assert "NOT blocked" in outcome["text"]
    assert outcome["steps"], "the user must get steps to block it themselves"


def test_a_pending_block_is_not_called_a_block() -> None:
    outcome = block_outcome("Demo Bank", "XX4521", "FIP", {"channel": "card", "status": "pending", "reference": "P1"})
    assert outcome["state"] == "requested"
    assert "has not confirmed" in outcome["text"]
    assert outcome["steps"]
