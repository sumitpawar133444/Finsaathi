"""Loan maths and the honest comparison (core/decision/loans.py): EMI, interest, fees with GST, APR, and a ranking
that only ever sees cost (AGENTS rules 1 and 3)."""

from __future__ import annotations

import copy
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from core.decision.loans import (
    RankMetrics,
    apr,
    best_eligible,
    compare,
    emi,
    fee_range,
    processing_fee,
    rank,
    total_cost,
    total_interest,
    with_gst,
)
from core.loans.catalogue import Category, FeeSlab, ProcessingFee, load_catalogue, parse_catalogue
from core.rules import load_rule_file

D = Decimal


def test_emi_matches_v1_calculate_emi() -> None:
    # services/api/test/decision.test.ts
    assert emi(D(15000), D(14), 3) == D(5117)
    assert emi(D(80000), D(18), 12) == D(7334)
    assert emi(D(12000), D(0), 12) == D(1000)
    assert emi(D(0), D(10), 12) == D(0) and emi(D(1000), D(10), 0) == D(0)


def test_total_interest_and_cost() -> None:
    assert total_interest(D(15000), D(14), 3) == D(351)
    assert total_interest(D(80000), D(18), 12) == D(8008)
    assert total_interest(D(12000), D(0), 12) == D(0)
    assert total_cost(D(8008), D(1600)) == D(9608)


def test_percentage_fees_are_floored_and_capped() -> None:
    rule = FeeSlab(pct_min=D("0.5"), pct_max=D("1.5"), min_inr=D(1000), max_inr=D(15000))
    assert processing_fee(D(100000), rule, worst=False) == D(1000), "0.5% = 500, floored to the minimum"
    assert processing_fee(D(100000), rule, worst=True) == D(1500)
    assert processing_fee(D(5000000), rule, worst=True) == D(15000), "capped"
    up_to = FeeSlab(pct_min=D(0), pct_max=D("2.5"))
    assert (processing_fee(D(200000), up_to, worst=False), processing_fee(D(200000), up_to, worst=True)) == (
        D(0),
        D(5000),
    )


def test_flat_fees_slabs_and_gst() -> None:
    flat = ProcessingFee(plus_gst=True, slabs=(FeeSlab(flat_inr_min=D(0), flat_inr_max=D(6500)),))
    assert fee_range(D(500000), flat, D(18)) == (D(0), D(7670)), "6,500 + 18% GST"
    slabs = ProcessingFee(
        plus_gst=False,
        slabs=(
            FeeSlab(up_to_inr=D(1000000), flat_inr_min=D(1500), flat_inr_max=D(1500)),
            FeeSlab(flat_inr_min=D(2000), flat_inr_max=D(2000)),
        ),
    )
    assert fee_range(D(1000000), slabs, D(18)) == (D(1500), D(1500)), "inclusive upper limit, no GST"
    assert fee_range(D(1000001), slabs, D(18)) == (D(2000), D(2000))
    assert with_gst(D(1250), D(18)) == D(1475)


def test_apr_matches_the_rate_without_fees_and_rises_with_them() -> None:
    monthly = emi(D(100000), D(12), 12)
    assert abs(apr(D(100000), D(0), monthly, 12) - D(12)) <= D("0.02")
    with_fee = apr(D(100000), D(2000), monthly, 12)
    assert D("15.5") < with_fee < D("16.5"), with_fee
    assert apr(D(100000), D(100000), monthly, 12) == D(0), "nothing reaches the borrower"
    assert apr(D(12000), D(0), D(1000), 12) == D(0), "interest-free"


# --- ranking: cost only -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("field", ["commission", "commission_pct", "payout", "margin"])
def test_the_ranking_refuses_anything_but_cost(field: str) -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RankMetrics(eligible=True, worst_case_total_cost=D(10), best_case_total_cost=D(5), name="x", **{field: D(9)})


