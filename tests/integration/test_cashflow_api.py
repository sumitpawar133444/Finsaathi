"""GET /cashflow: the 14-day projection behind the EMI alert, for the web dashboard (design system §9)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from core.clock import get_clock, parse_travel_target


def test_rahuls_cash_flow_dips_to_the_alerts_figure_on_the_emi_day(client: TestClient) -> None:
    get_clock().travel_to(parse_travel_target("2026-12-02T09:00"), freeze=True)
    rahul = {"X-Saathi-User": client.post("/dev/seed/rahul").json()["users"]["rahul"]}
    client.post("/dev/signals/run")
    [alert] = [a for a in client.get("/alerts", headers=rahul).json() if a["type"] == "emi_bounce"]

    body = client.get("/cashflow", headers=rahul).json()
    assert body["horizon_days"] == 14
    [account] = body["accounts"]
    assert account["account_label"] == "salary account"
    assert len(account["days"]) == 14
    [due] = [day for day in account["days"] if day["emis"]]
    assert due["date"] == alert["data"]["due_date"]
    assert due["balance"] == alert["data"]["projected_balance"] == "9800.00"
    assert due["emis"][0]["amount"] == alert["data"]["emi_amount"]
    [salary] = [credit for day in account["days"] for credit in day["credits"]]
    assert salary["category"] == "salary", "the salary lands inside the window"
    assert account["source"] == "core.signals.cashflow_forecast"
    assert all(fact["source"] and fact["observed_at"] for fact in account["facts"])


def test_without_a_consent_for_the_emi_predictor_there_is_nothing_to_project(client: TestClient) -> None:
    get_clock().travel_to(parse_travel_target("2026-12-02T09:00"), freeze=True)
    baba = {"X-Saathi-User": client.post("/dev/seed/rahul").json()["users"]["baba"]}
    assert client.get("/cashflow", headers=baba).json() == {"horizon_days": 14, "accounts": []}


def test_cash_flow_needs_a_signed_in_user(client: TestClient) -> None:
    assert client.get("/cashflow").status_code == 401
