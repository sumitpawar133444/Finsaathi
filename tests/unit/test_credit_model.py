"""saathi-credit-v1 (core/decision/credit.py), with v1's credit tests ported (services/api/test/credit.test.ts) on v1's
synthetic reports (data/fixtures/credit_reports.json), and Rahul's synthetic report."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import pytest

from core.config import REPO_ROOT
from core.decision.credit import SCENARIOS, band_for, credit_rules, score_report, simulate
from integrations.bureau.mock import MockBureauProvider
from integrations.bureau.provider import BureauSubject, CreditReportData

V1_REPORTS = json.loads((REPO_ROOT / "data" / "fixtures" / "credit_reports.json").read_text(encoding="utf-8"))


def v1_report(customer: str) -> CreditReportData:
    raw: dict[str, Any] = V1_REPORTS["reports"][customer]
    accounts = [
        {
            "account_id": a["account_id"],
            "type": a["type"],
            "secured": a["secured"],
            "lender": a["lender"],
            "opened": a["opened"],
            "limit": a.get("limit_inr"),
            "sanctioned": a.get("sanctioned_inr"),
            "outstanding": a["outstanding_inr"],
            "status": a["status"],
        }
        for a in raw["accounts"]
    ]
    return CreditReportData.model_validate(
        {
            **{k: raw[k] for k in ("report_id", "as_of", "payment_history", "enquiries_6m", "new_accounts_6m")},
            "bureau": "v1 synthetic",
            "accounts": accounts,
        }
    )


RIYA = v1_report("demo-customer-03")


def test_scores_reports_transparently_on_the_300_900_scale() -> None:
    riya = score_report(RIYA)
    assert (riya.score, riya.label) == (733, "Good")
    factors = {f.id: f for f in riya.factors}
    assert factors["utilisation"].value == "34% of limit"
    assert {k: str(f.points) for k, f in factors.items()} == {
        "payment_history": "180.0",
        "utilisation": "110",
        "credit_age": "38.3",
        "credit_mix": "60",
        "new_credit": "45",
    }
    assert score_report(v1_report("demo-customer-02")).label == "Excellent"
    assert [band_for(s).label for s in (780, 720, 660, 600, 500)] == ["Excellent", "Good", "Fair", "Needs work", "Poor"]


def test_simulations_move_the_score_without_touching_the_report() -> None:
    before = score_report(RIYA).score
    assert score_report(simulate(RIYA, "pay_card_to_10")).score - before == 70
    assert score_report(simulate(RIYA, "miss_one_emi")).score - before == -60
    assert score_report(simulate(RIYA, "take_small_loan")).score < before
    assert len(RIYA.payment_history.late_payments) == 1, "original report unchanged"


def test_closing_the_oldest_card_keeps_its_age_but_loses_its_limit() -> None:
    report = v1_report("demo-customer-01")  # one card only
    after = simulate(report, "close_oldest_card")
    assert [a.status for a in after.accounts] == ["closed"]
    scored = {f.id: f for f in score_report(after).factors}
    assert scored["credit_age"].points == {f.id: f for f in score_report(report).factors}["credit_age"].points
    assert scored["utilisation"].value == "No cards"


def test_weights_are_config_and_add_up_to_the_scale() -> None:
    rules = credit_rules()
    assert rules.model == "saathi-credit-v1"
    assert rules.max_points == {
        "payment_history": 210,
        "utilisation": 180,
        "credit_age": 90,
        "credit_mix": 60,
        "new_credit": 60,
    }
    assert rules.scale_min + sum(rules.max_points.values()) == rules.scale_max
    assert "not" in rules.label.lower() and "bureau" in rules.label.lower()


def test_rahuls_synthetic_report() -> None:
    report = MockBureauProvider().fetch_report(BureauSubject(phone="+910000000101", name="Rahul"), purpose="test")
    assert report is not None and report.synthetic
    scored = score_report(report)
    assert (scored.score, scored.band) == (835, "excellent")
    assert scored.utilisation is not None and round(scored.utilisation, 4) == Decimal("0.1711")
    after = {scenario: score_report(simulate(report, scenario)).score for scenario in SCENARIOS}
    assert after == {"pay_card_to_10": 855, "take_small_loan": 810, "miss_one_emi": 775, "close_oldest_card": 835}


def test_the_mock_bureau_has_no_record_for_baba() -> None:
    assert MockBureauProvider().fetch_report(BureauSubject(phone="+910000000102", name="Baba"), purpose="t") is None


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_simulation_has_a_label(scenario: str) -> None:
    assert credit_rules().simulations[scenario]["label"]
