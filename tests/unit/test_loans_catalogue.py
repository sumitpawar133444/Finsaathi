"""The lender catalogue (config/rules/lenders.yaml, core/loans/catalogue.py): real published rates with their pages
and dates, strict validation, and no room for commission (AGENTS rules 3, 7 and 8)."""

from __future__ import annotations

import copy
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from core.loans.catalogue import CATEGORIES, load_catalogue, parse_catalogue
from core.rules import RuleFileError, load_rule_file


def raw() -> dict[str, Any]:
    return copy.deepcopy(load_rule_file("lenders"))


def test_the_catalogue_loads_with_its_source_disclaimer_and_ranking() -> None:
    book = load_catalogue()
    assert book.source and book.last_verified == date(2026, 11, 15)
    assert book.ranking == "worst_case_total_cost"
    assert "earns nothing from these lenders" in book.disclaimer
    assert "does not rank by commission" in book.disclaimer
    assert set(book.default_tenure_months) == set(CATEGORIES)


def test_the_owner_asked_for_these_lenders() -> None:
    names = {lender.name for lender in load_catalogue().lenders}
    assert {
        "State Bank of India",
        "HDFC Bank",
        "ICICI Bank",
        "Axis Bank",
        "Kotak Mahindra Bank",
        "Bank of Baroda",
        "Punjab National Bank",
        "Bajaj Finance",
        "Tata Capital",
        "LIC Housing Finance",
    } <= names
    book = load_catalogue()
    assert {c for c in CATEGORIES if book.products(c)} == set(CATEGORIES), "every category has lenders"


def test_every_product_names_the_lenders_own_page_and_the_day_it_was_read() -> None:
    for lender in load_catalogue().lenders:
        domain = lender.website.removeprefix("https://").removeprefix("www.").split("/")[0]
        root = domain.split(".")[0]
        for product in lender.products:
            assert product.url.startswith("https://") and root in product.url, (lender.id, product.url)
            assert product.last_verified == date(2026, 11, 15)
            for other in product.also_from:
                assert root in other, (lender.id, other)


def test_no_aggregator_is_a_source() -> None:
    text = raw()
    urls = [p["url"] for lender in text["lenders"] for p in lender["products"]]
    urls += [u for lender in text["lenders"] for p in lender["products"] for u in p.get("also_from", [])]
    for banned in ("bankbazaar", "paisabazaar", "bankcreds", "financepaisa", "ratescan", "deal4loans", "ambak"):
        assert not [u for u in urls if banned in u], banned


@pytest.mark.parametrize("field", ["commission_pct", "payout", "margin", "referral_fee"])
def test_a_commission_field_cannot_be_added(field: str) -> None:
    data = raw()
    data["lenders"][0]["products"][0][field] = "1.5"
    with pytest.raises(RuleFileError, match="Extra inputs are not permitted"):
        parse_catalogue(data)
    data = raw()
    data["lenders"][0][field] = "1.5"
    with pytest.raises(RuleFileError, match="Extra inputs are not permitted"):
        parse_catalogue(data)


def test_fee_rules_are_validated() -> None:
    def with_fee(fee: dict[str, Any]) -> dict[str, Any]:
        data = raw()
        data["lenders"][0]["products"][0]["processing_fee"] = fee
        return data

    parse_catalogue(with_fee({"pct_min": "0", "pct_max": "2", "plus_gst": True}))
    parse_catalogue(with_fee({"flat_inr_min": 0, "flat_inr_max": 6500, "plus_gst": True}))
    bad: list[dict[str, Any]] = [
        {"pct_min": "0", "pct_max": "2", "flat_inr_max": 100, "plus_gst": True},
        {"pct_max": "2", "plus_gst": True},
        {"pct_min": "3", "pct_max": "2", "plus_gst": True},
        {"flat_inr_min": 0, "flat_inr_max": 10, "min_inr": 5, "plus_gst": True},
        {"plus_gst": True, "slabs": [{"up_to_inr": 100, "flat_inr_min": 1, "flat_inr_max": 1}]},
        {
            "plus_gst": True,
            "slabs": [
                {"up_to_inr": 200, "flat_inr_min": 1, "flat_inr_max": 1},
                {"up_to_inr": 100, "flat_inr_min": 1, "flat_inr_max": 1},
                {"flat_inr_min": 1, "flat_inr_max": 1},
            ],
        },
    ]
    for fee in bad:
        with pytest.raises(RuleFileError):
            parse_catalogue(with_fee(fee))


def test_inconsistent_products_are_refused() -> None:
    changes: list[dict[str, Any]] = [
        {"rate_min_pct": "16", "rate_max_pct": "15"},
        {"tenure_months_min": 90, "tenure_months_max": 84},
        {"amount_min": 6000000, "amount_max": 5000000},
        {"url": "http://sbi.bank.in/insecure"},
        {"rate_basis": "guessed"},
        {"category": "gold"},
    ]
    for change in changes:
        data = raw()
        data["lenders"][0]["products"][0].update(change)
        with pytest.raises(RuleFileError):
            parse_catalogue(data)
    data = raw()
    data["lenders"].append(copy.deepcopy(data["lenders"][0]))
    with pytest.raises(RuleFileError, match="unique"):
        parse_catalogue(data)
    data = raw()
    data["default_tenure_months"]["home"] = 600
    with pytest.raises(RuleFileError, match="tenure"):
        parse_catalogue(data)


def test_slabs_pick_the_band_for_the_loan_amount() -> None:
    lic = next(lender for lender in load_catalogue().lenders if lender.id == "lic_housing_finance")
    fee = lic.products[0].processing_fee
    assert fee.slab_for(Decimal(2_500_000)) is fee.slabs[0], "a slab includes its upper limit"
    picked = (fee.slab_for(Decimal(2_500_001)), fee.slab_for(Decimal(10**9)))
    assert [slab.flat_inr_max for slab in picked] == [5000, 50000]
