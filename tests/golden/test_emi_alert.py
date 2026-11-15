"""Golden: the EMI-bounce alert on 2 Dec, ₹4,400 short for the 5 Dec home-loan EMI (spec §6.5, §12)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from core.clock import get_clock, parse_travel_target
from tests.golden.checks import assert_english, assert_rupees_traced


def test_the_emi_bounce_alert(client: TestClient) -> None:
    get_clock().travel_to(parse_travel_target("2026-12-02T09:00"), freeze=True)
    rahul = {"X-Saathi-User": client.post("/dev/seed/rahul").json()["users"]["rahul"]}
    client.post("/dev/signals/run")
    [alert] = [a for a in client.get("/alerts", headers=rahul).json() if a["type"] == "emi_bounce"]
    assert alert["title"] == "EMI on 5th may bounce \u2014 move ₹4,400 from savings?"
    data = alert["data"]
    assert (data["emi_amount"], data["projected_balance"], data["shortfall"]) == ("14200.00", "9800.00", "4400.00")
    assert (data["due_date"], data["lead_days"]) == ("2026-12-05", 3)
    suggestions = " ".join(s["text"] for s in data["suggestions"])
    text = f"{alert['title']} {alert['body']} {suggestions}"
    assert_rupees_traced(text, data["facts"])
    assert_english(text)
