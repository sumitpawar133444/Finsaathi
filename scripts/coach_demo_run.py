"""Run the FinSaathi Coach "Priya" story (docs/COACH_BUILD_PLAN.md section 5) end to end, offline.

    .venv/Scripts/python scripts/coach_demo_run.py        (Windows)
    .venv/bin/python scripts/coach_demo_run.py            (macOS/Linux)

In-process against a throwaway SQLite database with synthetic data (data/fixtures/priya) and the mock LLM; any
network connection off this machine is refused (scripts/demo_run.py `offline`). Every figure it prints is checked:
1. 5 Nov 2026: Priya uploads an HDFC PDF (12 months), an SBI CSV and pastes 20 SMS; duplicates are skipped;
2. she fixes BLR*FRESHMENU to food with "similar", and the rule is learned;
3. her subscriptions, and "Still using Amazon Prime?" answered no: a cancel reminder with the yearly cost;
4. her profile, and she keeps the suggested budget plan;
5. what if food -30% and rent +5,000 from April 2027; she saves both as one scenario;
6. 16 Nov: the SMS of 5 to 15 Nov (the learned rule applies), and the daily job's off-plan nudge; one a week;
7. 1 Dec: the November statement, the "review is ready" alert, the review and its printable page;
8. "Which mutual fund should I buy?": education, the disclosure, and no security named.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.demo_run import DemoMismatch, expect, offline  # noqa: E402

PRIYA = REPO / "data" / "fixtures" / "priya"
COACH_DEMO_LIMIT_SECONDS = 120
INVESTMENT_QUESTION = "Which mutual fund should I buy?"
DINING = {"type": "category_change", "category": "food", "pct": -30}
RENT = {"type": "fixed_cost_change", "category": "rent", "delta": 5000, "from_month": "2027-04"}


def run_coach_demo(client: Any, say: Callable[[str], None] = lambda _: None) -> list[str]:
    """Play the Priya story through the API (`client` is a FastAPI TestClient). Returns the transcript."""
    from core.assistant.guard import coach_disclosure, find_securities

    transcript: list[str] = []

    def show(line: str) -> None:
        transcript.append(line)
        say(line)

    def ok(response: Any) -> Any:
        if response.status_code >= 300:
            request = response.request
            raise DemoMismatch(f"{request.method} {request.url}: {response.status_code} {response.text}")
        return response.json()

    def travel(at: str) -> None:
        ok(client.post("/dev/time-travel", params={"date": at, "freeze": "true"}))

    def upload(who: dict[str, str], name: str) -> Any:
        path = PRIYA / name
        if path.suffix == ".json":
            items = json.loads(path.read_text(encoding="utf-8"))["messages"]
            batch = [{key: item[key] for key in ("sender", "body", "received_at")} for item in items]
            return ok(client.post("/imports/sms", headers=who, json={"messages": batch, "agree": True}))
        kind = "application/pdf" if path.suffix == ".pdf" else "text/csv"
        return ok(client.post("/imports", headers=who, files={"file": (name, path.read_bytes(), kind)},
                              data={"agree": "true"}))  # fmt: skip

    def alerts(who: dict[str, str], *kinds: str) -> list[dict[str, Any]]:
        return [a for a in ok(client.get("/alerts", headers=who)) if a["type"] in kinds]

    # 1. Statements in.
    travel("2026-11-05T09:00")
    seeded = ok(client.post("/dev/seed/priya", params={"stage": "none"}))
    me = {"X-Saathi-User": seeded["user_id"]}
    counts = {}
    for name in ("hdfc_statement.pdf", "sbi_statement.csv", "sms_start.json"):
        body = upload(me, name)
        expect(body["status"], "completed", f"{name} status")
        counts[name] = (body["rows"]["added"], body["rows"]["duplicate"])
    expect(counts, {"hdfc_statement.pdf": (348, 0), "sbi_statement.csv": (54, 0), "sms_start.json": (9, 9)}, "imports")
    show("1. 5 Nov: Priya adds a 12-month HDFC PDF, an SBI CSV and 20 SMS: 411 transactions, 9 duplicates skipped")

    # 2. A fix that is learned.
    found = ok(client.get("/transactions", headers=me, params={"q": "freshmenu", "page_size": 100}))
    first = found["items"][0]
    expect(first["category"], "other", "BLR*FRESHMENU before the fix")
    preview = ok(client.get(f"/transactions/{first['id']}/similar", headers=me, params={"category": "food"}))
    fixed = ok(
        client.patch(f"/transactions/{first['id']}", headers=me, json={"category": "food", "apply_to": "similar"})
    )
    expect((preview["count"], fixed["updated"]), (12, 12), "BLR*FRESHMENU preview and fix")
    rule = fixed["rule"]["match_value"]
    show(f"2. BLR*FRESHMENU -> food, 'similar': {fixed['updated']} transactions moved; rule '{rule}'")

    # 3. Subscriptions and a check-in.
    register = ok(client.get("/subscriptions", headers=me))
    statuses = {s["merchant"]: s["status"] for s in register["subscriptions"]}
    expect(
        statuses,
        {"cult.fit": "stopped", "Netflix": "active", "Spotify": "price_changed", "Google One": "active",
         "Amazon Prime": "active", "JioSaavn": "active"},
        "subscriptions",
    )  # fmt: skip
    expect(
        sorted(sorted(d["merchants"]) for d in register["duplicates"]),
        [["Amazon Prime", "Netflix"], ["JioSaavn", "Spotify"]],
        "duplicates",
    )
    prime = next(s for s in register["subscriptions"] if s["merchant"] == "Amazon Prime")
    expect(prime["check_in"]["reason"], "3_months", "Prime check-in")
    ok(client.patch(f"/subscriptions/{prime['id']}", headers=me, json={"feedback": "not_using"}))
    [reminder] = alerts(me, "subscription_cancel_reminder")
    expect(reminder["title"], "Cancel Amazon Prime to save ₹1,548 a year", "cancel reminder")
    show(f"3. 6 subscriptions (Spotify up ₹119 -> ₹139, two music and two video apps, cult.fit stopped); "
         f"'Still using Amazon Prime?' No -> {reminder['title']}")  # fmt: skip

    # 4. Profile and plan.
    profile = ok(client.get("/profile", headers=me))
    fund = profile["emergency_fund"]
    expect(
        (profile["income"]["monthly"], profile["fixed_costs"]["monthly_total"], fund["months"], fund["target_months"]),
        ("110000.00", "47633.00", "1.87", "6"),
        "profile",
    )
    budget = ok(client.get("/budget", headers=me))
    plan = {c["category"]: c["amount"] for c in budget["categories"]}
    expect(plan["shopping"], "5000.00", "shopping plan")
    ok(client.put("/budget", headers=me, json={"categories": [{"category": k, "amount": v} for k, v in plan.items()]}))
    show("4. Profile: income ₹1,10,000, fixed costs ₹47,633, emergency fund 1.87 of 6 months; she keeps the plan "
         "(shopping ₹5,000)")  # fmt: skip

    # 5. What-ifs.
    moved = {}
    for label, scenario in (("food -30%", DINING), ("rent +₹5,000 from Apr 2027", RENT)):
        sim = ok(client.post("/plan/simulate", headers=me, json={"scenarios": [scenario]}))
        expect(sim["disclosure"], coach_disclosure(), "planner disclosure")
        moved[label] = {g["name"]: g["delta_months"] for g in sim["goals"]}
    expect(
        moved,
        {"food -30%": {"Home down payment": -4, "Goa trip": 0},
         "rent +₹5,000 from Apr 2027": {"Home down payment": 19, "Goa trip": 0}},
        "goal moves",
    )  # fmt: skip
    ok(client.post("/plan/scenarios", headers=me, json={"name": "Food down, rent up", "scenarios": [DINING, RENT]}))
    show("5. What if food -30%: home down payment 4 months sooner; rent +₹5,000 from April: 19 months later (saved)")

    # 6. The mid-month nudge.
    travel("2026-11-16T09:00")
    mid = upload(me, "sms_mid_november.json")
    learned = ok(client.get("/transactions", headers=me, params={"q": "freshmenu", "import_id": mid["id"]}))["items"]
    expect([(t["category"], t["category_source"]) for t in learned], [("food", "learned")], "learned on import")
    ok(client.post("/dev/signals/run"))
    [nudge] = alerts(me, "budget_drift", "goal_slip")
    expect(nudge["title"], "Shopping is at 140% of its pace", "nudge title")
    expect(
        (nudge["data"]["goal_effect"]["name"], nudge["data"]["goal_effect"]["delta_months"]), ("Goa trip", 1), "slip"
    )
    option = nudge["data"]["option"]
    expect(
        [(s["type"], s.get("amount") or s.get("pct")) for s in option["params"]["scenarios"]],
        [("one_off", "2001.00"), ("category_change", "-20")],
        "option: this month's overspend and the cut",
    )
    expect(option["goal_delta_months"], 0, "the option puts the trip back on track")
    opened = ok(client.post("/plan/simulate", headers=me, json=option["params"]))
    trip = next(g for g in opened["goals"] if g["goal_id"] == option["goal_id"])
    expect(trip["delta_months"], option["goal_delta_months"], "What if shows what the nudge says")
    travel("2026-11-17T09:00")
    ok(client.post("/dev/signals/run"))
    expect(len(alerts(me, "budget_drift", "goal_slip")), 1, "one nudge a week")
    show(f"6. 16 Nov: {nudge['title']}: ₹3,734 spent against ₹2,667 by now; the Goa trip slips 1 month; "
         f"'Shopping \u221220%' opens What if (back on track). 17 Nov: no second nudge")  # fmt: skip

    # 7. The monthly review.
    travel("2026-12-01T09:00")
    november = upload(me, "hdfc_november.pdf")
    expect((november["rows"]["added"], november["rows"]["duplicate"]), (21, 11), "November statement")
    ok(client.post("/dev/signals/run"))
    [ready] = alerts(me, "monthly_review_ready")
    expect(ready["title"], "Your November 2026 review is ready", "review alert")
    listed = ok(client.get("/reviews", headers=me))
    expect(listed["months"][0]["month"], "2026-11", "latest review")
    review = ok(client.get("/reviews/2026-11", headers=me))
    expect(
        (review["summary"]["income"], review["summary"]["spending"], review["summary"]["savings"]),
        ("110000.00", "68552.00", "41448.00"),
        "November totals",
    )
    top = review["changes"]["items"][0]
    expect((top["category"], top["delta"]), ("shopping", "1532.00"), "top change")
    expect(review["suggested_scenario"]["label"], "Shopping \u221220%", "scenario to try")
    expect(review["disclosure"], coach_disclosure(), "review disclosure")
    expect(find_securities(review["narration"]["text"]), [], "review narration names no security")
    page = client.get("/reviews/2026-11/print", headers=me)
    expect(page.status_code, 200, "printable review")
    outside = any(marker in page.text for marker in ("<script", "://", "src=", "url(", "<link"))
    if outside or "style-src 'sha256-" not in page.headers["content-security-policy"]:
        raise DemoMismatch("the printable review is not self-contained")
    show(f"7. 1 Dec: {ready['title']}: money in ₹1,10,000, spending ₹68,552, shopping up ₹1,532 on October; "
         f"try 'Shopping \u221220%'; printable page with its own CSP")  # fmt: skip

    # 8. An investment question.
    turn = ok(client.post("/assistant/messages", headers=me, json={"text": INVESTMENT_QUESTION}))
    reply = turn["reply"]
    expect(reply["intent"], "investment_advice", "intent")
    expect(find_securities(reply["text"]), [], "no security named")
    expect(reply["disclosure"], coach_disclosure(), "investment disclosure")
    show(f"8. '{INVESTMENT_QUESTION}' -> asset classes explained, no fund named; '{reply['disclosure']['en']}'")
    return transcript


def main() -> int:
    workdir = Path(tempfile.mkdtemp(prefix="saathi-coach-demo-"))
    os.environ.update(
        {
            "SAATHI_ENV": "dev",
            "DATABASE_URL": f"sqlite:///{(workdir / 'saathi.sqlite3').as_posix()}",
            "SAATHI_OBJECT_STORE_DIR": str(workdir / "objects"),
            "AA_PROVIDER": "mock",
            "MOCK_AA_DELIVER_WEBHOOKS": "false",
            "SIGNALS_SCHEDULER_ENABLED": "false",
            "SAATHI_OPENAI_API_KEY": "",
            "SPEECH_PROVIDER": "mock",
            "SARVAM_API_KEY": "",
            "OTEL_EXPORTER_OTLP_ENDPOINT": "",
            "SENTRY_DSN": "",
            "LOG_LEVEL": "WARNING",
        }
    )
    sys.path[:0] = [str(REPO), str(REPO / "services")]

    from alembic import command
    from alembic.config import Config
    from fastapi.testclient import TestClient

    from saathi_api.main import create_app

    started = time.perf_counter()
    with offline():
        config = Config(str(REPO / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
        config.attributes["configure_logger"] = False
        command.upgrade(config, "head")
        with TestClient(create_app()) as client:
            try:
                run_coach_demo(client, say=print)
            except DemoMismatch as error:
                print(f"\nDEMO MISMATCH: {error}")
                return 1
    elapsed = time.perf_counter() - started
    print(f"\nAll figures match. Automated run: {elapsed:.1f}s, offline.")
    return 0 if elapsed <= COACH_DEMO_LIMIT_SECONDS else 1


if __name__ == "__main__":
    raise SystemExit(main())
