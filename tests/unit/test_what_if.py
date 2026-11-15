"""Cash-flow what-ifs (core/signals/what_if.py), ported from v1's forecast tests (services/api/test/copilot.test.ts):
the crunch before payday, every fix priced, the cheapest plan and the cheapest without a new loan."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from core.decision.loans import LenderQuote, compare
from core.signals.what_if import (
    BridgeQuote,
    DueDateFee,
    WhatIfError,
    WhatIfResult,
    forecast_rules,
    stream_id,
    what_if,
)
from tests.builders import account, daily_spend, finance, stream

TODAY = date(2026, 12, 2)


def setup(balance: str = "20000", savings: str = "30000") -> tuple:  # type: ignore[type-arg]
    main = account(balance)
    other = account(savings, name="savings")
    salary = stream(main, "CREDIT", "90000", 10, date(2026, 11, 10), category="salary")
    emi = stream(main, "DEBIT", "12000", 5, date(2026, 11, 5), category="emi", mode="NACH", counterparty="Test HFC")
    card = stream(main, "DEBIT", "13500", 6, date(2026, 11, 6), category="credit_card", counterparty="Test Card")
    sip = stream(
        main, "DEBIT", "4000", 4, date(2026, 11, 4), category="investment", mode="NACH", counterparty="Test MF"
    )
    data = finance([main, other], [salary, emi, card, sip], daily_spend(main, "100"))
    return data, {"salary": salary, "emi": emi, "card": card, "sip": sip}


def bridge_costing(cost: str | None) -> BridgeQuote:
    def quote(amount: Decimal) -> tuple[LenderQuote | None, str | None]:
        if cost is None:
            return None, "No personal loan in the lender catalogue fits this amount."
        real = next(q for q in compare("personal", amount, 6) if q.eligible)
        return replace(real, total_cost_max=Decimal(cost)), None

    return quote


def run(**kwargs: object) -> WhatIfResult:
    data, _ = setup(**{k: v for k, v in kwargs.items() if k in ("balance", "savings")})  # type: ignore[arg-type]
    rest = {k: v for k, v in kwargs.items() if k not in ("balance", "savings")}
    rest.setdefault("bridge", bridge_costing("300"))
    result = what_if(data, TODAY, **rest)  # type: ignore[arg-type]
    assert result is not None
    return result


def test_forecasts_the_pre_payday_crunch_day_by_day() -> None:
    result = run()
    assert len(result.days) == forecast_rules().horizon_days == 30
    assert (result.start, result.end, result.payday) == (date(2026, 12, 3), date(2027, 1, 1), date(2026, 12, 10))
    balances = {d.day.day: d.balance for d in result.days[:8]}
    # 20,000 less 100 a day; SIP on the 4th, EMI on the 5th, card bill on the 6th, salary on the 10th.
    assert balances == {3: 19900, 4: 15800, 5: 3700, 6: -9900, 7: -10000, 8: -10100, 9: -10200, 10: 79700}
    s = result.shortfall
    assert (s.first_day, s.first_amount) == (date(2026, 12, 6), Decimal("9900"))
    assert (s.lowest_day, s.lowest_balance, s.amount) == (date(2026, 12, 9), Decimal("-10200"), Decimal("10200"))
    assert result.baseline == s, "no what-if: the same as the plain forecast"


def test_prices_every_fix_and_ranks_them_by_cost() -> None:
    result = run()
    fixes = {fix.kind: fix for fix in result.fixes}
    assert set(fixes) == {"use_savings", "defer_bill", "bridge_loan", "card_minimum", "shift_emi"}
    # Spare savings: 30,000 in the other account minus the 25,000 kept aside.
    assert (fixes["use_savings"].cost, fixes["use_savings"].relief) == (Decimal(0), Decimal("5000"))
    assert (fixes["defer_bill"].cost, fixes["defer_bill"].relief) == (Decimal(0), Decimal("4000"))
    # Card minimum: 5% of 13,500 rounded up = 675 now; 12,825 carried a month at 3.5% = 448.875, so 449.
    card = fixes["card_minimum"]
    assert (card.data["minimum_due"], card.data["carried"], card.cost) == ("675", "12825", Decimal("449"))
    # No lender fee is known for moving the EMI: the cost is unknown, never assumed to be zero.
    assert fixes["shift_emi"].cost is None and "Ask Test HFC" in fixes["shift_emi"].detail
    assert [f.kind for f in result.fixes] == ["use_savings", "defer_bill", "bridge_loan", "card_minimum", "shift_emi"]


def test_cheapest_plan_and_the_cheapest_without_a_new_loan() -> None:
    result = run()
    assert result.cheapest is not None and result.cheapest_without_loan is not None
    assert result.cheapest.fix_ids == ("bridge_loan",) and result.cheapest.cost == Decimal("300")
    # Free fixes cover 9,000 of 10,200, so the cheapest plan without a loan pays the card minimum.
    no_loan = result.cheapest_without_loan
    assert [f.kind for f in no_loan.fixes] == ["card_minimum"] and no_loan.cost == Decimal("449")
    assert no_loan.cost > result.cheapest.cost and not no_loan.uses_loan
    assert no_loan.lowest_balance >= 0


def test_a_known_lender_fee_makes_moving_the_emi_a_priced_option() -> None:
    fee = DueDateFee(re.compile("Test HFC"), Decimal("200"), "https://example.invalid/charges", "2026-11-15")
    result = run(rules=replace(forecast_rules(), due_date_fees=(fee,)))
    shift = next(f for f in result.fixes if f.kind == "shift_emi")
    assert shift.cost == Decimal("200") and shift.data["fee_known"]
    assert result.cheapest is not None and result.cheapest.fix_ids == (shift.id,)


def test_a_late_salary_deepens_the_crunch() -> None:
    result = run(salary_delay_days=5)
    assert (result.usual_payday, result.payday) == (date(2026, 12, 10), date(2026, 12, 15))
    assert result.shortfall.amount == Decimal("10700")
    assert result.baseline.amount == Decimal("10200")


def test_skipping_a_bill_leaves_it_out() -> None:
    data, streams = setup()
    result = what_if(data, TODAY, skip=[stream_id(streams["sip"])], bridge=bridge_costing("300"))
    assert result is not None
    assert result.shortfall.amount == Decimal("6200")
    assert [s.category for s in result.skipped] == ["investment"]


def test_a_healthy_month_needs_no_fix() -> None:
    result = run(balance="100000")
    assert result.shortfall.amount == 0 and result.shortfall.first_day is None
    assert (result.fixes, result.cheapest, result.cheapest_without_loan) == ((), None, None)


def test_no_lender_for_the_amount_is_said_not_hidden() -> None:
    result = run(bridge=bridge_costing(None))
    assert "bridge_loan" not in {f.kind for f in result.fixes}
    assert [u.kind for u in result.unavailable] == ["bridge_loan"]


def test_bad_what_ifs_are_refused() -> None:
    data, _ = setup()
    with pytest.raises(WhatIfError, match="between 0 and 20"):
        what_if(data, TODAY, salary_delay_days=21)
    with pytest.raises(WhatIfError, match="Unknown recurring payment"):
        what_if(data, TODAY, skip=["not-a-stream"])


def test_a_balance_too_old_to_project_from_gives_nothing() -> None:
    data, _ = setup()
    assert what_if(data, date(2027, 2, 1)) is None
