"""C4 learned rules in the normaliser: the user's rules run before the global ones, and each match kind behaves."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from core.signals.normalise import UserRule, categorise, categorise_detailed, category_names, upi_handles

D = Decimal


def rule(kind: str, value: str, category: str = "dining", **extra: object) -> UserRule:
    return UserRule(id=uuid.uuid4(), match_kind=kind, match_value=value, category=category, **extra)  # type: ignore[arg-type]


def test_without_user_rules_nothing_changes() -> None:
    assert categorise("UPI/DR/1/SWIGGY/swiggy@icici/Food", "DEBIT") == ("food", "rules")
    assert categorise("BLR*FRESHMENU", "DEBIT") == ("other", "fallback")


def test_user_rules_come_before_the_global_rules() -> None:
    swiggy = rule("upi_handle", "swiggy@icici")
    found = categorise_detailed("UPI/DR/1/SWIGGY/swiggy@icici/Food", "DEBIT", user_rules=[swiggy])
    assert (found.category, found.source, found.rule_id) == ("dining", "learned", swiggy.id)
    assert categorise("UPI/DR/1/SWIGGY/swiggy@icici/Food", "DEBIT", user_rules=[swiggy]) == ("dining", "learned")


def test_the_first_matching_user_rule_wins() -> None:
    newer, older = rule("narration_contains", "FRESHMENU", "lunch"), rule("narration_contains", "FRESHMENU")
    assert categorise_detailed("BLR*FRESHMENU", "DEBIT", user_rules=[newer, older]).rule_id == newer.id


@pytest.mark.parametrize(
    ("learned", "narration", "matches"),
    [
        (rule("counterparty", "RAMESH KUMAR"), "UPI/DR/624512345678/RAMESH KUMAR/rent@oksbi/RENT", True),
        (rule("counterparty", "RAMESH KUMAR"), "UPI/DR/624512345678/RAMESH KUMARI/x@oksbi/RENT", False),
        (rule("narration_contains", "fresh menu"), "POS 1234 BLR FRESH MENU KORAMANGALA", True),
        (rule("narration_contains", "FRESH"), "POS 1234 BLR FRESHMENU", False),
        (rule("upi_handle", "freshmenu@ybl"), "UPI/DR/1/BLR FRESHMENU/FreshMenu@YBL/Lunch", True),
        (rule("upi_handle", "freshmenu@ybl"), "UPI/DR/1/BLR FRESHMENU/freshmenu@ybl2/Lunch", False),
    ],
)
def test_match_kinds(learned: UserRule, narration: str, matches: bool) -> None:
    assert learned.matches(narration, "DEBIT", D("100"), None) is matches


def test_type_and_amount_band_limit_a_rule() -> None:
    band = rule("upi_handle", "swiggy@icici", txn_type="DEBIT", amount_min=D("100"), amount_max=D("500"))
    narration = "UPI/DR/1/SWIGGY/swiggy@icici"
    assert band.matches(narration, "DEBIT", D("250"), None)
    assert not band.matches(narration, "CREDIT", D("250"), None), "a refund from the merchant is not dining"
    assert not band.matches(narration, "DEBIT", D("99.99"), None)
    assert not band.matches(narration, "DEBIT", D("500.01"), None)
    assert not band.matches(narration, "DEBIT", None, None)


def test_a_stated_counterparty_is_the_key() -> None:
    assert rule("counterparty", "acme corp").matches("NEFT 123", "CREDIT", D("1"), "Acme Corp")


def test_upi_handles_are_found_in_narrations() -> None:
    assert upi_handles("UPI-ZOMATO-zomato@hdfcbank-HDFC0000001-624500001111-FOOD") == ["zomato@hdfcbank"]
    assert upi_handles("NEFT-ACME TECHNOLOGIES PVT LTD-SALARY") == []


def test_category_names_include_the_fallback_once() -> None:
    names = category_names()
    assert names[-1] == "other" and len(names) == len(set(names))
    assert {"food", "rent", "salary", "groceries"} <= set(names)
