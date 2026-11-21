"""C8 off-plan nudges: the pace maths, the thresholds, the nudge policy rules and the modelled goal effect."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest

from core.clock import IST
from core.config import REPO_ROOT
from core.decision import scenarios as engine
from core.rules import RuleFileError, load_rule_file
from core.signals import drift
from core.signals.drift import CategoryDrift, measure, parse_rules, parse_text, reasons

D = Decimal


def _rules(**changes: Any) -> drift.DriftRules:
    data = dict(load_rule_file("budget"))
    data["drift"] = {**data["drift"], **changes.pop("drift", {})}
    data["nudges"] = {**data["nudges"], **changes.pop("nudges", {})}
    return parse_rules(data)


def test_pace_and_projection_on_the_sixteenth_of_november() -> None:
    d = measure("shopping", D("5000"), D("3734"), date(2026, 11, 16))
    assert (d.day, d.days_in_month) == (16, 30)
    assert d.pace == D("2667.00"), "whole rupees"
    assert d.pace_pct == 140
    assert d.projected == D("7001.00")
    assert d.over == D("2001.00")
    assert reasons(d, None) == ["pace", "projected"]


def test_under_pace_is_not_off_plan_and_overspend_is_never_negative() -> None:
    d = measure("groceries", D("6500"), D("3750"), date(2026, 11, 16))
    assert d.pace_pct == 108
    assert d.over == D("531.00")
    assert reasons(d, None) == []
    low = measure("food", D("4000"), D("1000"), date(2026, 11, 20))
    assert low.over == D("0.00")


@pytest.mark.parametrize(
    ("spent", "day", "expected"),
    [
        (D("2185"), 7, []),  # before from_day: one early purchase says little
        (D("2185"), 8, ["pace", "projected"]),
        (D("499"), 20, []),  # below min_spent
        (D("1000"), 30, []),  # the month is over and under plan
    ],
)
def test_the_day_gate_and_the_minimum(spent: Decimal, day: int, expected: list[str]) -> None:
    assert reasons(measure("shopping", D("5000"), spent, date(2026, 11, day)), None) == expected


def test_projected_overspend_alone_is_enough() -> None:
    # 118% of pace, but the month ends 1,100 over: off plan by projection.
    d = measure("shopping", D("10000"), D("5900"), date(2026, 11, 15))
    assert d.pace_pct == 118 and d.over == D("1800.00")
    assert reasons(d, None) == ["projected"]


def test_a_goal_slip_counts_only_with_some_overspend() -> None:
    d = measure("food", D("4000"), D("2300"), date(2026, 11, 20))
    assert d.over == D("0.00")
    assert reasons(d, 3) == []
    small = measure("food", D("4000"), D("2900"), date(2026, 11, 20))  # 109%, 350 over
    assert reasons(small, None) == []
    assert reasons(small, 1) == ["goal_slip"]


def test_severity_bands() -> None:
    rules = drift.drift_rules()
    assert rules.severity_for(150, None) == "high"
    assert rules.severity_for(140, 1) == "medium"
    assert rules.severity_for(110, 2) == "high"
    assert rules.severity_for(None, None) == "low"


@pytest.mark.parametrize(
    ("clock", "quiet"),
    [("20:59", False), ("21:00", True), ("02:10", True), ("07:59", True), ("08:00", False), ("09:00", False)],
)
def test_quiet_hours_wrap_midnight(clock: str, quiet: bool) -> None:
    hour, minute = (int(part) for part in clock.split(":"))
    assert drift.drift_rules().quiet(datetime(2026, 11, 16, hour, minute, tzinfo=IST)) is quiet


def test_rules_are_checked() -> None:
    with pytest.raises(RuleFileError):
        _rules(drift={"pace_pct": 90})
    with pytest.raises(RuleFileError):
        _rules(nudges={"severity": [{"level": "high", "pace_pct": 150}]})
    with pytest.raises(RuleFileError):
        _rules(nudges={"option_cut_pct": 0})
    rules = _rules(nudges={"per_key_days": 3})
    assert rules.per_key_days == 3


def test_nudge_text_has_no_digits_and_every_language() -> None:
    data = dict(load_rule_file("nudges", REPO_ROOT / "config" / "coach"))
    texts = parse_text(data)
    assert set(texts["budget_drift"]["title"]) == {"en", "hi", "mr"}
    broken = {**data, "goal_slip": {**data["goal_slip"], "title": {"en": "Slips 1 month", "hi": "x", "mr": "y"}}}
    with pytest.raises(RuleFileError, match="digits"):
        parse_text(broken)


# --- the modelled goal effect and option ----------------------------------------------------------------------


def _inputs() -> engine.PlanInputs:
    """Priya on 16 Nov 2026: the Goa trip (medium) is last in order, so a shortfall comes out of it first."""
    return engine.PlanInputs(
        today=date(2026, 11, 16),
        income=D("110000"),
        fixed=(engine.FixedItem("rent", "Rent", "rent", D("25000")),),
        variable={"shopping": D("5000"), "food": D("4000"), "groceries": D("6500")},
        liquid=D("100000"),
        essential_categories=frozenset({"rent", "groceries"}),
        goals=(
            engine.PlanGoal(
                "goa", "Goa trip", "travel", D("60000"), D("21000"), D("10000"), date(2027, 3, 31), "medium"
            ),
            engine.PlanGoal("home", "Home", "home", D("1500000"), D("300000"), D("20000"), date(2029, 12, 31), "high"),
        ),
    )


def test_the_overspend_pushes_the_last_goal_back_a_month() -> None:
    effect = drift.goal_effect(_inputs(), D("2001"))
    assert effect is not None
    # 39,000 to go at 10,000 a month: four months; 7,999 the first month: five.
    assert (effect.goal_id, effect.delta_months) == ("goa", 1)
    assert (effect.baseline, effect.scenario) == (date(2027, 3, 16), date(2027, 4, 16))
    assert drift.goal_effect(_inputs(), D("900")) is None, "a small overspend moves no goal"
    assert drift.goal_effect(_inputs(), D("0")) is None


def test_the_option_cuts_within_the_cap_and_models_the_goal() -> None:
    inputs = _inputs()
    effect = drift.goal_effect(inputs, D("2001"))
    option = drift.option_for(inputs, "shopping", D("2001"), effect)
    assert option is not None
    assert (option.pct, option.saving, option.goal_delta_months) == (D("20"), D("1000.00"), 0)
    # The What if it opens holds this month's overspend (next month's one-off) and the cut, freed money to the trip.
    assert option.params() == {
        "scenarios": [
            {
                "type": "one_off",
                "amount": "2001.00",
                "month": "2026-12",
                "label": "This month's overspend",
                "direction": "expense",
            },
            {"type": "category_change", "category": "shopping", "pct": "-20"},
        ],
        "allocate_to": "goa",
    }
    groceries = drift.option_for(inputs, "groceries", D("531"), None)
    assert groceries is not None and groceries.pct == D("10"), "the planner's 10% cap for groceries"
    assert drift.option_for(inputs, "rent", D("1000"), None) is None, "rent is never cut"


def test_the_nudge_figures_are_the_what_ifs_own() -> None:
    inputs = _inputs()
    effect = drift.goal_effect(inputs, D("2001"))
    option = drift.option_for(inputs, "shopping", D("2001"), effect)
    assert effect is not None and option is not None
    params = option.params()
    # The overspend alone, as What if shows it with the cut removed: the trip one month later.
    alone = drift.what_if_of(inputs, {"scenarios": params["scenarios"][:1]})
    trip = next(c for c in alone.goals if c.goal.id == "goa")
    assert (trip.delta_months, trip.baseline.completion, trip.scenario.completion) == (
        effect.delta_months,
        effect.baseline,
        effect.scenario,
    )
    # Both, as the nudge's What if opens: back on plan, and the row's month-1 money 10,000 -> 8,999 (1,000 - 2,001).
    both = drift.what_if_of(inputs, params)
    trip = next(c for c in both.goals if c.goal.id == "goa")
    assert (trip.delta_months, trip.monthly(trip.baseline), trip.monthly(trip.scenario)) == (
        option.goal_delta_months,
        D("10000"),
        D("8999.00"),
    )
    # A cut alone (no overspend) would not move the trip, which is why the What if carries the overspend.
    cut = drift.what_if_of(inputs, {"scenarios": params["scenarios"][1:], "allocate_to": "goa"})
    assert next(c for c in cut.goals if c.goal.id == "goa").delta_months == 0


def test_the_option_text_says_what_its_what_if_shows() -> None:
    d = CategoryDrift("shopping", D("5000.00"), D("3734.00"), date(2026, 11, 16), 2)
    effect = drift.GoalEffect("goa", "Goa trip", date(2027, 3, 16), date(2027, 5, 16), 2)

    def body(after: int | None) -> str:
        option = drift.Option("shopping", D("20"), D("1000.00"), "goa", after)
        nudge = drift.Nudge("budget_drift", "budget_drift:shopping", d, d.over, ["pace"], effect, option, "medium")
        return drift.nudge_texts(nudge)["en"]["body"]

    assert body(0).endswith("Try 'Shopping \u221220%' in What if: it brings your Goa trip goal back on plan.")
    assert body(1).endswith("Try 'Shopping \u221220%' in What if: the slip comes down to 1 month.")
    assert body(2).endswith("Try 'Shopping \u221220%' in What if.")


def test_the_option_label_in_each_language() -> None:
    option = drift.Option("shopping", D("20"), D("1000"), None, None)
    assert drift.option_label(option, "en") == "Shopping \u221220%"
    assert drift.option_label(option, "hi") == "खरीदारी \u221220%"
    assert drift.option_label(option, "mr") == "खरेदी \u221220%"


def test_texts_are_filled_from_the_nudge() -> None:
    d = CategoryDrift("shopping", D("5000.00"), D("3734.00"), date(2026, 11, 16), 2)
    effect = drift.GoalEffect("goa", "Goa trip", date(2027, 3, 16), date(2027, 4, 16), 1)
    option = drift.Option("shopping", D("20"), D("1000.00"), "goa", 0)
    nudge = drift.Nudge("budget_drift", "budget_drift:shopping", d, d.over, ["pace"], effect, option, "medium")
    texts = drift.nudge_texts(nudge)
    assert texts["en"]["title"] == "Shopping is at 140% of its pace"
    assert texts["en"]["body"] == (
        "You've spent ₹3,734 on shopping by 16 Nov 2026. At your plan of ₹5,000 a month, about ₹2,667 would be "
        "normal by now. At this rate the month ends near ₹7,001, ₹2,001 over plan. If it ends that way, your Goa trip "
        "goal slips 1 month. Try 'Shopping \u221220%' in What if: it brings your Goa trip goal back on plan."
    )
    assert "खरीदारी" in texts["hi"]["title"] and "140%" in texts["hi"]["title"]
    assert "16 नोव्हेंबर 2026" in texts["mr"]["body"]
