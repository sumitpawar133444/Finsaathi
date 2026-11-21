"""C5 over HTTP: the register (GET /subscriptions), the answers (PATCH /subscriptions/{id}), the subscription alerts
from the daily signals job, the assistant's subscriptions card, and export and deletion."""

from __future__ import annotations

import json
import uuid
from collections import Counter
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from core.signals.subscriptions import ALERT_TYPES
from db.models import Alert, AuditLog, SubscriptionFeedback

SMS_FIXTURE = REPO_ROOT / "data" / "fixtures" / "sms" / "bank_sms.json"
DETECTED = sorted(set(ALERT_TYPES) - {"subscription_cancel_reminder"})


def travel(when: str) -> None:
    get_clock().travel_to(parse_travel_target(when), freeze=True)


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    travel("2026-12-26T10:00")
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


@pytest.fixture
def baba(client: TestClient, people: dict[str, dict[str, str]]) -> dict[str, str]:
    """Baba pastes the SMS fixture: his only data, under his own statement_import consent."""
    items = json.loads(SMS_FIXTURE.read_text(encoding="utf-8"))["messages"]
    batch = [{key: item[key] for key in ("sender", "body", "received_at")} for item in items]
    response = client.post("/imports/sms", headers=people["baba"], json={"messages": batch, "agree": True})
    assert response.status_code == 201, response.text
    return people["baba"]


