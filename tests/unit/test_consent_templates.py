from __future__ import annotations

from datetime import date, timedelta

import pytest

from core.consent.templates import UnknownTemplate, get_template, load_templates, months_before
from core.durations import parse_duration
from core.rules import RULES_DIR, load_rule_file


def test_every_rule_file_cites_a_source_and_verification_date() -> None:
    names = sorted(path.stem for path in RULES_DIR.glob("*.yaml"))
    assert {"aa_consents", "categories", "recurring"} <= set(names)
    for name in names:
        load_rule_file(name)  # raises if source or last_verified is missing


def test_templates_match_the_spec_table() -> None:
    templates = load_templates()
    assert set(templates) == {
        "cashflow_alerts",
        "emergency_once",
        "family_policy",
        "readiness_full",
        "affordability",
        "insights",
        "what_if",
        "net_worth",
    }
    expected = {
        "cashflow_alerts": (("DEPOSIT",), 12, "PERIODIC", timedelta(days=90)),
        "emergency_once": (("DEPOSIT", "INSURANCE_POLICIES"), 6, "ONETIME", timedelta(hours=72)),
        "family_policy": (("INSURANCE_POLICIES",), 1, "ONETIME", timedelta(hours=72)),
        "readiness_full": (("DEPOSIT", "INSURANCE_POLICIES", "MUTUAL_FUNDS"), 12, "ONETIME", timedelta(days=30)),
        "affordability": (("DEPOSIT",), 6, "ONETIME", timedelta(days=30)),
        "insights": (("DEPOSIT",), 6, "PERIODIC", timedelta(days=90)),
        "what_if": (("DEPOSIT",), 6, "ONETIME", timedelta(days=30)),
        "net_worth": (("DEPOSIT", "TERM_DEPOSIT", "MUTUAL_FUNDS", "EQUITIES"), 1, "PERIODIC", timedelta(days=90)),
    }
    for name, (fi_types, months, fetch, expiry) in expected.items():
        template = templates[name]
        assert (template.fi_types, template.data_range_months, template.fetch_type) == (fi_types, months, fetch)
        assert parse_duration(template.consent_validity) == expiry
        # Data is never kept longer than the consent that allowed fetching it.
        assert parse_duration(template.data_life) <= expiry


def test_purpose_codes_follow_the_rebit_list() -> None:
    assert get_template("cashflow_alerts").purpose_code == "104"  # monitor the accounts
    one_time = ("emergency_once", "family_policy", "readiness_full", "affordability", "what_if")
    assert {get_template(n).purpose_code for n in one_time} == {"105"}
    assert get_template("insights").purpose_code == "102"  # spending patterns and budgets
    assert get_template("net_worth").purpose_code == "101"  # wealth management


@pytest.mark.parametrize(
    ("template", "purpose"),
    [("insights", "spending_insights"), ("what_if", "cashflow_what_if"), ("net_worth", "net_worth")],
)
def test_each_m12_purpose_has_its_own_consent(template: str, purpose: str) -> None:
    # M12 adds purposes without stretching an existing consent (AGENTS rule 4, the M11 lesson).
    users = {name for name, spec in load_templates().items() if purpose in spec.used_by}
    assert users == {template}
    assert get_template(template).used_by == (purpose,)


def test_net_worth_reads_current_values_only() -> None:
    template = get_template("net_worth")
    assert template.consent_types == ("SUMMARY",)
    assert "INSURANCE_POLICIES" not in template.fi_types


def test_affordability_has_its_own_consent() -> None:
    # A consent given for another purpose is never stretched to cover "Can I afford it?" (AGENTS rule 4).
    users = {name for name, template in load_templates().items() if "affordability_check" in template.used_by}
    assert users == {"affordability"}
    template = get_template("affordability")
    assert template.used_by == ("affordability_check",)
    assert template.consent_types == ("SUMMARY", "TRANSACTIONS")
    assert get_template("cashflow_alerts").used_by == (
        "emi_bounce_predictor",
        "readiness_score",
        "bill_shock_alerts",
        "fraud_shield",
        "money_sos",
    )


def test_templates_never_ask_for_profile_data() -> None:
    # PROFILE carries address, PAN and other PII that no Saathi feature needs.
    assert all("PROFILE" not in template.consent_types for template in load_templates().values())


def test_build_request() -> None:
    request = get_template("emergency_once").build_request(date(2026, 12, 9), "saathi://back")
    assert (request.data_from, request.data_to) == (date(2026, 6, 9), date(2026, 12, 9))
    assert request.consent_validity_seconds == 72 * 3600
    assert request.redirect_url == "saathi://back"


def test_unknown_template() -> None:
    with pytest.raises(UnknownTemplate):
        get_template("everything_forever")


@pytest.mark.parametrize(
    ("day", "months", "expected"),
    [
        (date(2026, 12, 2), 12, date(2025, 12, 2)),
        (date(2026, 3, 31), 1, date(2026, 2, 28)),
        (date(2024, 3, 31), 1, date(2024, 2, 29)),
        (date(2026, 1, 15), 1, date(2025, 12, 15)),
    ],
)
def test_months_before(day: date, months: int, expected: date) -> None:
    assert months_before(day, months) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("P90D", timedelta(days=90)),
        ("PT72H", timedelta(hours=72)),
        ("P1W", timedelta(weeks=1)),
        ("P1DT12H", timedelta(days=1, hours=12)),
        ("PT30M", timedelta(minutes=30)),
    ],
)
def test_parse_duration(text: str, expected: timedelta) -> None:
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", ["P1M", "P1Y", "P", "PT", "90 days", "P1DT"])
def test_parse_duration_rejects_variable_or_malformed_units(text: str) -> None:
    with pytest.raises(ValueError):
        parse_duration(text)
