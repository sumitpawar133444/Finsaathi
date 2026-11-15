"""Spending insights and "Saathi noticed" tips (core/signals/insights.py) on synthetic inputs (tests/builders.py)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from core.signals.context import TxnView
from core.signals.insights import EmergencyGoal, compute_insights, insights_rules, month_figures
from tests.builders import account, evidence, finance, policy, stream

TODAY = date(2026, 12, 2)
NOV = date(2026, 11, 1)
OCT = date(2026, 10, 1)


def txn(
    acct_id: uuid.UUID, day: date, amount: str, kind: str, category: str, group: uuid.UUID | None = None
) -> TxnView:
    return TxnView(
        acct_id, day, Decimal(amount), kind, "UPI", category, group is not None, group, evidence=evidence("txn")
    )


def month_rows(acct_id: uuid.UUID, start: date, groceries: str, emi_group: uuid.UUID) -> list[TxnView]:
    return [
        txn(acct_id, start.replace(day=7), "90000", "CREDIT", "salary"),
        txn(acct_id, start.replace(day=8), "3000", "DEBIT", "transfer"),
        txn(acct_id, start.replace(day=8), "3000", "CREDIT", "transfer"),
        txn(acct_id, start.replace(day=10), "5000", "DEBIT", "investment"),
        txn(acct_id, start.replace(day=5), "15000", "DEBIT", "emi", emi_group),
        txn(acct_id, start.replace(day=1), "20000", "DEBIT", "rent"),
        txn(acct_id, start.replace(day=12), groceries, "DEBIT", "groceries"),
        txn(acct_id, start.replace(day=30), "250", "CREDIT", "interest"),
    ]


def scenario(nov_groceries: str = "30000", balance: str = "50000") -> tuple:  # type: ignore[type-arg]
    acct = account(balance)
    emi = stream(acct, "DEBIT", "15000", 5, date(2026, 11, 5), category="emi", mode="NACH", counterparty="Test HFC")
    salary = stream(acct, "CREDIT", "90000", 7, date(2026, 11, 7), category="salary")
    rows = [
        *month_rows(acct.id, date(2026, 9, 1), "20000", emi.group_id),
        *month_rows(acct.id, OCT, "20000", emi.group_id),
        *month_rows(acct.id, NOV, nov_groceries, emi.group_id),
    ]
    return finance([acct], [emi, salary], rows), acct, emi


def test_a_months_figures_leave_out_transfers_investments_and_interest() -> None:
    data, _, _ = scenario()
    nov = month_figures(data, NOV)
    assert nov.income == Decimal("90000"), "the self-transfer back and the interest are not income"
    assert nov.spending == Decimal("65000"), "EMI + rent + groceries; not the SIP or the transfer"
    assert (nov.invested, nov.emis, nov.savings) == (Decimal("5000"), Decimal("15000"), Decimal("25000"))
    assert list(nov.by_category) == ["groceries", "rent", "emi"]


def test_month_over_month_change_and_its_tip() -> None:
    data, _, _ = scenario()
    result = compute_insights(data, NOV, TODAY)
    assert result.previous is not None and result.previous.spending == Decimal("55000")
    assert result.change is not None and round(result.change, 4) == Decimal("0.1818")
    [tip] = [t for t in result.tips if t.kind == "spending_change"]
    assert tip.title == "Spending rose 18% in November 2026"
    assert tip.detail == "₹65,000 against ₹55,000 in October 2026, mostly groceries (+₹10,000)."
    assert tip.tone == "warn"


def test_a_small_change_gets_no_tip() -> None:
    data, _, _ = scenario(nov_groceries="21000")  # 56,000 against 55,000: under 5%
    result = compute_insights(data, NOV, TODAY)
    assert result.change is not None and result.change < insights_rules().min_change
    assert not [t for t in result.tips if t.kind == "spending_change"]


def test_upcoming_obligations_and_the_emi_due_tip() -> None:
    data, _, emi = scenario()
    result = compute_insights(data, NOV, TODAY)
    assert [(o.due, o.kind) for o in result.upcoming] == [(date(2026, 12, 5), "emi")]
    [tip] = [t for t in result.tips if t.kind == "emi_due"]
    assert tip.title == "EMI of ₹15,000 to Test HFC is due in 3 days"
    assert tip.data["due_date"] == "2026-12-05"
    assert result.emi_streams == [(emi, date(2026, 12, 5))]


def test_the_emergency_fund_tip_compares_with_spending_and_the_goal() -> None:
    data, _, _ = scenario(balance="50000")
    goal = EmergencyGoal("g1", "Emergency fund", Decimal("150000"), Decimal("40000"))
    result = compute_insights(data, NOV, TODAY, emergency_goal=goal)
    # Average spending Sep-Nov: (55,000 + 55,000 + 65,000) / 3, in whole rupees.
    assert result.average_spending == Decimal("58333")
    assert result.emergency_months == Decimal("0.86")
    [tip] = [t for t in result.tips if t.kind == "emergency_fund"]
    assert tip.tone == "warn"
    assert "Your Emergency fund goal is ₹1,50,000; you've put ₹40,000 towards it." in tip.detail


def test_a_healthy_cushion_and_a_met_goal_get_no_emergency_tip() -> None:
    data, _, _ = scenario(balance="500000")
    goal = EmergencyGoal("g1", "Emergency fund", Decimal("150000"), Decimal("150000"))
    result = compute_insights(data, NOV, TODAY, emergency_goal=goal)
    assert not [t for t in result.tips if t.kind == "emergency_fund"]


def test_a_projected_shortfall_tip() -> None:
    data, _, _ = scenario(balance="10000")  # the EMI on the 5th needs 15,000 before the salary on the 7th
    result = compute_insights(data, NOV, TODAY)
    [tip] = [t for t in result.tips if t.kind == "shortfall"]
    assert tip.tone == "alert"
    assert tip.data["due_date"] == "2026-12-05"
    assert Decimal(tip.data["shortfall"]) > 0


def test_a_policy_renewing_within_thirty_days_gets_a_tip() -> None:
    data, _, _ = scenario()
    soon, later = policy(renewal=TODAY + timedelta(days=20)), policy(renewal=TODAY + timedelta(days=60))
    result = compute_insights(data, NOV, TODAY, policies=[soon, later])
    [tip] = [t for t in result.tips if t.kind == "policy_renewal"]
    assert tip.title == "Your Test Insurer policy renews in 20 days"
    assert tip.data["policy_id"] == str(soon.id)


def test_health_inputs_come_from_the_same_month() -> None:
    data, _, _ = scenario()
    result = compute_insights(data, NOV, TODAY)
    parts = {part.key: part for part in result.health.parts}
    assert parts["savings_rate"].measure["savings_rate"] == "0.2778"  # 25,000 / 90,000
    assert parts["emi_burden"].measure["emi_to_income"] == "0.1667"
    # Before the salary on the 7th only the EMI on the 5th is due, and the balance covers it.
    assert result.due_before_salary == Decimal("15000")
    assert parts["cash_before_salary"].points == 20
