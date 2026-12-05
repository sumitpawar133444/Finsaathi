"""Golden: the fixture scam at 1:12 AM on 26 Dec (spec §6.6, §12).

Detected by the fraud shield; Scam SOS blocks only where the bank's API confirms (Demo Savings Bank) and says
NOT blocked, with steps, where it cannot (Demo Salary Bank); the 1930 report and the bank dispute carry every
figure from evidence.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target
from core.fixtures.rahul_scenario import load_scenario
from core.recover.drafting import check_draft
from tests.golden.checks import assert_english, assert_rupees_traced

SCAM_REFS = ["SYNUPI2026122600101", "SYNUPI2026122600102", "SYNUPI2026122600103"]


@pytest.fixture
def rahul(client: TestClient) -> dict[str, str]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    get_clock().travel_to(parse_travel_target("2026-12-26T01:30"), freeze=True)
    return {"X-Saathi-User": users["rahul"]}


def sos(client: TestClient, rahul: dict[str, str], **body: Any) -> dict[str, Any]:
    response = client.post("/fraud/sos", headers=rahul, json=body)
    assert response.status_code == 201, response.text
    started: dict[str, Any] = response.json()
    if started.get("approval") is None:
        return started
    result: dict[str, Any] = SoftDevice(client, rahul).approve(started["approval"])["result"]
    return result


def test_nothing_is_suspicious_before_the_scam(client: TestClient, rahul: dict[str, str]) -> None:
    get_clock().travel_to(parse_travel_target("2026-12-26T01:00"), freeze=True)
    body = client.get("/fraud/suspicious", headers=rahul).json()
    assert body["payments"] == [] and body["collect_requests"] == []


def test_the_fixture_scam_is_flagged_with_reasons(client: TestClient, rahul: dict[str, str]) -> None:
    body = client.get("/fraud/suspicious", headers=rahul).json()
    assert [p["txn_ref"] for p in body["payments"]] == SCAM_REFS
    flags = {p["txn_ref"]: {f["code"] for f in p["flags"]} for p in body["payments"]}
    assert flags == {
        SCAM_REFS[0]: {"new_payee_large", "rapid_debits", "night_debit"},
        SCAM_REFS[1]: {"new_payee_large", "rapid_debits", "night_debit"},
        SCAM_REFS[2]: {"rapid_debits", "night_debit"},
    }
    assert body["flagged_total"] == "24997.00"
    assert body["baseline"]["percentile_amount"] == "8000.00"
    [request] = body["collect_requests"]
    assert (request["from_handle"], request["amount"]) == ("kyc-update-desk@synupi", "15000.00")


def test_the_signals_job_raises_fraud_alerts(client: TestClient, rahul: dict[str, str]) -> None:
    client.post("/dev/signals/run")
    alerts = [a for a in client.get("/alerts", headers=rahul).json() if a["type"] == "fraud"]
    titles = {a["title"] for a in alerts}
    assert titles == {
        "Possible fraud: 3 payments of ₹24,997 to lucky-prize-desk@synupi",
        "Don't approve: ₹15,000 request from kyc-update-desk@synupi",
    }
    for alert in alerts:
        assert alert["severity"] == "high"
        assert_rupees_traced(alert["title"] + " " + alert["body"], alert["data"]["facts"])


def test_scam_sos_is_honest_about_what_was_blocked(client: TestClient, rahul: dict[str, str]) -> None:
    body = sos(client, rahul)
    blocks = {b["masked_number"]: b for b in body["blocks"]}
    salary, savings = blocks["XXXXXXXX4521"], blocks["XXXXXXXX7710"]
    for outcome in salary["outcomes"]:
        assert outcome["state"] == "not_blocked"
        assert "NOT blocked" in outcome["text"]
        assert outcome["steps"] and "Demo Salary Bank" in outcome["steps"][0]
        assert outcome["reference"] is None
    for outcome in savings["outcomes"]:
        assert outcome["state"] == "blocked"
        assert outcome["reference"].startswith("SYN-BLK-")
        assert "confirmed by Demo Savings Bank" in outcome["text"]
    assert body["blocked_anything"] is True
    assert body["case"]["status"] == "steps_pending"
    titles = [event["title"] for event in body["case"]["timeline"]]
    assert "Not blocked: XXXXXXXX4521" in titles
    assert "UPI and debit card blocked on XXXXXXXX7710" in titles


def test_no_block_is_claimed_without_a_partner_reference(
    client: TestClient, rahul: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(load_scenario().later, "bank_controls", {"MOCK-FIP-SAVEBANK": [], "MOCK-FIP-DEMOBANK": []})
    body = sos(client, rahul)
    assert body["blocked_anything"] is False
    assert all(o["state"] == "not_blocked" for b in body["blocks"] for o in b["outcomes"])
    assert not any("blocked on" in e["title"] for e in body["case"]["timeline"])


def test_report_and_dispute_carry_only_evidenced_figures(client: TestClient, rahul: dict[str, str]) -> None:
    body = sos(client, rahul)
    facts = body["case"]["facts"]
    summary = body["report_summary"]
    assert "Bank account: Demo Salary Bank (synthetic), XXXXXXXX4521" in summary
    assert "1. ₹9,999 on 26 Dec 2026 at 1:12 AM to lucky-prize-desk@synupi (UPI ref SYNUPI2026122600101)" in summary
    assert "Total: ₹24,997" in summary
    assert "₹15,000 collect request from kyc-update-desk@synupi" in summary
    assert_rupees_traced(summary, facts)

    dispute = body["dispute"]
    assert dispute["text"].startswith("To the Grievance Officer, Demo Salary Bank (synthetic)")
    assert "In total ₹24,997 was taken." in dispute["text"]
    assert "(1930)" in dispute["text"]
    assert "[F" not in dispute["text"]
    assert_rupees_traced(dispute["text"], facts)
    assert_english(dispute["text"])
    assert {c["key"] for c in dispute["citations"]} >= {
        "payment_1",
        "payment_2",
        "payment_3",
        "total_reported",
        "helpline",
    }
    assert body["helpline"] == {
        "number": "1930",
        "name": "National Cyber Crime Helpline",
        "portal": "https://cybercrime.gov.in",
        "file_within_hours": 24,
    }


def test_the_draft_rejects_an_uncited_figure() -> None:
    facts = [{"n": 1, "key": "payment_1", "value": {"amount": "9999.00", "time_text": "1:12 AM", "at": "2026-12-26"}}]
    assert check_draft("₹9,999 on 26 Dec 2026 at 1:12 AM [F1].", facts) == []
    assert check_draft("₹19,999 was taken [F1].", facts)
    assert check_draft("₹9,999 was taken.", facts)


def test_reporting_a_subset_and_reading_it_back(client: TestClient, rahul: dict[str, str]) -> None:
    body = sos(client, rahul, txn_refs=SCAM_REFS[:2])
    assert "Total: ₹19,998" in body["report_summary"]
    again = client.get(f"/fraud/sos/{body['case']['id']}", headers=rahul).json()
    assert again["report_summary"] == body["report_summary"]
    unknown = client.post("/fraud/sos", headers=rahul, json={"txn_refs": ["NOT-A-REF"]})
    assert unknown.status_code == 422
