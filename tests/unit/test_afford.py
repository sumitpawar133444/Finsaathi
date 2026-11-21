"""'Can I afford it?' (core/decision/afford.py): v1's afford.ts cases adapted, the RBI home-loan down payment, the
inputs read from account data, and the delay a purchase causes to a savings goal."""

from __future__ import annotations

import copy
import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest

from core.clock import IST
from core.decision.afford import (
    GoalInput,
    Money,
    afford_rules,
    assess,
    category_of,
    context_of,
    figures_from_accounts,
    goal_impact,
    min_home_down_payment,
    months_to_finish,
    parse_rules,
)
from core.rules import RuleFileError, load_rule_file
from core.signals.context import AccountView, Evidence, Stream, TxnView, UserFinance

D = Decimal
TODAY = date(2026, 12, 2)


def money(income: int, expenses: int, emis: int, savings: int) -> Money:
    return Money(D(income), D(expenses), D(emis), D(savings))


# --- v1 cases ---------------------------------------------------------------------------------------------------


def test_an_iphone_with_a_comfortable_income_is_a_yes_from_cash() -> None:
    result = assess("iPhone", "personal", D(120000), money(150000, 50000, 0, 400000), today=TODAY)
    assert (result.verdict, result.recommended and result.recommended.id) == ("yes", "cash")
    cash = result.scenarios[0]
    assert (cash.status, cash.savings_after) == ("comfortable", D(280000))
    assert result.context.buffer == D(150000) and result.context.spare == D(250000)


def test_an_iphone_after_a_short_wait() -> None:
    # Spare savings 60,000; half of 70,000 free cash is 35,000 a month: 2 months to save the other 60,000.
    result = assess("iPhone", "personal", D(120000), money(120000, 50000, 0, 210000), today=TODAY)
    assert result.verdict == "yes_with_plan"
    assert result.recommended is not None and result.recommended.kind == "wait"
    assert (result.recommended.wait_months, result.recommended.monthly_saving) == (2, D(35000))


def test_a_15_lakh_car_with_little_free_cash_is_not_now() -> None:
    result = assess("car", "car", D(1500000), money(60000, 40000, 10000, 100000), today=TODAY)
    assert result.verdict == "not_now"
    statuses = {s.id: (s.status, s.reason) for s in result.scenarios}
    assert statuses["cash"] == ("not_possible", "short_of_savings")
    assert statuses["loan_20_down"] == ("not_possible", "down_payment_above_spare")
    assert statuses["loan_0_down"] == ("high_stress", "fails_emi_check")
    assert statuses["wait"] == ("not_possible", "wait_too_long"), "300 months of saving"
    assert result.recommended is None, "a wait longer than three years is not a plan"


def test_a_wait_beyond_the_limit_hides_its_months_and_reports_the_limit() -> None:
    # Rahul's numbers from his accounts: 1,235 free cash, so 618 a month towards an 8 lakh car (1,295 months).
    result = assess("car", "car", D(800000), money(92000, 76565, 14200, 71000), today=TODAY)
    wait = next(s for s in result.scenarios if s.kind == "wait")
    assert (wait.status, wait.reason, wait.wait_months) == ("not_possible", "wait_too_long", None)
    assert (wait.wait_limit_months, wait.monthly_saving) == (36, D(618))
    assert wait.commitment_months == 0
    assert result.recommended is None and result.verdict == "not_now"


@pytest.mark.parametrize(
    ("price", "status", "months", "reason"),
    [
        (30000, "comfortable", 3, None),
        (360000, "manageable", 36, "long_wait"),
        (360001, "not_possible", None, "wait_too_long"),
    ],
)
def test_the_wait_limits_come_from_the_rules(price: int, status: str, months: int | None, reason: str | None) -> None:
    # No spare savings (all of it is the safety buffer); 10,000 a month saved from 20,000 free cash.
    result = assess("phone", "personal", D(price), money(30000, 10000, 0, 30000), today=TODAY)
    wait = next(s for s in result.scenarios if s.kind == "wait")
    assert (wait.status, wait.wait_months, wait.reason) == (status, months, reason)
    assert wait.wait_limit_months == (36 if reason == "wait_too_long" else None)


