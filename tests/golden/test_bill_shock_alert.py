"""Golden: the November Diwali card bill as a bill-shock alert on 2 Dec (spec §6.7, §12)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from core.clock import get_clock, parse_travel_target
from tests.golden.checks import assert_english, assert_rupees_traced


def test_the_card_bill_shock_alert(client: TestClient) -> None:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    rahul = {"X-Saathi-User": client.post("/dev/seed/rahul").json()["users"]["rahul"]}
    client.post("/dev/signals/run")
    [alert] = [a for a in client.get("/alerts", headers=rahul).json() if a["type"] == "bill_shock"]
    assert alert["title"] == "Credit card bill of ₹38,000 is 1.6\u00d7 your usual ₹24,000"
    assert alert["body"] == (
        "You paid ₹38,000 to Demo Card Services (synthetic) on 18 Nov 2026, ₹14,000 more than the usual ₹24,000 "
        "(the median of your last 3 bills)."
    )
    data = alert["data"]
    assert (data["latest"], data["usual"], data["extra"], data["ratio"]) == ("38000.00", "24000.00", "14000.00", "1.58")
    suggestions = " ".join(s["text"] for s in data["suggestions"])
    assert "split payment" in suggestions and "autopay" in suggestions
    text = f"{alert['title']} {alert['body']} {suggestions}"
    assert_rupees_traced(text, data["facts"])
    assert_english(text.replace("\u00d7", ""))
    assert {f["key"] for f in data["facts"]} >= {"latest_bill", "earlier_bill_1", "earlier_bill_2", "earlier_bill_3"}
