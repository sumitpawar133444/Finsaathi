"""The living profile's figures and history (core/signals/profile.py) and budget plans (core/decision/budget.py), C6."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal as D

import pytest

from core.decision import budget
from core.rules import RuleFileError, load_rule_file
from core.signals import profile as engine
from core.signals.context import AccountView, Evidence, Stream, TxnView, UserFinance

TODAY = date(2026, 12, 2)
SEEN = datetime(2026, 12, 2, 13, 30, tzinfo=UTC)
ACCOUNT = uuid.uuid4()


def evidence(ref: str) -> Evidence:
    return Evidence("aa:mock", ref, SEEN)


def stream(category: str, kind: str, amount: int, day: int, *, mode: str = "UPI", last: date | None = None) -> Stream:
    return Stream(
        uuid.uuid5(uuid.NAMESPACE_URL, category),
        ACCOUNT,
        kind,
        category,
        mode,
        D(amount),
        day,
        last or date(2026, 11, day),
        6,
        f"{category} payee",
        evidence(f"stream:{category}"),
    )


def finance() -> UserFinance:
    salary = stream("salary", "CREDIT", 90000, 7)
    rent = stream("rent", "DEBIT", 20000, 1)
    emi = stream("loan", "DEBIT", 10000, 5, mode="NACH")
    gym = stream("fitness", "DEBIT", 1500, 3, last=date(2026, 6, 3))  # stopped in June: not a fixed cost now
    card = stream("credit_card", "DEBIT", 24000, 18)
    txns = []
    for month in (9, 10, 11):
        for s, amount in ((salary, 90000), (rent, 20000), (emi, 10000), (card, 20000 + 2000 * (month - 9))):
            kind = s.type
            txns.append(
                TxnView(
                    ACCOUNT,
                    date(2026, month, s.day),
                    D(amount),
                    kind,
                    s.mode,
                    s.category,
                    True,
                    s.group_id,
                    s.counterparty,
                    evidence("txn"),
                )
            )
        txns += [
            TxnView(
                ACCOUNT, date(2026, month, 12), D(3000), "DEBIT", "UPI", "food", False, None, "Cafe", evidence("t")
            ),
            TxnView(
                ACCOUNT, date(2026, month, 14), D(4500), "DEBIT", "UPI", "groceries", False, None, "Mart", evidence("t")
            ),
            TxnView(
                ACCOUNT, date(2026, month, 15), D(5000), "DEBIT", "NEFT", "transfer", False, None, "Self", evidence("t")
            ),
            TxnView(
                ACCOUNT, date(2026, month, 20), D(250), "CREDIT", "INT", "interest", False, None, "Bank", evidence("t")
            ),
        ]
    # Outside the window (August and December) nothing counts.
    txns.append(TxnView(ACCOUNT, date(2026, 8, 12), D(99999), "DEBIT", "UPI", "food", False, None, "x", evidence("t")))
    txns.append(TxnView(ACCOUNT, date(2026, 12, 1), D(99999), "DEBIT", "UPI", "food", False, None, "x", evidence("t")))
    account = AccountView(ACCOUNT, "Demo Bank", "XXXX1111", D(60000), TODAY, evidence("balance"))
    return UserFinance((account,), tuple(txns), (salary, rent, emi, gym, card))


def test_profile_figures_hand_checked() -> None:
    figures = engine.compute_figures(finance(), TODAY)
    assert figures.window == (date(2026, 9, 1), date(2026, 11, 30))
    # Salary only: the interest credits are not income.
    assert (figures.average_income, figures.salary_total) == (D("90000.00"), D("90000.00"))
    assert figures.fixed_by_category == {"rent": D("20000.00"), "loan": D("10000.00")}
    assert [s.category for s in figures.emis] == ["loan"]
    # Card bills (20,000 + 22,000 + 24,000) / 3 = 22,000 stay variable; transfers are not spending.
    assert figures.variable_by_category == {
        "credit_card": D("22000.00"),
        "groceries": D("4500.00"),
        "food": D("3000.00"),
    }
    assert figures.variable_counts == {"credit_card": 3, "groceries": 3, "food": 3}
    assert figures.liquid == D("60000.00") and figures.has_data
    essential = engine.essential_spend(
        figures.fixed_by_category, figures.variable_by_category, engine.profile_rules().essential_categories
    )
    # rent 20,000 + groceries 4,500 (the "loan" category is not in the essential list; an "emi" one would be).
    assert essential == D("24500.00")
    assert engine.emergency_months(figures.liquid, essential) == D("2.45")
    assert engine.emergency_months(D(1), D(0)) is None
    target = engine.fund_target(essential, D(6))
    assert (target, engine.fund_gap(figures.liquid, target)) == (D("147000.00"), D("87000.00"))
    assert engine.free_cash(D(90000), D(30000), D(29500)) == D("30500.00")


def test_no_data_gives_empty_figures() -> None:
    figures = engine.compute_figures(UserFinance((), (), ()), TODAY)
    assert not figures.has_data and figures.average_income == D("0.00") and figures.fixed == ()


def snap(
    month: date, fixed: dict[str, int], variable: dict[str, int], income: int, months: str
) -> engine.SnapshotFigures:
    return engine.SnapshotFigures(
        month=month,
        taken_at=datetime(month.year, month.month, 2, tzinfo=UTC),
        income=D(income),
        fixed_by_category={k: D(v) for k, v in fixed.items()},
        variable_by_category={k: D(v) for k, v in variable.items()},
        emergency_fund_months=D(months),
        net_worth=None,
    )


def month_text(day: date, language: str) -> str:
    names = {"en": "September", "hi": "सितंबर", "mr": "सप्टेंबर"} if day.month == 9 else {"en": "October"}
    return f"{names.get(language, names['en'])} {day.year}"


def category_text(category: str, language: str) -> str:
    return {"rent": {"en": "rent", "hi": "किराया", "mr": "भाडे"}}.get(category, {}).get(language, category)


def test_history_says_what_changed_and_why() -> None:
    september = snap(date(2026, 9, 1), {"rent": 21000, "emi": 14200}, {"food": 4000}, 92000, "1.50")
    october = snap(date(2026, 10, 1), {"rent": 21000, "emi": 14200}, {"food": 4300}, 92000, "1.55")
    november = snap(date(2026, 11, 1), {"rent": 23400, "emi": 14200}, {"food": 4300}, 92000, "1.30")
    steps, since = engine.history_changes([november, september, october], month_text, category_text)
    # September -> October: food +300 is under the 500 threshold, the fund +0.05 under 0.1: nothing.
    # October -> November: rent +2,400 and the fund -0.25.
    assert [(c.figure, c.since, c.delta) for c in steps] == [
        ("fixed_costs", date(2026, 10, 1), D("2400.00")),
        ("emergency_fund_months", date(2026, 10, 1), D("-0.25")),
    ]
    fixed = since[0]
    assert fixed.texts["en"] == "Fixed costs up ₹2,400 since September 2026 (rent)"
    assert fixed.texts["hi"] == "सितंबर 2026 से तय खर्च ₹2,400 बढ़ा (किराया)"
    assert fixed.texts["mr"] == "सप्टेंबर 2026 पासून ठरलेले खर्च ₹2,400 ने वाढले (भाडे)"
    assert since[1].texts["en"] == "Emergency fund down 0.20 months since September 2026"
    assert engine.history_changes([september], month_text, category_text) == ([], [])


def test_the_last_snapshot_of_a_month_stands_for_it() -> None:
    early = snap(date(2026, 10, 1), {"rent": 21000}, {}, 92000, "1.5")
    late = engine.SnapshotFigures(date(2026, 10, 1), datetime(2026, 10, 20, tzinfo=UTC), D(95000), {}, {}, None, None)
    assert engine.monthly([late, early]) == [late]


def test_profile_rules_are_checked() -> None:
    rules = engine.profile_rules()
    assert (rules.average_months, rules.target_months_default, rules.keep_months) == (3, D(6), 24)
    with pytest.raises(RuleFileError):
        engine.parse_rules({**load_rule_file("profile"), "average_months": 0})
    data = load_rule_file("profile")
    with pytest.raises(RuleFileError, match="needs text"):
        engine.parse_rules({**data, "history": {**data["history"], "months_unit": {"en": "months"}}})


@pytest.mark.parametrize(
    ("average", "rounded"),
    [
        ("0", "0.00"),
        ("12", "100.00"),  # never below one step for real spending
        ("149", "100.00"),
        ("150", "200.00"),  # halves round up
        ("1350", "1400.00"),
        ("2000", "2000.00"),
        ("2001", "2000.00"),  # the 500 band
        ("3883", "4000.00"),
        ("5400", "5500.00"),
        ("20250", "20000.00"),  # the 1,000 band
        ("29333", "29000.00"),
        ("29500", "30000.00"),
    ],
)
def test_budget_defaults_round_by_band(average: str, rounded: str) -> None:
    assert budget.round_amount(D(average)) == D(rounded)


def test_default_plan_and_check() -> None:
    plan = budget.default_plan({"food": D("3883"), "groceries": D("5400"), "none": D(0)})
    assert plan == {"food": D("4000.00"), "groceries": D("5500.00")}
    fits = budget.check_plan(D(92000), D(46698), plan, D(23000))
    assert (fits.plan, fits.left_over, fits.fits) == (D("9500.00"), D("12802.00"), True)
    over = budget.check_plan(D(92000), D(46698), {**plan, "credit_card": D(29000)}, D(23000))
    assert (over.left_over, over.fits) == (D("-16198.00"), False)


def test_budget_rules_are_checked() -> None:
    data = load_rule_file("budget")
    with pytest.raises(RuleFileError, match="open-ended"):
        budget.parse_rules({**data, "rounding": [{"up_to": 100, "step": 10}]})
    with pytest.raises(RuleFileError, match="positive"):
        budget.parse_rules({**data, "max_amount": 0})