def test_rank_orders_by_worst_case_then_best_case_then_name() -> None:
    def m(worst: int | None, best: int, name: str, eligible: bool = True) -> RankMetrics:
        return RankMetrics(
            eligible=eligible,
            worst_case_total_cost=None if worst is None else D(worst),
            best_case_total_cost=D(best),
            name=name,
        )

    entries = [
        ("teaser", m(300, 10, "Teaser Bank")),  # cheapest "from" rate, most expensive worst case
        ("steady_b", m(200, 150, "B Bank")),
        ("steady_a", m(200, 150, "A Bank")),
        ("cheaper_best", m(200, 120, "Z Bank")),
        ("unknown_max", m(None, 1, "Unknown Max")),
        ("cannot_lend", m(1, 1, "Cheapest But Ineligible", eligible=False)),
    ]
    assert rank(entries) == ["cheaper_best", "steady_a", "steady_b", "teaser", "unknown_max", "cannot_lend"]


def test_compare_ranks_every_car_loan_by_worst_case_total_cost() -> None:
    quotes = compare("car", D(640000), 60)
    assert [q.rank for q in quotes] == list(range(1, len(quotes) + 1))
    eligible = [q for q in quotes if q.eligible]
    known = [q for q in eligible if q.total_cost_max is not None]
    assert [q.total_cost_max for q in known] == sorted(q.total_cost_max for q in known if q.total_cost_max)
    assert eligible[: len(known)] == known, "unknown worst cases come after known ones"
    assert quotes[: len(eligible)] == eligible, "products that can't lend come last"
    for q in quotes:
        assert q.url.startswith("https://") and q.last_verified
        assert q.total_cost_min == q.interest_min + q.fee_min
        if q.rate_max is not None:
            assert q.emi_max is not None and q.emi_max >= q.emi_min
            assert q.total_cost_max == (q.interest_max or 0) + q.fee_max
            assert q.apr_max is not None and q.apr_max >= q.rate_max
    sbi = next(q for q in quotes if q.lender_id == "sbi")
    assert (sbi.emi_min, sbi.emi_max) == (emi(D(640000), D("8.55"), 60), emi(D(640000), D("9.50"), 60))
    assert (sbi.fee_min, sbi.fee_max) == (D(1180), D(1475)), "Rs 1,000-1,250 slab plus 18% GST"


def test_compare_explains_why_a_product_cannot_lend() -> None:
    quotes = compare("two_wheeler", D(400000), 36)
    sbi = next(q for q in quotes if q.lender_id == "sbi")
    assert (sbi.eligible, sbi.ineligible_reason) == (False, "Above this lender's largest loan of ₹3,00,000.")
    short = next(q for q in compare("car", D(500000), 24) if q.product == "New Car Loan (over 36 months)")
    assert short.ineligible_reason == "This loan runs for 37 to 84 months."
    small = next(q for q in compare("personal", D(20000), 24) if q.lender_id == "hdfc_bank")
    assert small.ineligible_reason == "Below this lender's smallest loan of ₹25,000."


def test_best_eligible_prefers_a_known_worst_case() -> None:
    quotes = compare("car", D(640000), 60)
    best = best_eligible(quotes)
    assert best is not None and best.rate_max is not None and best.rank == 1
    assert best_eligible([q for q in quotes if not q.eligible]) is None


def test_a_cheap_teaser_rate_does_not_win() -> None:
    data: dict[str, Any] = copy.deepcopy(load_rule_file("lenders"))
    template = data["lenders"][0]
    teaser = copy.deepcopy(template)
    teaser.update(id="teaser", name="Teaser Finance")
    teaser["products"] = [
        {**template["products"][0], "rate_min_pct": "1.00", "rate_max_pct": "40.00", "name": "Teaser Loan"}
    ]
    steady = copy.deepcopy(template)
    steady.update(id="steady", name="Steady Bank")
    steady["products"] = [
        {**template["products"][0], "rate_min_pct": "11.00", "rate_max_pct": "12.00", "name": "Steady Loan"}
    ]
    data["lenders"] = [teaser, steady]
    quotes = compare("personal", D(300000), 24, parse_catalogue(data))
    assert [q.lender_id for q in quotes] == ["steady", "teaser"]
    assert quotes[1].emi_min < quotes[0].emi_min, "the teaser looks cheaper at its 'from' rate"


def test_the_real_catalogue_quotes_every_category() -> None:
    book = load_catalogue()
    amounts: dict[Category, int] = {"personal": 300000, "car": 800000, "two_wheeler": 120000, "home": 4000000}
    for category, amount in amounts.items():
        quotes = compare(category, D(amount), book.default_tenure_months[category])
        assert any(q.eligible for q in quotes), category
