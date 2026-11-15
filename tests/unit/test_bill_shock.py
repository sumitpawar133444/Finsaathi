"""Bill-shock alerts (spec §6.7): above 1.5x the 3-bill median, and new subscriptions."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from core.signals.bill_shock import (
    find_bill_shocks,
    find_new_subscriptions,
    shock_suggestions,
    shock_title,
)
from core.signals.context import TxnView, UserFinance

ACCOUNT = uuid.uuid4()
TODAY = date(2026, 12, 2)


def bill(day: date, amount: str, payee: str = "Demo Card Services", category: str = "credit_card") -> TxnView:
    return TxnView(ACCOUNT, day, Decimal(amount), "DEBIT", "NEFT", category, False, None, counterparty=payee)


def finance(*rows: TxnView) -> UserFinance:
    return UserFinance(accounts=(), transactions=rows, streams=())


CARD_HISTORY = (
    bill(date(2026, 8, 18), "24000"),
    bill(date(2026, 9, 18), "24000"),
    bill(date(2026, 10, 18), "26000"),
)


def test_the_fixture_diwali_card_bill_is_a_shock() -> None:
    [shock] = find_bill_shocks(finance(*CARD_HISTORY, bill(date(2026, 11, 18), "38000")), TODAY)
    assert (shock.usual, shock.extra, shock.ratio) == (Decimal("24000.00"), Decimal("14000.00"), Decimal("1.58"))
    assert shock_title(shock) == "Credit card bill of ₹38,000 is 1.6\u00d7 your usual ₹24,000"
    assert "split payment" in shock_suggestions(shock)[0]["text"]
    assert "₹14,000" in shock_suggestions(shock)[0]["text"]


def test_below_the_ratio_is_not_a_shock() -> None:
    assert find_bill_shocks(finance(*CARD_HISTORY, bill(date(2026, 11, 18), "35999")), TODAY) == []
    assert find_bill_shocks(finance(*CARD_HISTORY, bill(date(2026, 11, 18), "36000")), TODAY) != []


def test_small_bills_need_a_real_increase() -> None:
    rows = [bill(date(2026, m, 12), "600", "Demo Power", "utilities") for m in (8, 9, 10)]
    assert find_bill_shocks(finance(*rows, bill(date(2026, 11, 12), "1500", "Demo Power", "utilities")), TODAY) == []
    assert find_bill_shocks(finance(*rows, bill(date(2026, 11, 12), "1600", "Demo Power", "utilities")), TODAY) != []


def test_needs_three_earlier_bills_and_a_recent_one() -> None:
    assert find_bill_shocks(finance(*CARD_HISTORY[1:], bill(date(2026, 11, 18), "38000")), TODAY) == []
    assert find_bill_shocks(finance(*CARD_HISTORY, bill(date(2026, 11, 18), "38000")), date(2026, 12, 19)) == []


def test_other_categories_and_payees_are_separate() -> None:
    rows = (
        *CARD_HISTORY,
        bill(date(2026, 11, 18), "38000", "Another Card"),
        bill(date(2026, 11, 20), "9000", category="groceries"),
    )
    assert find_bill_shocks(finance(*rows), TODAY) == []


def test_new_subscriptions() -> None:
    streaming = [bill(date(2026, m, 20), "649", "Demo Streaming", "subscription") for m in range(1, 12)]
    new = [
        bill(date(2026, 10, 25), "199", "Demo Cloud", "subscription"),
        bill(date(2026, 11, 25), "199", "Demo Cloud", "subscription"),
    ]
    [found] = find_new_subscriptions(finance(*streaming, *new), TODAY)
    assert (found.payee, found.payments, found.first.txn_date) == ("Demo Cloud", 2, date(2026, 10, 25))
