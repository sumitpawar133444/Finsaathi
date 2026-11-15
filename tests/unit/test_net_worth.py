"""Net worth (core/signals/net_worth.py), and the mock AA's holdings: served only for the FI types consented to."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from core.fixtures.rahul_scenario import load_scenario
from core.signals.net_worth import AssetLine, LiabilityLine, compute_net_worth
from integrations.aa.mock import fixture_fi_data
from tests.builders import evidence

RAHUL = "+910000000101"
DAY = date(2026, 12, 2)


def asset(asset_class: str, value: str, cost: str | None = None) -> AssetLine:
    return AssetLine(
        asset_class,
        f"{asset_class} holding",
        "Test FIP",
        "XX1",
        Decimal(value),
        Decimal(cost) if cost else None,
        DAY,
        evidence(asset_class),
    )


def test_totals_allocation_and_liquid_money() -> None:
    assets = [
        asset("savings", "50000"),
        asset("fixed_deposits", "100000", "95000"),
        asset("mutual_funds", "200000", "150000"),
        asset("stocks", "40000", "50000"),
        asset("gold", "10000", "9000"),
    ]
    owed = [LiabilityLine("home_loan", "Test HFC", "XX9", Decimal("300000"), Decimal("14000"), evidence("loan"))]
    result = compute_net_worth(assets, owed)
    assert (result.total_assets, result.total_liabilities, result.net_worth) == (
        Decimal("400000"),
        Decimal("300000"),
        Decimal("100000"),
    )
    assert result.liquid == Decimal("150000"), "bank accounts and fixed deposits"
    assert (result.market_value, result.market_invested, result.market_gain) == (
        Decimal("250000"),
        Decimal("209000"),
        Decimal("41000"),
    )
    assert [(c.id, str(c.share)) for c in result.classes] == [
        ("mutual_funds", "0.5000"),
        ("fixed_deposits", "0.2500"),
        ("savings", "0.1250"),
        ("stocks", "0.1000"),
        ("gold", "0.0250"),
    ]


def test_unknown_liabilities_leave_net_worth_unknown() -> None:
    result = compute_net_worth([asset("savings", "50000")], None)
    assert (result.total_liabilities, result.net_worth, result.liabilities) == (None, None, None)
    assert compute_net_worth([], []).net_worth == 0


def test_the_mock_serves_holdings_only_for_the_consented_fi_types() -> None:
    scenario = load_scenario()
    everything = ("DEPOSIT", "TERM_DEPOSIT", "MUTUAL_FUNDS", "EQUITIES")
    data = fixture_fi_data(scenario, RAHUL, everything, date(2026, 11, 2), DAY, ("SUMMARY",))
    kinds = sorted(fi.fi_type for fi in data)
    assert kinds == ["DEPOSIT", "DEPOSIT", "EQUITIES", "EQUITIES", "MUTUAL_FUNDS", "MUTUAL_FUNDS", "TERM_DEPOSIT"]
    assert all(fi.raw["synthetic"] for fi in data)
    # A SUMMARY-only consent gets balances, never transactions.
    assert all(fi.account is None or fi.account.transactions == () for fi in data)
    # PPF and EPF are in the fixture but no template asks for their (unverified) types, so they are never served.
    assert not [fi for fi in data if fi.holding is not None and fi.holding.asset_class == "retirement"]
    only_funds = fixture_fi_data(scenario, RAHUL, ("MUTUAL_FUNDS",), date(2026, 11, 2), DAY, ("SUMMARY",))
    assert {fi.holding.asset_class for fi in only_funds if fi.holding} == {"mutual_fund", "gold"}
    assert fixture_fi_data(scenario, "+910000000102", everything, date(2026, 11, 2), DAY) == [], "Baba has none"