def test_an_8_lakh_car_with_a_good_income_is_a_yes_with_a_car_loan() -> None:
    result = assess("car", "car", D(800000), money(150000, 50000, 0, 300000), today=TODAY)
    assert result.verdict == "yes_with_plan"
    chosen = result.recommended
    assert chosen is not None and chosen.kind == "loan"
    assert chosen.status == "comfortable" and chosen.quote is not None
    assert chosen.quote.category == "car" and chosen.quote.rate_max is not None
    assert len(chosen.quotes) == 3 and all(q.eligible and q.category == "car" for q in chosen.quotes)
    assert chosen.emi_to_income is not None and chosen.emi_to_income <= D("0.3")
    by_id = {s.id: s for s in result.scenarios}
    assert set(by_id) == {"cash", "loan_20_down", "loan_10_down", "loan_0_down", "wait"}
    assert by_id["loan_20_down"].status == "not_possible", "1.6 lakh down is more than the 1.5 lakh spare"
    assert (by_id["loan_10_down"].down_payment, by_id["loan_10_down"].principal) == (D(80000), D(720000))


def test_a_loan_is_judged_at_the_highest_published_rate() -> None:
    result = assess("laptop", "personal", D(200000), money(80000, 30000, 0, 50000), today=TODAY)
    loan = next(s for s in result.scenarios if s.kind == "loan")
    assert loan.quote is not None and loan.emi_max is not None and loan.emi_min is not None
    assert loan.emi_max > loan.emi_min
    assert loan.emi_to_income == (loan.emi_max / D(80000)).quantize(D("0.001"))
    assert loan.monthly_commitment == loan.emi_max


def test_your_own_down_payment_replaces_the_defaults() -> None:
    result = assess("car", "car", D(800000), money(150000, 50000, 0, 300000), today=TODAY, down_payment=D(100000))
    assert [s.id for s in result.scenarios if s.kind == "loan"] == ["loan_your_down_payment"]
    with pytest.raises(ValueError):
        assess("car", "car", D(800000), money(1, 1, 0, 1), today=TODAY, down_payment=D(900000))
    with pytest.raises(ValueError):
        assess("car", "car", D(0), money(1, 1, 0, 1), today=TODAY)


# --- homes: RBI loan-to-value bands -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("price", "least_down"),
    [
        (2000000, 200000),  # 90% loan (18 lakh, within the 30 lakh band)
        (3500000, 500000),  # 80% would be 28 lakh, not above 30 lakh; the largest allowed is the 30 lakh band cap
        (4000000, 800000),  # 80% loan (32 lakh)
        (9000000, 1800000),  # 80% loan (72 lakh, under the 75 lakh band cap)
        (9500000, 2000000),  # 80% would be 76 lakh: capped at 75 lakh, as 75% (71.25 lakh) is not above 75 lakh
        (20000000, 5000000),  # 75% loan (1.5 crore)
    ],
)
def test_the_minimum_home_down_payment_follows_the_rbi_bands(price: int, least_down: int) -> None:
    assert min_home_down_payment(D(price), afford_rules().home_ltv_bands) == D(least_down)


def test_a_home_is_quoted_at_the_minimum_down_payment() -> None:
    result = assess("flat", "home", D(4000000), money(250000, 80000, 0, 1500000), today=TODAY)
    [loan] = [s for s in result.scenarios if s.kind == "loan"]
    assert (loan.id, loan.down_payment, loan.principal, loan.tenure_months) == (
        "loan_min_down_payment",
        D(800000),
        D(3200000),
        240,
    )
    assert loan.quote is not None and loan.quote.category == "home"


@pytest.mark.parametrize(
    ("item", "category"),
    [
        ("Maruti Swift car", "car"),
        ("Honda Activa scooter", "two_wheeler"),
        ("Royal Enfield bike", "two_wheeler"),
        ("2BHK flat in Pune", "home"),
        ("iPhone 15 Pro", "personal"),
        ("laptop", "personal"),
        ("नई कार", "car"),
        ("दुचाकी", "two_wheeler"),
        ("घर", "home"),
        ("card", "personal"),
    ],
)
def test_the_category_comes_from_the_items_words(item: str, category: str) -> None:
    assert category_of(item) == category


