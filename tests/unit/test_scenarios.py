"""What-if scenarios and the goal planner (core/decision/scenarios.py, C7), with hand-checked numbers.

The persona is the brief's "Priya" (docs/COACH_BUILD_PLAN.md §5), synthetic: income ₹1,10,000; fixed costs ₹46,000;
an emergency fund of 1.8 months; a Goa trip goal (March 2027) and a home down payment (December 2029). Today is
21 Nov 2026, so month 1 is December 2026 and April 2027 is month 5.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from typing import Any

import pytest

from core.decision import scenarios as s
from core.decision.goals import compute_goal
from core.rules import RuleFileError, load_rule_file
from core.signals import what_if as forecast
from core.signals.context import Evidence, Stream

TODAY = date(2026, 11, 21)
APRIL = 5


def priya(**changes: Any) -> s.PlanInputs:
    base = s.PlanInputs(
        today=TODAY,
        income=D(110000),
        fixed=(
            s.FixedItem("rent", "Landlord", "rent", D(25000)),
            s.FixedItem("emi", "Bank", "emi", D(12000)),
            s.FixedItem("power", "Power", "utilities", D(3500)),
            s.FixedItem("insurance", "Insurer", "insurance", D(4000)),
            s.FixedItem("ott", "OTT", "subscription", D(1500)),
        ),
        variable={"food": D(8000), "groceries": D(7000), "shopping": D(5000), "transport": D(3000)},
        liquid=D(98100),
        essential_categories=frozenset({"rent", "emi", "utilities", "insurance", "groceries", "transport"}),
        goals=(
            s.PlanGoal("trip", "Goa trip", "travel", D(60000), D(6000), D(6000), date(2027, 3, 31), "high"),
            s.PlanGoal(
                "home", "Home down payment", "home", D(1500000), D(300000), D(35000), date(2029, 12, 31), "medium"
            ),
        ),
        subscriptions=(s.SubscriptionItem("sub-ott", "OTT", "subscription", D(1500), D(1500), date(2026, 12, 5)),),
    )
    return replace(base, **changes)


def goals(sim: s.Simulation) -> dict[str, s.GoalComparison]:
    return {g.goal.id: g for g in sim.goals}


def test_the_profile_matches_the_brief() -> None:
    inputs = priya()
    assert sum(i.amount for i in inputs.fixed) == D(46000)
    sim = s.simulate(inputs, [])
    first = sim.baseline.months[0]
    assert (first.month, first.free_cash, first.contributions, first.unallocated) == (
        date(2026, 12, 1),
        D("41000.00"),
        D("41000.00"),
        D("0.00"),
    )
    # Essential spend 25,000 + 12,000 + 3,500 + 4,000 + 7,000 + 3,000 = 54,500; 98,100 / 54,500 = 1.8 months.
    assert first.essential == D("54500.00") and first.emergency_months == D("1.80")


def test_brief_example_dining_out_cut_by_30_percent_brings_the_trip_forward_two_months() -> None:
    # Dining 8,000 - 30% = 5,600: 2,400 more free cash a month, which goes to the first goal (the trip, high priority).
    # Trip: 54,000 left. Baseline 54,000 / 6,000 = 9 months -> 21 Aug 2027. With 8,400 a month: 6.43 -> 7 months,
    # 21 Jun 2027. The 2,400 then moves on to the home goal: 6 x 35,000 = 2,10,000 by May, then 37,400 a month for
    # the remaining 9,90,000 = 26.47 -> 27 months: 33 against 35, 21 Aug 2029 against 21 Oct 2029.
    sim = s.simulate(priya(), [s.category_change("food", D(-30))])
    found = goals(sim)
    trip, home = found["trip"], found["home"]
    assert (trip.baseline.months, trip.baseline.completion) == (9, date(2027, 8, 21))
    assert (trip.scenario.months, trip.scenario.completion) == (7, date(2027, 6, 21))
    assert trip.delta_months == -2
    assert (home.baseline.completion, home.scenario.completion, home.delta_months) == (
        date(2029, 10, 21),
        date(2029, 8, 21),
        -2,
    )
    assert sim.scenario.months[0].free_cash == D("43400.00")
    assert sim.scenario.months[0].variable == D("20600.00")


def test_brief_example_rent_up_5000_from_april_pushes_the_home_goal_out_five_months() -> None:
    # Rent 25,000 -> 30,000 from April 2027 (month 5): 5,000 less free cash, taken from the last goal (home).
    # Home: 12,00,000 left. Baseline ceil(12,00,000 / 35,000) = 35 months -> 21 Oct 2029 (on track for Dec 2029).
    # With the rise: 4 x 35,000 = 1,40,000 to March, then 30,000 a month for 10,60,000 = 35.33 -> 36 months:
    # 40 months, 21 Mar 2030, 5 months later and past the target date. The trip does not move.
    scenario = s.fixed_cost_change(category="rent", delta=D(5000), from_month=APRIL)
    sim = s.simulate(priya(), [scenario])
    home, trip = goals(sim)["home"], goals(sim)["trip"]
    assert (home.baseline.months, home.baseline.completion) == (35, date(2029, 10, 21))
    assert (home.scenario.months, home.scenario.completion) == (40, date(2030, 3, 21))
    assert home.delta_months == 5
    assert (home.on_track(home.baseline), home.on_track(home.scenario)) == (True, False)
    assert trip.delta_months == 0
    march, april = sim.scenario.months[3], sim.scenario.months[4]
    assert (march.month, march.fixed, april.month, april.fixed) == (
        date(2027, 3, 1),
        D("46000.00"),
        date(2027, 4, 1),
        D("51000.00"),
    )
    assert home.scenario.contributions[3:5] == (D(35000), D("30000.00"))


def test_both_brief_changes_combined() -> None:
    sim = s.simulate(
        priya(), [s.category_change("food", D(-30)), s.fixed_cost_change(category="rent", delta=D(5000), from_month=5)]
    )
    found = goals(sim)
    # Months 1-4: +2,400 to the trip; from April the net -2,600 comes out of the home goal.
    assert (found["trip"].scenario.completion, found["trip"].delta_months) == (date(2027, 7, 21), -1)
    assert (found["home"].scenario.completion, found["home"].delta_months) == (date(2029, 12, 21), 2)


def test_constant_contributions_match_compute_goal() -> None:
    sim = s.simulate(priya(), [], horizon=6)
    for comparison in sim.goals:
        goal = comparison.goal
        numbers = compute_goal(
            target=goal.target,
            saved=goal.saved,
            target_date=goal.target_date,
            contribution=goal.contribution,
            status="active",
            today=TODAY,
        )
        assert comparison.baseline.completion == numbers.expected_completion
        assert comparison.required_monthly == numbers.required_monthly
    # Past a 6-month horizon the home goal is still found through months_to_finish.
    assert goals(sim)["home"].baseline.months == 35


def test_income_change_from_a_month() -> None:
    sim = s.simulate(priya(), [s.income_change(pct=D(10), from_month=3)])
    rows = sim.scenario.months
    assert [r.income for r in rows[:4]] == [D("110000.00"), D("110000.00"), D("121000.00"), D("121000.00")]
    # 11,000 more a month from February goes to the trip first.
    trip = goals(sim)["trip"]
    # 2 x 6,000 = 12,000 by January, then 17,000 a month for the other 42,000: 3 more months, 5 in all.
    assert (trip.scenario.months, trip.scenario.completion, trip.delta_months) == (5, date(2027, 4, 21), -4)
    raise_by_amount = s.simulate(priya(), [s.income_change(delta=D(-20000))])
    assert raise_by_amount.scenario.months[0].free_cash == D("21000.00")
    # 20,000 less: the home goal (last) drops from 35,000 to 15,000; the trip keeps its 6,000.
    assert raise_by_amount.scenario.months[0].contributions == D("21000.00")
    assert goals(raise_by_amount)["home"].scenario.contributions[0] == D("15000.00")


def test_a_shortfall_bigger_than_goal_money_comes_out_of_the_bank() -> None:
    sim = s.simulate(priya(), [s.income_change(delta=D(-50000))])
    first = sim.scenario.months[0]
    assert (first.free_cash, first.contributions, first.unallocated) == (D("-9000.00"), D("0.00"), D("-9000.00"))
    assert first.liquid == D("89100.00")
    assert goals(sim)["home"].scenario.months is None


def test_one_off_and_contribution_change_and_pause() -> None:
    laptop = s.one_off(D(80000), 4, label="Laptop")
    sim = s.simulate(priya(), [laptop])
    assert sim.scenario.months[3].one_off == D("80000.00") and sim.scenario.months[3].free_cash == D("-39000.00")
    today_spend = s.simulate(priya(), [s.one_off(D(10000), 0)])
    assert today_spend.scenario.opening_liquid == D("88100.00")
    windfall = s.simulate(priya(), [s.one_off(D(30000), 1, income=True)])
    assert windfall.scenario.months[0].free_cash == D("71000.00")
    more = s.simulate(priya(), [s.contribution_change("trip", D(9000))])
    trip = goals(more)["trip"]
    assert (trip.scenario.months, trip.scenario.completion) == (6, date(2027, 5, 21))
    # Saving 3,000 more than free cash allows draws the bank down by 3,000 a month.
    assert more.scenario.months[0].unallocated == D("-3000.00")
    paused = s.simulate(priya(), [s.pause_subscription("sub-ott")])
    assert (paused.scenario.months[0].paused, paused.scenario.months[0].free_cash) == (D("1500.00"), D("42500.00"))


def test_category_change_on_a_fixed_category_and_stream_changes() -> None:
    sim = s.simulate(priya(), [s.category_change("utilities", D(-20))])
    assert sim.scenario.months[0].fixed == D("45300.00")
    by_stream = s.simulate(priya(), [s.fixed_cost_change(stream_id="emi", amount=D(0), from_month=2)])
    assert [r.fixed for r in by_stream.scenario.months[:2]] == [D("46000.00"), D("34000.00")]
    pct = s.simulate(priya(), [s.fixed_cost_change(category="rent", pct=D(15), from_month=APRIL)])
    assert pct.scenario.months[4].fixed == D("49750.00")


def test_allocate_to_sends_freed_money_to_a_chosen_goal() -> None:
    sim = s.simulate(priya(), [s.category_change("food", D(-30))], allocate_to="home")
    assert goals(sim)["home"].scenario.contributions[0] == D("37400.00")
    assert goals(sim)["trip"].delta_months == 0


@pytest.mark.parametrize(
    ("scenario", "message"),
    [
        (lambda: s.category_change("dining", D(-30)), "No spending on dining"),
        (lambda: s.fixed_cost_change(category="gym", delta=D(500)), "No fixed cost for gym"),
        (lambda: s.fixed_cost_change(stream_id="nope", delta=D(500)), "Unknown recurring payment"),
        (lambda: s.contribution_change("nope", D(100)), "Unknown or inactive goal"),
        (lambda: s.pause_subscription("nope"), "Unknown subscription"),
    ],
)
def test_scenarios_must_name_something_in_the_profile(scenario: object, message: str) -> None:
    with pytest.raises(s.ScenarioError, match=message):
        s.simulate(priya(), [scenario()])  # type: ignore[operator]


def test_bad_values_are_refused() -> None:
    with pytest.raises(s.ScenarioError, match="between"):
        s.category_change("food", D(-150))
    with pytest.raises(s.ScenarioError, match="exactly one"):
        s.income_change(pct=D(5), delta=D(100))
    with pytest.raises(s.ScenarioError, match="either"):
        s.fixed_cost_change(category="rent", stream_id="rent", delta=D(1))
    with pytest.raises(s.ScenarioError, match="past"):
        s.income_change(pct=D(5), from_month=-1)
    with pytest.raises(s.ScenarioError, match="above 0"):
        s.one_off(D(0), 1)
    with pytest.raises(s.ScenarioError, match="horizon"):
        s.simulate(priya(), [], horizon=500)
    with pytest.raises(s.ScenarioError, match="Up to"):
        s.simulate(priya(), [s.category_change("food", D(-1))] * 11)


def test_scenario_dict_round_trip_shape() -> None:
    assert s.scenario_dict(s.fixed_cost_change(category="rent", delta=D(5000), from_month=5)) == {
        "type": "fixed_cost_change",
        "category": "rent",
        "delta": "5000.00",
        "from_month": 5,
    }


def test_the_rules_file_has_a_source_and_sane_values() -> None:
    rules = s.plan_rules()
    assert rules.horizon_months == 24 and rules.cap_for("rent") == 0 and rules.cap_for("food") == D(50)
    assert set(rules.disclosure) == {"en", "hi", "mr"}
    with pytest.raises(RuleFileError):
        s.parse_rules({**load_rule_file("plan"), "horizon_months": 0})


# --- the 30-day view ------------------------------------------------------------------------------------------


def _window() -> s.DayWindow:
    evidence = Evidence("aa:mock", "synthetic", datetime(2026, 11, 20, tzinfo=UTC))
    account = uuid.uuid4()
    rent = Stream(
        uuid.uuid4(), account, "DEBIT", "rent", "UPI", D(25000), 1, date(2026, 11, 1), 6, "Landlord", evidence
    )
    salary = Stream(
        uuid.uuid4(), account, "CREDIT", "salary", "NEFT", D(110000), 7, date(2026, 11, 7), 6, "Employer", evidence
    )
    items = (
        forecast.Item("rent:2026-12-01", date(2026, 12, 1), D(-25000), "Landlord", "bill", rent),
        forecast.Item("salary:2026-12-07", date(2026, 12, 7), D(110000), "Employer", "salary", salary),
    )
    return s.DayWindow(D(20000), date(2026, 11, 22), 30, items, D(500), D(0))


def test_thirty_day_view_applies_the_scenarios_to_items_and_daily_spend() -> None:
    window = _window()
    baseline, scenario = s.thirty_day(window, priya(), [s.fixed_cost_change(category="rent", delta=D(5000))])
    # 20,000 - 500 a day; rent on 1 Dec (day 10): 20,000 - 10 x 500 - 25,000 = -10,000 (-15,000 with the rise).
    assert baseline.days[9].day == date(2026, 12, 1) and baseline.days[9].balance == D(-10000)
    assert scenario.days[9].balance == D(-15000)
    assert (baseline.shortfall.amount, scenario.shortfall.amount) == (D(12500), D(17500))
    _, cut = s.thirty_day(window, priya(), [s.category_change("food", D(-30))])
    # 2,400 less a month: 80 a day back.
    assert cut.days[0].balance - baseline.days[0].balance == D("80.00")
    _, raised = s.thirty_day(window, priya(), [s.income_change(pct=D(10))])
    assert raised.days[15].balance - baseline.days[15].balance == D(11000)
    _, later = s.thirty_day(window, priya(), [s.income_change(pct=D(10), from_month=2)])
    assert later.days[-1].balance == baseline.days[-1].balance, "January is outside the 30 days"
    _, laptop = s.thirty_day(window, priya(), [s.one_off(D(40000), 1)])
    assert laptop.days[9].balance == baseline.days[9].balance - D(40000)
    assert window.start + timedelta(days=9) == date(2026, 12, 1)


def test_an_older_balance_is_carried_to_today_and_the_view_starts_today() -> None:
    # The balance is from 21 Nov (start 22 Nov); today on the app clock is 25 Nov.
    window = replace(_window(), shown_from=date(2026, 11, 25))
    assert (window.first_day, window.lead, window.last_day) == (date(2026, 11, 25), 3, date(2026, 12, 24))
    baseline, scenario = s.thirty_day(window, priya(), [s.category_change("food", D(-30)), s.one_off(D(1000), 0)])
    assert len(baseline.days) == 30 and baseline.days[0].day == date(2026, 11, 25)
    # 20,000 - 4 days x 500; rent on 1 Dec (the 7th day shown): 18,000 - 6 x 500 - 25,000 = -10,000.
    assert baseline.days[0].balance == D(18000)
    assert baseline.days[6].day == date(2026, 12, 1) and baseline.days[6].balance == D(-10000)
    # The cut counts from today only (80 a day), and today's one-off lands today, not on the balance's day.
    assert scenario.days[0].balance - baseline.days[0].balance == D("80.00") - D(1000)
    assert baseline.shortfall.lowest_day >= date(2026, 11, 25)
    # A balance from today or later is not moved.
    assert replace(_window(), shown_from=date(2026, 11, 20)).first_day == date(2026, 11, 22)


def test_no_shortfall_is_zero_and_never_judged_on_days_before_today() -> None:
    rich = replace(_window(), opening=D(100000))
    baseline, _ = s.thirty_day(rich, priya(), [])
    assert baseline.shortfall.amount == D(0) and baseline.shortfall.first_day is None
    # Below the minimum only before today: the days shown are fine, so no shortfall.
    dip = replace(
        _window(),
        opening=D(0),
        items=(*_window().items, forecast.Item("gift:2026-11-23", date(2026, 11, 23), D(60000), "Gift", "transfer")),
        shown_from=date(2026, 11, 24),
    )
    assert s.thirty_day(replace(dip, shown_from=None), priya(), [])[0].shortfall.amount == D(500)
    shown, _ = s.thirty_day(dip, priya(), [])
    assert shown.days[0].day == date(2026, 11, 24) and shown.shortfall.amount == D(0)


def test_goal_rows_show_the_money_going_to_each_goal_in_the_month_that_changes() -> None:
    # Food -30%: 2,400 more from month 1 to the trip (first in order): 6,000 -> 8,400 in December 2026.
    sim = s.simulate(priya(), [s.category_change("food", D(-30))])
    trip, home = goals(sim)["trip"], goals(sim)["home"]
    assert (trip.compare_index, trip.monthly(trip.baseline), trip.monthly(trip.scenario)) == (0, D(6000), D("8400"))
    # The 2,400 reaches the home goal once the trip is funded (month 7, June 2027): 35,000 -> 37,400.
    assert (home.compare_index, home.monthly(home.baseline), home.monthly(home.scenario)) == (
        6,
        D(35000),
        D("37400.00"),
    )
    # The trip is funded within the horizon, so its last month is 0: that is not what the row shows.
    assert trip.baseline.monthly_after == D(0)
    # Rent +5,000 from April 2027 (month 5): the home goal's row is April's, 35,000 -> 30,000; the trip's is month 1.
    rent = s.simulate(priya(), [s.fixed_cost_change(category="rent", delta=D(5000), from_month=APRIL)])
    home = goals(rent)["home"]
    assert (home.compare_index, home.monthly(home.baseline), home.monthly(home.scenario)) == (
        4,
        D(35000),
        D("30000.00"),
    )
    trip = goals(rent)["trip"]
    assert (trip.compare_index, trip.monthly(trip.baseline), trip.monthly(trip.scenario)) == (0, D(6000), D(6000))
    # As core/decision/goals.py has it: 54,000 to go by March 2027, 4 whole months -> 13,500 needed a month.
    assert trip.required_monthly == D("13500")


# --- the planner ----------------------------------------------------------------------------------------------


def test_planner_finds_the_cheapest_cuts_for_the_home_goal() -> None:
    # Home: required ceil(12,00,000 / 37 months / 100) x 100 = 32,500 a month; Priya puts aside 35,000: on track.
    already = s.on_track(priya(), "home")
    assert (already.already_on_track, already.needed, already.cuts) == (True, D(0), ())
    # At 30,000 a month she needs 2,500 more. Cheapest: shopping 50% = 2,500 exactly (one category).
    short = priya(
        goals=(
            priya().goals[0],
            s.PlanGoal("home", "Home", "home", D(1500000), D(300000), D(30000), date(2029, 12, 31), "medium"),
        )
    )
    result = s.on_track(short, "home")
    assert (result.needed, result.possible) == (D("2500.00"), True)
    assert [(c.category, c.pct, c.saving) for c in result.cuts] == [("shopping", D(50), D("2500.00"))]
    assert result.simulation is not None
    home = goals(result.simulation)["home"]
    assert home.on_track(home.scenario) is True and home.scenario.contributions[0] == D("32500.00")
    assert home.scenario.completion is not None and home.scenario.completion <= date(2029, 12, 31)


def test_planner_respects_allowed_categories_and_caps() -> None:
    short = priya(
        goals=(s.PlanGoal("home", "Home", "home", D(1500000), D(300000), D(30000), date(2029, 12, 31), "medium"),)
    )
    # Only food (steps of 400, cap 50%) and groceries (steps of 350, cap 10%), 2,500 needed: food 35% = 2,800,
    # food 30% + groceries 5% = 2,750, food 25% + groceries 10% = 2,700 (the cheapest at or above 2,500).
    result = s.on_track(short, "home", ["food", "groceries"])
    assert [(c.category, c.pct) for c in result.cuts] == [("food", D(25)), ("groceries", D(10))]
    assert result.total_saving == D("2700.00")
    # Health and rent are never cut; asking only for them gives nothing to cut.
    none = s.on_track(short, "home", ["rent"])
    assert (none.possible, none.cuts, none.candidates) == (False, (), ())


def test_planner_reports_what_the_caps_allow_when_it_is_not_enough() -> None:
    result = s.on_track(priya(), "trip")
    # The trip needs ceil(54,000 / 4 months / 100) x 100 = 13,500 a month: 7,500 more. At their caps food (50%:
    # 4,000), shopping (50%: 2,500) and transport (15%: 450) give 6,950; groceries 10% = 700 beats transport.
    assert (result.needed, result.possible) == (D("7500.00"), False)
    assert sorted((c.category, c.pct) for c in result.cuts) == [
        ("food", D(50)),
        ("groceries", D(10)),
        ("shopping", D(50)),
    ]
    assert result.total_saving == D("7200.00")


def test_planner_needs_a_target_date() -> None:
    open_goal = priya(goals=(s.PlanGoal("g", "Someday", "custom", D(1000), D(0), D(10), None, "low"),))
    with pytest.raises(s.ScenarioError, match="target date"):
        s.on_track(open_goal, "g")
