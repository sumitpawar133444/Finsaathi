from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from core.signals.cashflow_forecast import (
    EmiRules,
    emi_rules,
    expected_dates,
    median_daily_spend,
    predict_emi_risks,
    project_balances,
    risk_body,
    risk_title,
)
from tests.builders import account, daily_spend, finance, stream

DEC_2 = date(2026, 12, 2)


def rahul_like(*, salary_day: int = 7, balance: str = "11000", savings: str = "60000", extra_streams=()):  # type: ignore[no-untyped-def]
    salary_acct = account(balance)
    savings_acct = account(savings, name="savings")
    streams = [
        stream(salary_acct, "CREDIT", "92000", salary_day, date(2026, 11, salary_day), category="salary"),
        stream(
            salary_acct,
            "DEBIT",
            "14200",
            5,
            date(2026, 11, 5),
            category="emi",
            mode="NACH",
            counterparty="Demo Home Finance",
        ),
        stream(salary_acct, "DEBIT", "21000", 1, date(2026, 12, 1), category="rent", mode="UPI"),
        stream(salary_acct, "DEBIT", "3000", 8, date(2026, 11, 8), category="transfer", mode="IMPS"),
        *[builder(salary_acct) for builder in extra_streams],
    ]
    return finance([salary_acct, savings_acct], streams, daily_spend(salary_acct, "400"))


def test_rahul_shortfall_is_4400_with_9800_projected() -> None:
    [risk] = predict_emi_risks(rahul_like(), DEC_2)
    assert (risk.due_date, risk.lead_days) == (date(2026, 12, 5), 3)
    assert (risk.starting_balance, risk.daily_spend) == (Decimal("11000"), Decimal("400"))
    assert (risk.projected_balance, risk.shortfall) == (Decimal("9800"), Decimal("4400"))
    assert risk_title(risk) == "EMI on 5th may bounce — move ₹4,400 from savings?"
    assert risk_body(risk).startswith("Your ₹14,200 EMI to Demo Home Finance is due on the 5th.")
    assert [s.kind for s in risk.suggestions] == ["move_funds", "request_due_date_change", "pay_partial_in_advance"]


def test_every_figure_has_evidence() -> None:
    [risk] = predict_emi_risks(rahul_like(), DEC_2)
    facts = {fact["key"]: fact for fact in risk.facts}
    assert {
        "starting_balance",
        "emi_amount",
        "daily_spend",
        "projected_balance",
        "shortfall",
        "salary_usual_day",
        "move_from_balance",
    } <= set(facts)
    for fact in facts.values():
        assert fact["source"] and fact["source_ref"] and fact["observed_at"]
    assert facts["shortfall"]["value"] == "4400"


def test_no_alert_when_salary_arrives_early() -> None:
    # Salary usually on the 1st: even 3 days late (the 4th) it lands before the EMI on the 5th.
    assert predict_emi_risks(rahul_like(salary_day=1), DEC_2) == []


def test_salary_counted_only_on_its_latest_likely_date() -> None:
    # Usually the 2nd -> assumed the 5th, the EMI day itself, so it arrives in time.
    assert predict_emi_risks(rahul_like(salary_day=2), DEC_2) == []
    # Usually the 3rd -> assumed the 6th: too late for the 5th.
    assert predict_emi_risks(rahul_like(salary_day=3), DEC_2)[0].shortfall == Decimal("4400")


def test_multiple_emis_do_not_double_count() -> None:
    def car_loan(acct):  # type: ignore[no-untyped-def]
        return stream(acct, "DEBIT", "3000", 6, date(2026, 11, 6), category="emi", mode="ACH")

    first, second = predict_emi_risks(rahul_like(extra_streams=(car_loan,)), DEC_2)
    assert (first.due_date, first.shortfall) == (date(2026, 12, 5), Decimal("4400"))
    # After the home loan (covered by moving ₹4,400) the account holds 0 on the 5th, -400 on the 6th.
    assert (second.due_date, second.projected_balance, second.shortfall) == (
        date(2026, 12, 6),
        Decimal("-400"),
        Decimal("3400"),
    )


def test_no_suggestion_to_move_money_that_is_not_there() -> None:
    [risk] = predict_emi_risks(rahul_like(savings="1000"), DEC_2)
    assert risk.suggestions[0].kind == "request_due_date_change"
    assert risk_title(risk) == "EMI on 5th may bounce — ₹4,400 short"


def test_buffer_is_configurable() -> None:
    rules = replace(emi_rules(), buffer=Decimal("1000"))
    assert predict_emi_risks(rahul_like(), DEC_2, rules)[0].shortfall == Decimal("5400")