# --- account data -----------------------------------------------------------------------------------------------


def _finance() -> UserFinance:
    seen = datetime(2026, 12, 2, 19, 0, tzinfo=IST)
    ev = Evidence("aa:mock", "fixture", seen)
    account = AccountView(uuid.uuid4(), "Demo Bank", "XXXX1234", D(90000), TODAY, ev)
    emi_group = uuid.uuid4()
    rows: list[TxnView] = []
    for month in (9, 10, 11):
        day = date(2026, month, 5)
        rows += [
            TxnView(account.id, day, D(100000), "CREDIT", "NEFT", "salary", True, None, evidence=ev),
            TxnView(account.id, day, D(5000), "CREDIT", "IMPS", "transfer", False, None, evidence=ev),
            TxnView(account.id, day, D(30000), "DEBIT", "UPI", "rent", True, None, evidence=ev),
            TxnView(account.id, day, D(12000), "DEBIT", "UPI", "groceries", False, None, evidence=ev),
            TxnView(account.id, day, D(10000), "DEBIT", "NACH", "emi", True, emi_group, evidence=ev),
            TxnView(account.id, day, D(5000), "DEBIT", "NACH", "investment", True, None, evidence=ev),
        ]
    rows.append(TxnView(account.id, date(2026, 8, 20), D(99999), "DEBIT", "UPI", "travel", False, None, evidence=ev))
    stream = Stream(emi_group, account.id, "DEBIT", "emi", "NACH", D(10000), 5, date(2026, 11, 5), 3, "Demo HFL", ev)
    return UserFinance(accounts=(account,), transactions=tuple(rows), streams=(stream,))


def test_inputs_from_account_data_average_the_last_whole_months() -> None:
    figures = figures_from_accounts(_finance(), TODAY)
    assert figures is not None
    assert figures.window == (date(2026, 9, 1), date(2026, 11, 30))
    assert figures.monthly_income.value == D(100000), "self-transfers are not income"
    assert figures.monthly_expenses.value == D(42000), "rent and groceries; not the EMI, SIP or August's trip"
    assert figures.existing_emis.value == D(10000)
    assert figures.savings.value == D(90000)
    for figure in (figures.monthly_income, figures.monthly_expenses, figures.existing_emis, figures.savings):
        assert figure.source == "aa:mock" and figure.source_ref.startswith("core.decision.afford:")
    assert figures_from_accounts(UserFinance((), (), ()), TODAY) is None
    stale = UserFinance(_finance().accounts, (), ())
    assert figures_from_accounts(stale, TODAY) is None, "no transactions in the window"


# --- goal impact ------------------------------------------------------------------------------------------------


def test_months_to_finish_with_a_smaller_contribution_for_a_while() -> None:
    assert months_to_finish(D(90000), D(15000), D(15000), 0) == 6
    assert months_to_finish(D(90000), D(15000), D(5000), 6) == 6 + 4, "30,000 in 6 months, then 60,000 at 15,000"
    assert months_to_finish(D(90000), D(15000), D(0), 12) == 12 + 6
    assert months_to_finish(D(20000), D(15000), D(10000), 12) == 2, "done before the commitment ends"
    assert months_to_finish(D(0), D(15000), D(0), 12) == 0


def test_a_loan_that_eats_the_goal_contribution_delays_the_goal() -> None:
    car_fund = GoalInput("g1", "Car", D(800000), D(120000), D(15000))
    impact = goal_impact(car_fund, D(40000), D(30000), 60, TODAY)
    assert impact is not None and impact.affected
    assert (impact.monthly_room, impact.reduced_contribution) == (D(10000), D(10000))
    # 680,000 to go: 46 months at 15,000. With the loan: 600,000 in 60 months at 10,000, then 80,000 in 6 more.
    assert (impact.months_before, impact.months_after, impact.delay_months) == (46, 66, 20)
    assert impact.finish_before == date(2030, 10, 2) and impact.finish_after == date(2032, 6, 2)


