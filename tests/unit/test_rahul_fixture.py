"""The Rahul fixture must encode the §13 story exactly; later milestones compute their numbers from it."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from statistics import median

import pytest

from core.fixtures.rahul_scenario import (
    FixtureTxn,
    RahulScenario,
    daily_closing_balances,
    expand_transactions,
    load_scenario,
)

ANCHOR_DAY = date(2026, 12, 2)


@pytest.fixture(scope="module")
def scenario() -> RahulScenario:
    return load_scenario()


@pytest.fixture(scope="module")
def rows(scenario: RahulScenario) -> list[FixtureTxn]:
    return expand_transactions(scenario)


def age(dob: date) -> int:
    return ANCHOR_DAY.year - dob.year - ((ANCHOR_DAY.month, ANCHOR_DAY.day) < (dob.month, dob.day))


def test_people_match_the_story(scenario: RahulScenario) -> None:
    rahul, baba = scenario.users["rahul"], scenario.users["baba"]
    assert (age(rahul.dob), rahul.language, rahul.city) == (32, "hinglish", "Pune (Hinjewadi)")
    assert age(baba.dob) == 72
    assert scenario.family_circle.owner == "baba"
    assert scenario.family_circle.members[0].scopes == ["view_policy", "raise_claim", "track_case"]


def test_fixture_is_marked_synthetic_with_unroutable_phones(scenario: RahulScenario) -> None:
    assert scenario.synthetic is True
    assert all(user.phone.startswith("+910") for user in scenario.users.values())


def test_expansion_is_deterministic(scenario: RahulScenario, rows: list[FixtureTxn]) -> None:
    assert expand_transactions(scenario) == rows
    assert len({row.ref for row in rows}) == len(rows)


def test_salary_is_92000_usually_on_the_7th(rows: list[FixtureTxn]) -> None:
    salary = [row for row in rows if row.recurring_key == "salary"]
    assert len(salary) == 12
    assert {row.amount for row in salary} == {Decimal("92000.00")}
    days = [row.txn_date.day for row in salary]
    assert max(set(days), key=days.count) == 7
    assert all(abs(day - 7) <= 3 for day in days)


def test_emi_is_14200_by_nach_on_the_5th(rows: list[FixtureTxn]) -> None:
    emis = [row for row in rows if row.recurring_key == "home_loan_emi"]
    assert len(emis) == 12
    assert {(row.amount, row.mode, row.txn_date.day) for row in emis} == {(Decimal("14200.00"), "NACH", 5)}


def test_balances_close_at_the_anchor_values(scenario: RahulScenario, rows: list[FixtureTxn]) -> None:
    assert daily_closing_balances(scenario, rows, "salary")[ANCHOR_DAY] == Decimal("11000.00")
    assert daily_closing_balances(scenario, rows, "savings")[ANCHOR_DAY] == Decimal("60000.00")


def test_history_never_goes_negative_and_no_earlier_emi_bounced(
    scenario: RahulScenario, rows: list[FixtureTxn]
) -> None:
    balances = daily_closing_balances(scenario, rows, "salary")
    assert min(balances.values()) > 0
    for emi in (row for row in rows if row.recurring_key == "home_loan_emi"):
        before_due = balances[emi.txn_date - timedelta(days=1)]
        assert before_due >= emi.amount, f"EMI on {emi.txn_date} would have bounced"


def test_median_daily_discretionary_spend_is_400(rows: list[FixtureTxn]) -> None:
    window = {ANCHOR_DAY - timedelta(days=n) for n in range(90)}
    daily: dict[date, Decimal] = defaultdict(Decimal)
    for row in rows:
        if row.account == "salary" and row.type == "DEBIT" and row.recurring_key is None and row.txn_date in window:
            daily[row.txn_date] += row.amount
    assert len(daily) == 90
    assert median(daily.values()) == Decimal("400.00")


def test_emi_shortfall_arithmetic_matches_the_spec(scenario: RahulScenario, rows: list[FixtureTxn]) -> None:
    """§6.5: projected ₹9,800 on the 5th, ₹4,400 short. M3 must reach the same numbers from the data."""
    expected = scenario.expected["emi_alert"]
    closing = daily_closing_balances(scenario, rows, "salary")[ANCHOR_DAY]
    no_recurring_debits_before_due = not [
        row for row in rows if row.recurring_key and date(2026, 12, 3) <= row.txn_date < date(2026, 12, 5)
    ]
    assert no_recurring_debits_before_due
    projected = closing - 3 * Decimal(expected["median_daily_discretionary"])  # 3rd, 4th and 5th
    assert projected == Decimal(expected["projected_balance_on_due_date"]) == Decimal("9800.00")
    shortfall = Decimal(expected["emi_amount"]) + Decimal(expected["buffer"]) - projected
    assert shortfall == Decimal(expected["shortfall"]) == Decimal("4400.00")
    savings = daily_closing_balances(scenario, rows, "savings")[ANCHOR_DAY]
    assert savings >= shortfall


def test_baba_policy_has_the_room_rent_cap(scenario: RahulScenario) -> None:
    policy = scenario.policies[0]
    assert policy.sum_insured == Decimal("300000.00")
    daily_cap = policy.sum_insured * (policy.room_rent_cap_value or Decimal(0)) / 100
    assert daily_cap == Decimal("3000.00")
    clause = next(clause for clause in policy.clauses if clause.clause_ref == "4.2")
    assert "1% of the sum insured" in clause.text


def test_later_events_add_up(scenario: RahulScenario) -> None:
    case, discharge = scenario.later["hospital_case"], scenario.later["discharge"]
    estimate, cashless, pay_now, gap = (Decimal(case[k]) for k in ("estimate", "cashless_approved", "pay_now", "gap"))
    assert estimate - cashless - pay_now == gap == Decimal("30000.00")
    assert Decimal(case["full_loan_alternative"]) - gap == Decimal("130000.00")
    assert Decimal(discharge["deducted_amount"]) == Decimal("18000.00")
    failed = scenario.later["failed_payment"]
    assert (failed["kind"], Decimal(failed["amount"])) == ("failed_upi_merchant", Decimal("20000.00"))
    assert date.fromisoformat(failed["txn_date"]) + timedelta(days=5) == date.fromisoformat(
        scenario.expected["money_owed"]["deadline"]
    )
