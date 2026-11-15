"""The signals job end to end on the seeded Rahul scenario: exact fixture numbers through the API."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.gateway.audit import verify_audit_chain
from db.models import Alert, FamilyScope, ReadinessScore


def travel(client: TestClient, when: str) -> None:
    get_clock().travel_to(parse_travel_target(when), freeze=True)


def run(client: TestClient) -> dict[str, Any]:
    response = client.post("/dev/signals/run")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def alerts(client: TestClient, who: dict[str, str], *statuses: str) -> list[dict[str, Any]]:
    params = [("status", status) for status in statuses]
    response = client.get("/alerts", headers=who, params=params)
    assert response.status_code == 200, response.text
    found: list[dict[str, Any]] = response.json()
    return found


def by_type(items: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [item for item in items if item["type"] == kind]


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    travel(client, "2026-12-02T19:30")  # evening of the 2nd, after the day's transactions
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def test_emi_alert_on_the_2nd_is_exactly_4400_short(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    summary = run(client)
    assert summary["users"] == 2
    [emi] = by_type(alerts(client, people["rahul"]), "emi_bounce")
    assert emi["title"] == "EMI on 5th may bounce — move ₹4,400 from savings?"
    assert emi["severity"] == "high"
    data = emi["data"]
    assert (data["due_date"], data["lead_days"]) == ("2026-12-05", 3)
    assert (data["emi_amount"], data["projected_balance"], data["shortfall"]) == ("14200.00", "9800.00", "4400.00")
    assert data["suggestions"][0] == {
        "kind": "move_funds",
        "text": "Move ₹4,400 from savings",
        "amount": "4400.00",
        "from": "savings",
    }
    facts = {fact["key"]: fact for fact in data["facts"]}
    assert facts["starting_balance"]["value"] == "11000.00"
    assert facts["starting_balance"]["source"] == "aa:mock"
    assert facts["starting_balance"]["source_ref"].startswith("fi_snapshot:")
    assert facts["emi_amount"]["source_ref"].endswith("#SYN-HOME_LOAN_EMI-20261105")
    assert facts["daily_spend"]["value"] == "400.00"
    assert facts["salary_usual_day"]["value"] == 7
    # Baba has no bank data, so no EMI alert for him.
    assert by_type(alerts(client, people["baba"]), "emi_bounce") == []


def test_readiness_is_62_with_the_two_fixes(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    body = client.get("/readiness", headers=people["rahul"]).json()
    assert body["score"] == 62
    assert [fix["text"] for fix in body["fixes"]] == ["add a health top-up", "build 1 more month of emergency fund"]
    components = body["components"]
    assert components["total"] == "62.47"
    assert {
        key: components[key]["points"]
        for key in ("emergency_fund", "health_cover", "debt_load", "family_preparedness", "protection_hygiene")
    } == {
        "emergency_fund": "7.47",
        "health_cover": "18.00",
        "debt_load": "20.00",
        "family_preparedness": "7.00",
        "protection_hygiene": "10.00",
    }
    assert components["emergency_fund"]["measure"]["monthly_essential_spend"] == "47499.00"
    assert components["health_cover"]["measure"]["effective_cover"] == "180000.00"
    # GET reuses the stored score; recompute adds a new row.
    assert client.get("/readiness", headers=people["rahul"]).json()["computed_at"] == body["computed_at"]
    client.post("/readiness/recompute", headers=people["rahul"])
    assert len(session.execute(select(ReadinessScore)).scalars().all()) == 2


def test_readiness_without_the_family_circle(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reseeded = client.post("/dev/seed/rahul", params={"family_circle": "false"}).json()
    rahul = {"X-Saathi-User": reseeded["users"]["rahul"]}
    body = client.post("/readiness/recompute", headers=rahul).json()
    # No circle: Baba's policy is not Rahul's to see (health 0) and the circle points are lost.
    assert body["components"]["health_cover"]["points"] == "0.00"
    assert body["components"]["family_preparedness"]["points"] == "3.00"


def test_coverage_gap_alert_for_rahul_and_for_baba(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    run(client)
    [rahuls] = by_type(alerts(client, people["rahul"]), "coverage_gap")
    assert rahuls["title"] == "Baba's policy: room-rent cap — consider a top-up"
    [flag] = rahuls["data"]["flags"]
    assert (flag["code"], flag["clause_ref"]) == ("room_rent_cap", "4.2")
    assert "1% of the sum insured" in flag["clause_text"]
    [babas] = by_type(alerts(client, people["baba"]), "coverage_gap")
    assert babas["title"] == "Your policy: room-rent cap — consider a top-up"


def test_revoking_view_policy_hides_babas_policy_from_rahul(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    run(client)
    session.execute(update(FamilyScope).where(FamilyScope.scope == "view_policy").values(expires_at=get_clock().now()))
    session.commit()
    travel(client, "2026-12-02T20:30")
    run(client)
    assert by_type(alerts(client, people["rahul"]), "coverage_gap") == []
    assert len(by_type(alerts(client, people["baba"]), "coverage_gap")) == 1


def test_reruns_update_instead_of_duplicating(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    first = run(client)
    second = run(client)
    # EMI, Rahul's and Baba's room-rent cap, and the November card bill shock (§6.7).
    assert first["alerts_created"] == 4 and second["alerts_created"] == 0
    assert second["alerts_updated"] == 4
    assert len(session.execute(select(Alert)).scalars().all()) == 4
    assert verify_audit_chain(session).ok


def test_dismissed_alerts_stay_dismissed(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    run(client)
    [emi] = by_type(alerts(client, people["rahul"]), "emi_bounce")
    assert client.post(f"/alerts/{emi['id']}/dismiss", headers=people["rahul"]).json()["status"] == "dismissed"
    run(client)
    assert by_type(alerts(client, people["rahul"]), "emi_bounce") == []
    assert len(by_type(alerts(client, people["rahul"], "dismissed"), "emi_bounce")) == 1
    assert client.post(f"/alerts/{emi['id']}/act", headers=people["baba"]).status_code == 404


def test_lead_time_rule(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    run(client)
    travel(client, "2026-12-03T09:00")  # 2 days' notice: an existing alert stays
    run(client)
    assert len(by_type(alerts(client, people["rahul"]), "emi_bounce")) == 1
    travel(client, "2026-12-06T09:00")  # the due date has passed: the alert goes
    run(client)
    assert by_type(alerts(client, people["rahul"]), "emi_bounce") == []


def test_too_late_to_raise_a_new_alert(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    travel(client, "2026-12-04T09:00")  # first run with only 1 day's notice
    run(client)
    assert by_type(alerts(client, people["rahul"]), "emi_bounce") == []


def test_revoked_consent_means_no_cash_flow_alerts(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    run(client)
    consents = client.get("/aa/consents", headers=people["rahul"]).json()
    consent = next(item for item in consents if item["template"] == "cashflow_alerts")
    client.post(f"/aa/consents/{consent['id']}/revoke", headers=people["rahul"])
    run(client)
    assert by_type(alerts(client, people["rahul"]), "emi_bounce") == []
    readiness = client.post("/readiness/recompute", headers=people["rahul"]).json()
    assert readiness["components"]["emergency_fund"]["points"] == "0.00"
    assert readiness["components"]["protection_hygiene"]["measure"]["active_alert_consent"] is False


def test_renewal_reminders_and_grace(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    travel(client, "2027-03-08T09:00")  # 7 days before Baba's renewal on 15 Mar 2027
    run(client)
    [reminder] = by_type(alerts(client, people["rahul"]), "renewal")
    assert reminder["title"] == "Baba's health policy renews in 7 days"
    assert reminder["data"]["stage"] == "reminder" and reminder["data"]["bucket"] == 7
    travel(client, "2027-03-20T09:00")
    run(client)
    [grace] = by_type(alerts(client, people["baba"]), "renewal")
    assert grace["title"] == "Your health policy is in its grace period"
    assert grace["data"]["grace_ends"] == "2027-04-14"


def test_alerts_need_a_user(client: TestClient) -> None:
    assert client.get("/alerts").status_code == 401
