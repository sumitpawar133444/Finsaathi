"""C9 over HTTP: Priya's November review (GET /reviews, /reviews/{yyyy-mm}, /print), its hand-checked totals, the
narration's guards, and the "review is ready" alert on the 1st (time travel and the scheduler)."""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.assistant.guard import coach_disclosure, find_securities, numbers_in
from core.clock import get_clock, parse_travel_target
from core.review.printable import STYLE
from db.models import Alert, Goal
from integrations.llm.provider import LLMError, get_llm_provider
from integrations.llm.router import LLMRouter, TaskRoute
from saathi_api.scheduler import SignalsScheduler
from scripts.make_priya_fixtures import hdfc_month

READY = "monthly_review_ready"


def travel(when: str) -> None:
    get_clock().travel_to(parse_travel_target(when), freeze=True)


@pytest.fixture
def priya(client: TestClient) -> dict[str, str]:
    """Priya with her November statement in, on the morning of 1 December."""
    travel("2026-11-05T09:00")
    response = client.post("/dev/seed/priya", params={"stage": "month_end"})
    assert response.status_code == 200, response.text
    travel("2026-12-01T09:00")
    return {"X-Saathi-User": response.json()["user_id"]}


def review(client: TestClient, who: dict[str, str], month: str = "2026-11", **params: str) -> dict[str, Any]:
    response = client.get(f"/reviews/{month}", headers=who, params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def ready_alerts(client: TestClient, who: dict[str, str]) -> list[dict[str, Any]]:
    return [a for a in client.get("/alerts", headers=who).json() if a["type"] == READY]


def test_the_months_that_can_be_reviewed(client: TestClient, priya: dict[str, str]) -> None:
    body = client.get("/reviews", headers=priya).json()
    months = [m["month"] for m in body["months"]]
    assert months[0] == "2026-11" and "2026-12" not in months, "only months that have ended"
    assert len(months) == 12 and months[-1] == "2025-12"
    assert body["months"][0]["label"] == {"en": "November 2026", "hi": "नवंबर 2026", "mr": "नोव्हेंबर 2026"}


def test_the_november_review_matches_hand_checked_totals(client: TestClient, priya: dict[str, str]) -> None:
    body = review(client, priya)
    # By hand: the November statement's debits less the SIP (an investment) and the transfer to SBI, plus the seven
    # payments only the SMS show (Chai Point, an Uber, two BLR*FRESHMENU lunches, two cafe visits, an SBI Uber).
    statement = [row for row in hdfc_month(12, date(2026, 11, 1)) if not row.credit]
    spent = sum((r.amount for r in statement if "SIP" not in r.narration and "SELF" not in r.narration), Decimal(0))
    sms_only = Decimal("180") + Decimal("310") + Decimal("410") + Decimal("460") + Decimal("240") + Decimal("280")
    sms_only += Decimal("295")
    assert spent + sms_only == Decimal("68552.00")
    assert body["summary"] == {
        "income": "110000.00",
        "spending": "68552.00",
        "savings": "41448.00",
        "transactions": body["summary"]["transactions"],
    }
    rows = {row["category"]: row for row in body["categories"]}
    shopping = rows["shopping"]
    assert (shopping["spent"], shopping["plan"], shopping["difference"], shopping["status"]) == (
        "6532.00",
        "5000.00",
        "1532.00",
        "over",
    )
    rent = rows["rent"]
    assert (rent["spent"], rent["plan_fixed"], rent["status"]) == ("25000.00", "25000.00", "on_plan")
    assert sum(Decimal(r["spent"]) for r in body["categories"]) == Decimal("68552.00")
    # The changes on October, biggest first; shopping went up by 1,532 (October was 5,000).
    changes = body["changes"]
    assert changes["previous_month"] == "2026-10" and len(changes["items"]) <= 3
    deltas = [abs(Decimal(item["delta"])) for item in changes["items"]]
    assert deltas == sorted(deltas, reverse=True)
    # Subscriptions: nothing new; Spotify charged ₹139 again in November, still above its usual ₹119.
    assert [len(body["subscriptions"][k]) for k in ("added", "price_changed", "unused")] == [0, 1, 0]
    [spotify] = body["subscriptions"]["price_changed"]
    assert (spotify["merchant"], spotify["price_change"]) == (
        "Spotify",
        {"from": "119.00", "to": "139.00", "extra": "20.00"},
    )
    goals = {g["name"]: g for g in body["goals"]}
    assert (goals["Goa trip"]["progress_pct"], goals["Goa trip"]["expected_completion"]) == (35, "2027-04-01")
    assert goals["Home down payment"]["progress_pct"] == 20
    assert body["health"]["max"] == 100 and body["health"]["previous_score"] is not None
    assert body["suggested_scenario"]["label"] == "Shopping \u221220%"
    assert body["suggested_scenario"]["params"] == {
        "scenarios": [{"type": "category_change", "category": "shopping", "pct": "-20"}]
    }
    assert body["disclosure"] == coach_disclosure()
    assert all(f["source"] and f["source_ref"] and f["observed_at"] for f in body["facts"])


def test_every_number_in_the_narration_is_in_the_facts(client: TestClient, priya: dict[str, str]) -> None:
    body = review(client, priya)
    narration = body["narration"]
    assert narration["narrated_by"] == "template" and narration["language"] == "en"
    assert set(narration["texts"]) == {"en", "hi", "mr"}
    allowed = numbers_in(json.dumps([f["value"] for f in body["facts"]]))
    for language, text in narration["texts"].items():
        assert numbers_in(text) <= allowed, (language, numbers_in(text) - allowed)
        assert find_securities(text) == []
    assert narration["text"].startswith("In November 2026, money in was ₹1,10,000 and spending was ₹68,552")
    hindi = review(client, priya, lang="hi")["narration"]
    assert hindi["language"] == "hi" and hindi["text"].startswith("नवंबर 2026 में आमदनी")


class _Rephraser:
    name = "fake"

    def __init__(self, answer: str) -> None:
        self.answer = answer

    def locate(self, task: str, text: str) -> dict[str, Any]:
        raise LLMError("not used")

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        assert task == "review_narration" and context["text"]
        return self.answer


@pytest.mark.parametrize(
    ("answer", "kept"),
    [
        ("November 2026 went well: ₹1,10,000 came in and ₹68,552 went out, so ₹41,448 stayed with you.", True),
        ("You saved 45% more than most people in Bengaluru.", False),
        ("Put the ₹41,448 you kept into Parag Parikh Flexi Cap Fund.", False),
        ("See https://example.com for your November 2026 review.", False),
    ],
)
def test_an_llm_may_only_rephrase(client: TestClient, priya: dict[str, str], answer: str, kept: bool) -> None:
    app: Any = client.app
    router = LLMRouter({"review_narration": TaskRoute(("fake",), False, 600)}, {"fake": _Rephraser(answer)})
    app.dependency_overrides[get_llm_provider] = lambda: router
    try:
        narration = review(client, priya)["narration"]
    finally:
        app.dependency_overrides.clear()
    if kept:
        assert (narration["text"], narration["narrated_by"]) == (answer, "fake")
    else:
        assert narration["narrated_by"] == "template" and narration["rejected"]
        assert narration["text"] == narration["texts"]["en"]


def test_months_without_a_review(client: TestClient, priya: dict[str, str]) -> None:
    assert client.get("/reviews/2026-12", headers=priya).status_code == 404, "not over yet"
    assert client.get("/reviews/2024-01", headers=priya).status_code == 404, "no data"
    assert client.get("/reviews/2026-13", headers=priya).status_code == 422
    assert client.get("/reviews/2026-12/print", headers=priya).status_code == 404


def test_the_printable_review_is_self_contained(client: TestClient, priya: dict[str, str], session: Session) -> None:
    goa = next(goal for goal in session.execute(select(Goal)).scalars() if goal.name == "Goa trip")
    goa.name = "<script>alert(1)</script> trip"
    session.commit()
    response = client.get("/reviews/2026-11/print", headers=priya)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    digest = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
    csp = response.headers["content-security-policy"]
    assert f"style-src 'sha256-{digest}'" in csp and "default-src 'none'" in csp
    page = response.text
    assert page.startswith("<!doctype html>") and f"<style>{STYLE}</style>" in page
    for outside in ("<script", "://", "src=", "url(", "<link"):
        assert outside not in page, outside
    assert "&lt;script&gt;alert(1)&lt;/script&gt; trip" in page
    assert "Monthly money review: November 2026" in page and "₹68,552" in page
    assert coach_disclosure()["en"] in page
    hindi = client.get("/reviews/2026-11/print", headers=priya, params={"lang": "hi"}).text
    assert "मासिक पैसों की समीक्षा: नवंबर 2026" in hindi and '<html lang="hi">' in hindi


def test_the_review_ready_alert_on_the_first(client: TestClient, priya: dict[str, str]) -> None:
    assert client.post("/dev/signals/run").status_code == 200
    [alert] = ready_alerts(client, priya)
    assert alert["title"] == "Your November 2026 review is ready"
    assert alert["body"].startswith("In November 2026, money in was ₹1,10,000 and spending was ₹68,552.")
    assert (alert["data"]["route"], alert["data"]["params"]) == ("reviews", {"month": "2026-11"})
    assert set(alert["data"]["text"]) == {"en", "hi", "mr"}
    facts = {f["key"]: f["value"] for f in alert["data"]["facts"]}
    assert (facts["income"], facts["spending"]) == ("110000.00", "68552.00")
    travel("2026-12-02T09:00")
    assert client.post("/dev/signals/run").json()["alerts_created"] == 0
    assert len(ready_alerts(client, priya)) == 1, "kept, not raised again"


def test_no_review_alert_after_the_first(client: TestClient, priya: dict[str, str]) -> None:
    travel("2026-12-02T09:00")  # the job missed the 1st: no late "review is ready"
    client.post("/dev/signals/run")
    assert ready_alerts(client, priya) == []


def test_the_scheduler_raises_it_after_time_travel(client: TestClient, priya: dict[str, str], session: Session) -> None:
    travel("2026-11-30T09:00")
    scheduler = SignalsScheduler(tick_seconds=60)
    assert scheduler.tick() is True
    assert ready_alerts(client, priya) == []
    travel("2026-12-01T08:30")
    assert scheduler.tick() is True
    assert [a["title"] for a in ready_alerts(client, priya)] == ["Your November 2026 review is ready"]
    travel("2026-12-01T20:00")
    assert scheduler.tick() is False, "once a day"
    session.expire_all()
    assert len(session.execute(select(Alert).where(Alert.type == READY)).scalars().all()) == 1