def test_enough_balance_means_no_alert() -> None:
    assert predict_emi_risks(rahul_like(balance="15400"), DEC_2) == []
    assert predict_emi_risks(rahul_like(balance="15399"), DEC_2)[0].shortfall == Decimal("1")


def test_missing_data_raises_nothing() -> None:
    acct = account("11000")
    assert predict_emi_risks(finance([acct]), DEC_2) == []  # no EMI stream
    assert predict_emi_risks(finance([]), DEC_2) == []  # no accounts
    only_emi = finance([acct], [stream(acct, "DEBIT", "14200", 5, date(2026, 11, 5), category="emi", mode="NACH")])
    # No spending history: baseline spend is 0, so 11,000 is projected and the EMI is 3,200 short.
    assert predict_emi_risks(only_emi, DEC_2)[0].shortfall == Decimal("3200")


def test_a_stale_balance_is_not_projected() -> None:
    assert predict_emi_risks(rahul_like(), date(2026, 12, 20)) == []


def test_an_emi_already_paid_this_month_is_not_due_again() -> None:
    acct = account("5000", as_of=date(2026, 12, 6))
    paid = stream(acct, "DEBIT", "14200", 5, date(2026, 12, 5), category="emi", mode="NACH")
    assert expected_dates(paid, date(2026, 12, 7), date(2026, 12, 20), delay_days=0) == []
    assert expected_dates(paid, date(2026, 12, 7), date(2027, 1, 10), delay_days=0) == [date(2027, 1, 5)]


def test_investment_mandates_are_not_emis() -> None:
    def sip(acct):  # type: ignore[no-untyped-def]
        return stream(acct, "DEBIT", "50000", 4, date(2026, 11, 4), category="investment", mode="NACH")

    risks = predict_emi_risks(rahul_like(extra_streams=(sip,)), DEC_2)
    # The SIP is a recurring debit that drains the balance, but it never gets its own EMI alert.
    assert [risk.emi.category for risk in risks] == ["emi"]
    assert risks[0].projected_balance == Decimal("-40200")


def test_median_counts_quiet_days_as_zero() -> None:
    acct = account("0")
    sparse = finance([acct], transactions=daily_spend(acct, "400", days=40))
    assert median_daily_spend(sparse, acct.id, DEC_2, 90) == Decimal(0)
    assert median_daily_spend(sparse, acct.id, DEC_2, 60) == Decimal(400)


def test_the_daily_projection_matches_the_emi_risk() -> None:
    [risk] = predict_emi_risks(rahul_like(), DEC_2)
    [projection] = project_balances(rahul_like(), DEC_2)
    by_day = {day.day: day for day in projection.days}
    assert len(projection.days) == 14
    assert projection.days[0].day == date(2026, 12, 3)
    assert by_day[date(2026, 12, 3)].balance == Decimal("10600")
    due = by_day[risk.due_date]
    assert due.balance == risk.projected_balance == Decimal("9800")
    assert [emi.amount for emi in due.emis] == [Decimal("14200")]


def test_the_projection_does_not_assume_a_shortfall_is_covered() -> None:
    [projection] = project_balances(rahul_like(), DEC_2)
    by_day = {day.day: day for day in projection.days}
    assert by_day[date(2026, 12, 6)].balance == Decimal("9800") - Decimal("14200") - Decimal("400")
    assert by_day[date(2026, 12, 8)].balance == Decimal("-5200") - Decimal("400") - Decimal("3000")
    [salary] = by_day[date(2026, 12, 10)].credits
    assert (salary.category, salary.amount) == ("salary", Decimal("92000"))


def test_the_projection_shows_where_its_figures_come_from() -> None:
    [projection] = project_balances(rahul_like(), DEC_2)
    facts = {fact["key"]: fact for fact in projection.facts}
    assert {"starting_balance", "daily_spend", "projected_balance"} <= set(facts)
    assert facts["daily_spend"]["value"] == "400"
    streams = [fact for key, fact in facts.items() if key.startswith("stream_")]
    assert sorted(fact["value"] for fact in streams) == ["14200", "92000"]
    assert all(fact["source"] and fact["source_ref"] and fact["observed_at"] for fact in facts.values())


def test_accounts_without_an_emi_are_not_projected() -> None:
    acct = account("5000")
    salary_only = finance([acct], [stream(acct, "CREDIT", "50000", 7, date(2026, 11, 7), category="salary")])
    assert project_balances(salary_only, DEC_2) == []


def test_rules_come_from_config() -> None:
    assert emi_rules() == EmiRules(
        horizon_days=14,
        min_lead_days=3,
        credit_delay_days=3,
        discretionary_window_days=90,
        buffer=Decimal("0"),
        high_severity_lead_days=3,
    )