def test_no_delay_when_free_cash_still_covers_the_contribution() -> None:
    goal = GoalInput("g1", "Trip", D(100000), D(0), D(10000))
    impact = goal_impact(goal, D(50000), D(20000), 24, TODAY)
    assert impact is not None and not impact.affected and impact.delay_months == 0
    assert goal_impact(goal, D(50000), D(0), 0, TODAY) is not None
    assert goal_impact(GoalInput("g2", "Done", D(100), D(100), D(10)), D(1), D(1), 1, TODAY) is None
    assert goal_impact(GoalInput("g3", "Idle", D(100), D(0), D(0)), D(1), D(1), 1, TODAY) is None


def test_assess_reports_the_goal_delay_of_the_recommended_plan() -> None:
    goal = GoalInput("g1", "Car", D(800000), D(120000), D(30000))
    result = assess("bike", "two_wheeler", D(150000), money(100000, 40000, 0, 120000), today=TODAY, goal=goal)
    assert result.recommended is not None and result.recommended.kind == "loan"
    impact = result.goal_impact
    assert impact is not None
    assert impact.monthly_room == result.context.free_cash - result.recommended.monthly_commitment
    assert impact.affected == (impact.monthly_room < D(30000))
    cash = assess("phone", "personal", D(20000), money(100000, 40000, 0, 400000), today=TODAY, goal=goal)
    assert cash.verdict == "yes" and cash.goal_impact is not None and cash.goal_impact.delay_months == 0


def test_no_goal_impact_when_saving_up_would_take_too_long() -> None:
    goal = GoalInput("g1", "Trip", D(100000), D(0), D(500))
    result = assess("car", "car", D(800000), money(92000, 76565, 14200, 71000), today=TODAY, goal=goal)
    assert result.recommended is None and result.goal_impact is None


@pytest.mark.parametrize("commitment_months", [1, 3, 36, 60, 360])
@pytest.mark.parametrize("room", [0, 1, 4999])
def test_the_goal_delay_never_exceeds_the_commitment(commitment_months: int, room: int) -> None:
    goal = GoalInput("g1", "Car", D(800000), D(0), D(5000))
    impact = goal_impact(goal, D(room) + D(1000), D(1000), commitment_months, TODAY)
    assert impact is not None and impact.affected
    assert 0 < impact.delay_months <= commitment_months


# --- rules ------------------------------------------------------------------------------------------------------


def test_the_rules_carry_the_v1_thresholds_and_the_rbi_source() -> None:
    data = load_rule_file("affordability")
    assert "RBI/2025-26/16" in data["source"] and data["last_verified"] == "2026-11-15"
    rules = afford_rules()
    assert (rules.max_total_emi_to_income, rules.max_new_emi_share_of_free_cash) == (D("0.4"), D("0.5"))
    assert (rules.comfortable_emi_to_income, rules.wait_max_months, rules.savings_share_for_wait) == (
        D("0.3"),
        3,
        D("0.5"),
    )
    assert [band.max_ltv for band in rules.home_ltv_bands] == [D("0.90"), D("0.80"), D("0.75")]
    assert (rules.wait_long_months, rules.last_verified) == (36, date(2026, 11, 15))
    assert data["cap"] == "0.5", "Money SOS keeps its own cap"


def test_bad_rules_are_refused() -> None:
    data = copy.deepcopy(load_rule_file("affordability"))
    for change in (
        {"max_total_emi_to_income": "1.5"},
        {"wait_max_months": 0},
        {"home_ltv_bands": [{"up_to_inr": 3000000, "max_ltv": "0.9"}]},
        {"category_words": {**data["category_words"], "personal": {"en": ["phone"]}}},
    ):
        with pytest.raises(RuleFileError):
            parse_rules({**data, **change})
    missing = {key: value for key, value in data.items() if key != "safety_buffer_months"}
    with pytest.raises(RuleFileError):
        parse_rules(missing)


def test_context_maths() -> None:
    context = context_of(money(92000, 50000, 14200, 200000), afford_rules())
    assert context.free_cash == D(27800)
    assert context.max_new_emi == D(13900)
    assert context.monthly_saving == D(13900)
    assert (context.buffer, context.spare) == (D(150000), D(50000))
    negative = context_of(money(30000, 40000, 0, 0), afford_rules())
    assert (negative.max_new_emi, negative.monthly_saving) == (D(0), D(0))
