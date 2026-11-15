from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from core.decision.loans import emi, loan_cost
from core.decision.money_sos import affordability, gap, pay_now, pay_now_unlinked, sos_rules
from core.decision.options import Guardrail, OptionDraft, OptionMetrics, score_options
from core.money import format_short


def test_emi_matches_the_reducing_balance_formula() -> None:
    assert emi(Decimal("30000"), Decimal("14"), 3) == Decimal("10234")
    assert emi(Decimal("160000"), Decimal("16"), 12) == Decimal("14517")
    assert emi(Decimal("12000"), Decimal("0"), 12) == Decimal("1000")
    assert emi(Decimal("0"), Decimal("14"), 3) == Decimal("0")


def test_loan_cost_adds_interest_and_fee() -> None:
    gap_plan = loan_cost(Decimal("30000"), Decimal("14"), 3, Decimal("1"))
    assert (gap_plan.total_interest, gap_plan.processing_fee, gap_plan.extra_cost) == (
        Decimal("702"),
        Decimal("300"),
        Decimal("1002"),
    )
    full = loan_cost(Decimal("160000"), Decimal("16"), 12, Decimal("2"))
    assert full.extra_cost == Decimal("17404")


@pytest.mark.parametrize(
    ("liquid", "obligations", "cap", "expected", "capped"),
    [
        ("71000", "40498", "20000", "20000", True),  # the Rahul fixture
        ("71000", "40498", None, "25502", False),
        ("40000", "40498", "20000", "0", False),  # never negative
        ("60000", "40000", "20000", "15000", False),
    ],  # below the cap
)
def test_pay_now(liquid: str, obligations: str, cap: str | None, expected: str, capped: bool) -> None:
    result = pay_now(Decimal(liquid), Decimal(obligations), Decimal("5000"), Decimal(cap) if cap else None)
    assert (result.amount, result.capped_by_preference) == (Decimal(expected), capped)


def test_pay_now_without_a_linked_account_is_zero_and_says_why() -> None:
    unlinked = pay_now_unlinked()
    assert (unlinked.amount, unlinked.uncapped, unlinked.capped_by_preference) == (Decimal(0), Decimal(0), False)
    assert "no bank account is linked" in unlinked.formula
    assert gap(Decimal("160000"), Decimal("110000"), unlinked.amount) == Decimal("50000")


def test_gap() -> None:
    assert gap(Decimal("160000"), Decimal("110000"), Decimal("20000")) == Decimal("30000")
    assert gap(Decimal("100000"), Decimal("110000"), Decimal("20000")) == Decimal("0")


def test_affordability_uses_the_configured_cap() -> None:
    cap = sos_rules().affordability_cap
    assert cap == Decimal("0.5")
    fits = affordability(Decimal("10234"), Decimal("92000"), Decimal("14200"), cap)
    assert (fits.affordable, fits.max_new_emi) == (True, Decimal("31800.0"))
    assert not affordability(Decimal("31801"), Decimal("92000"), Decimal("14200"), cap).affordable


def metrics(cost: str, risk: str = "low", days: int = 0, steps: int = 1) -> OptionMetrics:
    return OptionMetrics.model_validate(
        {"extra_cost": Decimal(cost), "risk": risk, "time_to_funds_days": days, "effort_steps": steps}
    )


def test_scoring_matches_v1_weights() -> None:
    plan = OptionDraft("plan", "Plan", "", metrics("1002", "low", 0, 3))
    loan = OptionDraft("loan", "Loan", "", metrics("17404", "medium", 1, 2))
    first, second = score_options([loan, plan])
    assert (first.draft.key, first.recommended, first.total) == ("plan", True, Decimal("91.2"))
    assert (second.draft.key, second.recommended, second.total) == ("loan", False, Decimal("46.5"))


def test_infeasible_options_are_never_recommended() -> None:
    blocked = OptionDraft("free", "Free", "", metrics("0"), (Guardrail("x", False, "blocked"),))
    advisory = OptionDraft("warned", "Warned", "", metrics("500"), (Guardrail("y", False, "note", blocking=False),))
    ranked = score_options([blocked, advisory])
    assert [(o.draft.key, o.feasible, o.recommended) for o in ranked] == [
        ("warned", True, True),
        ("free", False, False),
    ]
    assert not any(o.recommended for o in score_options([blocked]))


@pytest.mark.parametrize("field", ["commission", "payout", "margin", "partner_incentive"])
def test_commission_can_never_reach_the_scorer(field: str) -> None:
    # AGENTS rule 3: the scorer's only input model refuses anything beyond cost, risk, time and effort.
    with pytest.raises(ValidationError):
        OptionMetrics.model_validate(
            {"extra_cost": "0", "risk": "low", "time_to_funds_days": 0, "effort_steps": 1, field: "5000"}
        )
    assert set(OptionMetrics.model_fields) == {"extra_cost", "risk", "time_to_funds_days", "effort_steps"}


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        (30000, "₹30K"),
        (130000, "₹1.3 lakh"),
        (160000, "₹1.6 lakh"),
        (100000, "₹1 lakh"),
        (25000000, "₹2.5 crore"),
        (750, "₹750"),
    ],
)
def test_format_short(amount: int, text: str) -> None:
    assert format_short(amount) == text
