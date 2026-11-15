from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from core.fixtures.rahul_scenario import load_scenario
from core.signals.normalise import (
    RecurringCandidate,
    categorise,
    counterparty_key,
    detect_recurring,
    is_emi_candidate,
)
from db.models import Transaction
from integrations.aa.mock import fixture_fi_data


def monthly(
    key: str, amount: str, days: list[int], *, start: date = date(2026, 1, 1), txn_type: str = "DEBIT", offset: int = 0
) -> list[RecurringCandidate]:
    items = []
    for month, day in enumerate(days):
        when = date(start.year + (start.month - 1 + month) // 12, (start.month - 1 + month) % 12 + 1, day)
        items.append(RecurringCandidate(offset + month, when, Decimal(amount), txn_type, key))
    return items


# --- categories ---


@pytest.mark.parametrize(
    ("narration", "txn_type", "category"),
    [
        ("NEFT CR SALARY ACME SOFTWARE", "CREDIT", "salary"),
        ("NACH DR DEMOHFL LOAN EMI", "DEBIT", "emi"),
        ("NACH DR SIP DEMO MF", "DEBIT", "investment"),
        ("UPI DR RENT LANDLORD", "DEBIT", "rent"),
        ("UPI AUTOPAY BROADBAND", "DEBIT", "utilities"),
        ("NEFT DR CREDIT CARD BILL", "DEBIT", "credit_card"),
        ("IMPS CR SELF TRANSFER", "CREDIT", "transfer"),
        ("INTEREST CREDIT Q4", "CREDIT", "interest"),
        ("UPI DR DEMO PHARMACY", "DEBIT", "health"),
    ],
)
def test_rules_categorise_narrations(narration: str, txn_type: str, category: str) -> None:
    assert categorise(narration, txn_type) == (category, "rules")


def test_type_restricted_rules_do_not_fire_for_the_other_direction() -> None:
    # "SALARY" on a debit (paying a cook's salary) is not income.
    assert categorise("UPI DR SALARY COOK", "DEBIT")[0] != "salary"


def test_fallback_is_used_only_when_no_rule_matches() -> None:
    calls: list[str] = []

    def guess(narration: str, txn_type: str) -> str | None:
        calls.append(narration)
        return "education"

    assert categorise("UPI DR XYZ ACADEMY", "DEBIT", fallback=guess) == ("education", "llm")
    assert categorise("NACH DR LOAN EMI", "DEBIT", fallback=guess) == ("emi", "rules")
    assert calls == ["UPI DR XYZ ACADEMY"]
    assert categorise("UPI DR XYZ ACADEMY", "DEBIT") == ("other", "fallback")
    assert categorise("UPI DR XYZ ACADEMY", "DEBIT", fallback=lambda n, t: None) == ("other", "fallback")


# --- counterparties ---


def test_counterparty_key_prefers_the_stated_counterparty() -> None:
    assert counterparty_key("anything", "Demo Fibernet (synthetic)") == "DEMO FIBERNET SYNTHETIC"


def test_counterparty_key_reads_the_payee_from_upi_narrations() -> None:
    # Narration format from Setu's sandbox sample.
    assert counterparty_key("UPI/CR/457233689286/Gatik Yohannan/CZBR/64321752") == "GATIK YOHANNAN"


def test_counterparty_key_falls_back_to_the_narration_without_digits() -> None:
    assert counterparty_key("NEFT CR 000123 SALARY ACME") == counterparty_key("NEFT CR 998877 SALARY ACME")


# --- recurring detection ---


def test_salary_with_a_few_days_of_jitter_is_one_stream() -> None:
    groups = detect_recurring(monthly("ACME", "92000", [7, 9, 7, 6, 8, 10], txn_type="CREDIT"))
    assert len(groups) == 1
    assert (len(groups[0].members), groups[0].typical_amount, groups[0].typical_day) == (6, Decimal("92000"), 7)


def test_amount_tolerance_is_ten_percent() -> None:
    inside = monthly("GYM", "1000", [5, 5, 5]) + monthly("GYM", "1100", [5], start=date(2026, 4, 1), offset=3)
    assert len(detect_recurring(inside)[0].members) == 4
    outside = monthly("GYM", "1000", [5, 5, 5]) + monthly("GYM", "1101", [5], start=date(2026, 4, 1), offset=3)
    assert len(detect_recurring(outside)[0].members) == 3


def test_day_tolerance_is_three_days_and_wraps_month_ends() -> None:
    assert detect_recurring(monthly("RENT", "500", [1, 4, 1]))
    assert not detect_recurring(monthly("RENT", "500", [1, 5, 9]))
    wrapped = [
        RecurringCandidate(0, date(2026, 1, 30), Decimal(500), "DEBIT", "RENT"),
        RecurringCandidate(1, date(2026, 3, 1), Decimal(500), "DEBIT", "RENT"),
        RecurringCandidate(2, date(2026, 3, 30), Decimal(500), "DEBIT", "RENT"),
    ]
    assert len(detect_recurring(wrapped)) == 1


def test_needs_three_occurrences() -> None:
    assert not detect_recurring(monthly("NETFLIX", "649", [20, 20]))
    assert detect_recurring(monthly("NETFLIX", "649", [20, 20, 20]))


def test_weekly_payments_are_not_monthly() -> None:
    weekly = [
        RecurringCandidate(i, date(2026, 1, 3) + timedelta(weeks=i), Decimal(400), "DEBIT", "MAID") for i in range(16)
    ]
    assert detect_recurring(weekly) == []


def test_a_frequently_paid_shop_is_not_a_bill_even_if_visits_line_up() -> None:
    lined_up = monthly("KIRANA", "400", [4, 4, 4, 4])
    other_visits = [
        RecurringCandidate(10 + i, date(2026, 1, 9) + timedelta(days=9 * i), Decimal(250), "DEBIT", "KIRANA")
        for i in range(10)
    ]
    assert detect_recurring(lined_up)
    assert detect_recurring(lined_up + other_visits) == []


def test_two_bills_to_one_counterparty_are_two_streams() -> None:
    items = monthly("LANDLORD", "21000", [1, 1, 1, 1]) + monthly("LANDLORD", "2000", [15, 15, 15, 15], offset=4)
    assert sorted(group.typical_amount for group in detect_recurring(items)) == [Decimal(2000), Decimal(21000)]


def test_credits_and_debits_never_mix() -> None:
    items = monthly("SELF", "3000", [8, 8], txn_type="DEBIT") + monthly(
        "SELF", "3000", [8], start=date(2026, 3, 1), txn_type="CREDIT", offset=2
    )
    assert detect_recurring(items) == []


def test_rahul_fixture_streams_are_exactly_the_monthly_bills() -> None:
    scenario = load_scenario()
    salary_account = fixture_fi_data(scenario, "+910000000101", ("DEPOSIT",), date(2025, 12, 3), date(2026, 12, 2))[0]
    assert salary_account.account is not None
    txns = salary_account.account.transactions
    groups = detect_recurring(
        RecurringCandidate(i, t.txn_date, t.amount, t.type, counterparty_key(t.narration, t.counterparty))
        for i, t in enumerate(txns)
    )
    found = {(group.type, group.key): len(group.members) for group in groups}
    assert found == {
        ("CREDIT", "ACME SOFTWARE PVT LTD SYNTHETIC"): 12,
        ("DEBIT", "DEMO HOME FINANCE LTD SYNTHETIC"): 12,
        ("DEBIT", "LANDLORD SYNTHETIC"): 12,
        ("DEBIT", "DEMO POWER DISTRIBUTION SYNTHETIC"): 12,
        ("DEBIT", "DEMO FIBERNET SYNTHETIC"): 12,
        ("DEBIT", "DEMO MUTUAL FUND SYNTHETIC"): 12,
        ("DEBIT", "SELF DEMO SAVINGS BANK"): 12,
        ("DEBIT", "VASANT DESHMUKH"): 12,
        ("DEBIT", "DEMO STREAMING SYNTHETIC"): 12,
        # The Diwali card bill in November is >10% above the usual ₹24,000, so it is not part of the stream.
        ("DEBIT", "DEMO CARD SERVICES SYNTHETIC"): 11,
    }


@pytest.mark.parametrize(
    ("mode", "category", "recurring", "expected"),
    [
        ("NACH", "emi", True, True),
        ("ACH", "other", True, True),
        ("NACH", "investment", True, False),
        ("UPI", "emi", True, False),
        ("NACH", "emi", False, False),
    ],
)
def test_emi_candidates(mode: str, category: str, recurring: bool, expected: bool) -> None:
    txn = Transaction(type="DEBIT", mode=mode, category=category, is_recurring=recurring)
    assert is_emi_candidate(txn) is expected