def run(client: TestClient) -> dict[str, Any]:
    response = client.post("/dev/signals/run")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def alerts(client: TestClient, who: dict[str, str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = client.get("/alerts", headers=who).json()
    return [a for a in found if a["type"].startswith("subscription_")]


def register(client: TestClient, who: dict[str, str]) -> dict[str, Any]:
    response = client.get("/subscriptions", headers=who)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def by_merchant(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["merchant"]: item for item in body["subscriptions"]}


def test_the_register_with_statuses_and_totals_as_facts(client: TestClient, baba: dict[str, str]) -> None:
    body = register(client, baba)
    subs = by_merchant(body)
    assert {name: (s["status"], s["category"], s["amount"], s["cadence_confirmed"]) for name, s in subs.items()} == {
        "Spotify": ("price_changed", "music", "139.00", True),
        "JioSaavn": ("active", "music", "99.00", True),
        "Netflix": ("active", "video", "649.00", True),
        "Google One": ("active", "cloud", "130.00", True),
        "cult.fit": ("stopped", "fitness", "1499.00", True),
        "Epaper Subscription": ("missed", "other", "149.00", True),
        "Audible": ("active", "books", "199.00", False),
    }
    assert subs["Spotify"]["price_change"] == {"from": "119.00", "to": "139.00", "extra": "20.00"}
    assert (subs["Netflix"]["next_expected"], subs["Netflix"]["first_seen"]) == ("2027-01-20", "2026-10-20")
    assert subs["Google One"]["check_in"] == {"key": "3m", "reason": "3_months", "due_on": "2026-12-24"}
    assert subs["Audible"]["new"] is True and subs["Audible"]["counted_in_totals"] is False
    assert body["totals"] == {"count": 5, "monthly": "1166.00", "yearly": "13992.00"}
    facts = {f["key"]: f for f in body["facts"]}
    assert (facts["monthly_total"]["value"], facts["yearly_total"]["value"]) == ("1166.00", "13992.00")
    assert all(f["source"] == "core.signals.subscriptions" and f["observed_at"] for f in body["facts"])
    [duplicate] = body["duplicates"]
    assert (duplicate["kind"], sorted(duplicate["merchants"]), duplicate["yearly"]) == (
        "music",
        ["JioSaavn", "Spotify"],
        "2856.00",
    )
    for item in body["subscriptions"]:
        assert item["facts"] and all(f["source"] and f["source_ref"] and f["observed_at"] for f in item["facts"])
        amount = next(f for f in item["facts"] if f["key"] == "amount")
        assert amount["source"] == "sms" and amount["source_ref"].startswith("imports/")


def test_the_daily_job_raises_each_subscription_alert_once(client: TestClient, baba: dict[str, str]) -> None:
    run(client)
    found = alerts(client, baba)
    assert sorted(a["type"] for a in found) == DETECTED
    titles = {a["type"]: a["title"] for a in found}
    assert titles["subscription_price_change"] == "Spotify went up from ₹119 to ₹139"
    assert titles["subscription_stopped"] == "cult.fit seems to have stopped"
    assert titles["subscription_missed"] == "Epaper Subscription didn't charge around 9 Dec 2026"
    assert titles["subscription_check_in"] == "Still using Google One?"
    assert titles["subscription_new"] == "New subscription: Audible, ₹199"
    assert titles["subscription_duplicate"] == "You pay for 2 music subscriptions"
    for alert in found:
        assert set(alert["data"]["text"]) == {"en", "hi", "mr"}
        assert alert["data"]["facts"] and all(f["source"] and f["source_ref"] for f in alert["data"]["facts"])
    # A second run updates instead of duplicating.
    again = run(client)
    assert again["alerts_created"] == 0
    assert sorted(a["type"] for a in alerts(client, baba)) == DETECTED


def test_not_using_raises_a_cancel_reminder_and_stops_asking(
    client: TestClient, baba: dict[str, str], session: Session
) -> None:
    run(client)
    google = by_merchant(register(client, baba))["Google One"]
    response = client.patch(f"/subscriptions/{google['id']}", headers=baba, json={"feedback": "not_using"})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "marked_unused"
    assert response.json()["feedback"]["answer"] == "not_using"
    for _ in range(2):
        found = Counter(a["type"] for a in alerts(client, baba))
        assert found["subscription_cancel_reminder"] == 1 and found["subscription_check_in"] == 0
        run(client)
    [reminder] = [a for a in alerts(client, baba) if a["type"] == "subscription_cancel_reminder"]
    assert reminder["title"] == "Cancel Google One to save ₹1,560 a year"
    assert reminder["data"]["yearly_cost"] == "1560.00"
    assert {f["key"] for f in reminder["data"]["facts"]} >= {"amount", "yearly_cost"}
    session.expire_all()
    [row] = session.execute(select(SubscriptionFeedback)).scalars().all()
    assert (row.answer, row.subscription_id, row.yearly_cost) == ("not_using", uuid.UUID(google["id"]), Decimal(1560))
    assert session.execute(select(AuditLog).where(AuditLog.action == "subscription.feedback")).first() is not None


def test_priya_marking_a_late_amazon_prime_not_used_shows_the_reminder_at_once(client: TestClient) -> None:
    travel("2026-11-16T09:00")
    client.post("/dev/seed/priya", params={"stage": "mid_month"}).raise_for_status()
    client.post("/auth/otp/request", json={"phone": "+910000000301"}).raise_for_status()
    verified = client.post("/auth/otp/verify", json={"phone": "+910000000301", "code": "123456"})
    priya = {"Authorization": f"Bearer {verified.json()['access_token']}"}
    prime = by_merchant(register(client, priya))["Amazon Prime"]
    assert prime["status"] == "missed"  # the 2 Nov charge hasn't come yet

    response = client.patch(f"/subscriptions/{prime['id']}", headers=priya, json={"feedback": "not_using"})
    assert response.status_code == 200, response.text
    [reminder] = [a for a in alerts(client, priya) if a["type"] == "subscription_cancel_reminder"]
    assert reminder["title"] == "Cancel Amazon Prime to save ₹1,548 a year"
    assert reminder["data"]["yearly_cost"] == "1548.00"
    assert {f["key"]: f["value"] for f in reminder["data"]["facts"]}["yearly_cost"] == "1548.00"
    assert set(reminder["data"]["text"]) == {"en", "hi", "mr"}
    assert "₹1,548" in reminder["data"]["text"]["hi"]["title"]
    for _ in range(2):
        run(client)
        found = Counter((a["type"], a["data"].get("merchant")) for a in alerts(client, priya))
        assert found[("subscription_cancel_reminder", "Amazon Prime")] == 1
        assert found[("subscription_missed", "Amazon Prime")] == 0


def test_ignore_silences_a_subscription_and_using_closes_its_check_in(client: TestClient, baba: dict[str, str]) -> None:
    run(client)
    subs = by_merchant(register(client, baba))
    client.patch(f"/subscriptions/{subs['Spotify']['id']}", headers=baba, json={"feedback": "ignore"})
    client.patch(f"/subscriptions/{subs['Google One']['id']}", headers=baba, json={"feedback": "using"})
    run(client)
    kinds = {a["type"] for a in alerts(client, baba)}
    # Spotify paused: no price alert, and no music duplicate without it.
    assert "subscription_price_change" not in kinds and "subscription_duplicate" not in kinds
    assert "subscription_check_in" not in kinds
    after = by_merchant(register(client, baba))
    assert (after["Spotify"]["status"], after["Google One"]["status"]) == ("paused_by_user", "active")


def test_bad_answers(client: TestClient, baba: dict[str, str]) -> None:
    sub = register(client, baba)["subscriptions"][0]
    assert client.patch(f"/subscriptions/{uuid.uuid4()}", headers=baba, json={"feedback": "using"}).status_code == 404
    assert client.patch(f"/subscriptions/{sub['id']}", headers=baba, json={"feedback": "maybe"}).status_code == 422
    assert client.get("/subscriptions").status_code == 401


def test_rahuls_seed_raises_nothing_on_the_2nd_and_a_missed_charge_in_january(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    travel("2026-12-02T19:30")
    reseeded = client.post("/dev/seed/rahul").json()["users"]
    rahul = {"X-Saathi-User": reseeded["rahul"]}
    run(client)
    assert alerts(client, rahul) == []
    [streaming] = register(client, rahul)["subscriptions"]
    assert (streaming["merchant"], streaming["status"], streaming["next_expected"]) == (
        "Demo Streaming (synthetic)",
        "active",
        "2026-12-20",
    )
    assert streaming["facts"][0]["source"] == "aa:mock"
    travel("2027-01-05T09:00")
    run(client)
    [missed] = alerts(client, rahul)
    assert missed["type"] == "subscription_missed"
    assert missed["title"] == "Demo Streaming (synthetic) didn't charge around 20 Dec 2026"
    session.expire_all()
    assert session.execute(select(Alert).where(Alert.type == "subscription_missed")).scalars().all()


@pytest.mark.parametrize("text", ["Show my subscriptions", "What am I paying for every month?"])
def test_the_assistant_answers_with_the_register(client: TestClient, baba: dict[str, str], text: str) -> None:
    reply = client.post("/assistant/messages", headers=baba, json={"text": text}).json()["reply"]
    assert reply["intent"] == "subscriptions"
    assert reply["card"]["type"] == "subscriptions"
    assert reply["card"]["data"]["totals"] == {"count": 5, "monthly": "1166.00", "yearly": "13992.00"}
    assert [a["route"] for a in reply["actions"]] == ["subscriptions"]
    facts = {f["key"]: f["value"] for f in reply["facts"]}
    assert (facts["count"], facts["monthly_total"], facts["yearly_total"], facts["attention_count"]) == (
        5,
        "1166.00",
        "13992.00",
        6,
    )


def test_without_data_the_assistant_says_so(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    reply = client.post("/assistant/messages", headers=people["baba"], json={"text": "my subscriptions"}).json()
    assert reply["reply"]["intent"] == "subscriptions" and reply["reply"]["facts"] == []
    assert reply["reply"]["card"]["data"]["subscriptions"] == []


def test_export_and_deletion_include_the_answers(client: TestClient, baba: dict[str, str], session: Session) -> None:
    sub = by_merchant(register(client, baba))["Netflix"]
    client.patch(f"/subscriptions/{sub['id']}", headers=baba, json={"feedback": "not_using"})
    exported = client.get("/me/export", headers=baba).json()
    [answer] = exported["subscription_feedback"]
    assert (answer["merchant"], answer["answer"], answer["yearly_cost"]) == ("Netflix", "not_using", "7788.00")
    assert exported["statement_imports"][0]["kind"] == "sms"
    assert client.post("/me/delete/code", headers=baba).status_code == 202
    response = client.request("DELETE", "/me", headers=baba, json={"code": "123456"})
    assert response.status_code == 200, response.text
    assert response.json()["subscription_feedback_deleted"] == 1
    session.expire_all()
    assert session.execute(select(SubscriptionFeedback)).first() is None
