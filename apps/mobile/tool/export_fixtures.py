"""Capture real Saathi 2.0 API responses for the Rahul scenario into test/fixtures/api/*.json.

The Dart models and widget tests read these files, so a change in the API's JSON shows up as a failing Flutter
test. Run from the repo root after changing a response shape:

    .venv/Scripts/python apps/mobile/tool/export_fixtures.py      (Windows)
    .venv/bin/python apps/mobile/tool/export_fixtures.py          (macOS/Linux)

Everything runs in-process against a throwaway SQLite database with synthetic data only.

Ids in the captures are random, so a full run rewrites every file. To add new captures without touching the
existing ones, name them:

    .venv/Scripts/python apps/mobile/tool/export_fixtures.py --only alerts_coach,reviews,review_month

(--only writes just those files; the whole scenario still runs, so each capture sees the same state.)

The strict-approval captures (G4) share user, case and policy ids with the journeys they approve, so refresh them
together: --only followed by the comma-joined APPROVALS_G4 below.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "apps" / "mobile" / "test" / "fixtures" / "api"

workdir = Path(tempfile.mkdtemp(prefix="saathi-fixtures-"))
os.environ.update(
    {
        "SAATHI_ENV": "test",
        "DATABASE_URL": f"sqlite:///{(workdir / 'saathi.sqlite3').as_posix()}",
        "SAATHI_OBJECT_STORE_DIR": str(workdir / "objects"),
        "AA_PROVIDER": "mock",
        "MOCK_AA_DELIVER_WEBHOOKS": "false",
        "SIGNALS_SCHEDULER_ENABLED": "false",
        "SPEECH_PROVIDER": "mock",
        "SARVAM_API_KEY": "",
    }
)
sys.path[:0] = [str(REPO), str(REPO / "services")]

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from core.approvals.softdevice import SoftDevice, confirmation  # noqa: E402
from saathi_api.main import create_app  # noqa: E402

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."
# The FinSaathi Coach C8-C10 captures (Priya's nudges, her monthly review, the disclosure on an investment answer).
COACH_C8_C10 = ("alerts_coach", "reviews", "review_month", "assistant_investment_disclosure")
# The journeys behind an approval, the captures that hold the same user ids, and the approval steps themselves.
APPROVALS_G4 = (
    *("me", "auth_verify", "family_rahul", "family_baba", "vault_rahul", "vault_baba", "policies", "hospitals"),
    *("case_planned", "preauth", "case_approved", "money_owed", "appeal", "appeals", "fraud_suspicious", "fraud_sos"),
    *("approval_device_challenge", "approval_devices", "case_approve_pending", "approval_kfs"),
    *("approval_spoken_mismatch", "approval_spoken", "approval_challenge", "approval_executed"),
    *("money_owed_raise_pending", "money_owed_raised", "appeal_send_pending", "appeal_sent", "fraud_sos_pending"),
)


def _only(argv: list[str]) -> frozenset[str] | None:
    if "--only" not in argv:
        return None
    names = argv[argv.index("--only") + 1].split(",")
    return frozenset(name.strip() for name in names if name.strip())


ONLY = _only(sys.argv)


def save(name: str, body: Any) -> None:
    if ONLY is not None and name not in ONLY:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {name}.json")


def ok(response: Any) -> Any:
    assert response.status_code < 300, f"{response.request.url}: {response.status_code} {response.text}"
    return response.json()


def main() -> None:
    config = Config(str(REPO / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")

    with TestClient(create_app()) as client:

        def travel(at: str) -> None:
            ok(client.post("/dev/time-travel", params={"date": at, "freeze": "true"}))

        travel("2026-12-02T19:30")
        users = ok(client.post("/dev/seed/rahul"))["users"]
        rahul = {"X-Saathi-User": users["rahul"]}
        baba = {"X-Saathi-User": users["baba"]}
        ok(client.post("/dev/signals/run"))

        ok(client.post("/auth/otp/request", json={"phone": "+910000000101"}))
        signed_in = ok(client.post("/auth/otp/verify", json={"phone": "+910000000101", "code": "123456"}))
        signed_in["access_token"] = "test-access-token"
        signed_in["refresh_token"] = "00000000-0000-0000-0000-000000000000.test-refresh"
        save("auth_verify", signed_in)
        save("me", ok(client.get("/me", headers=rahul)))
        save("readiness", ok(client.get("/readiness", headers=rahul)))
        alerts = ok(client.get("/alerts", headers=rahul))
        save("alerts", alerts)
        save("consent_templates", ok(client.get("/aa/templates")))
        save("consents", ok(client.get("/aa/consents", headers=rahul)))
        save("family_rahul", ok(client.get("/family", headers=rahul)))
        save("family_baba", ok(client.get("/family", headers=baba)))
        save("clock", ok(client.get("/dev/clock")))
        save("vault_rahul", ok(client.get("/vault/documents", headers=rahul)))
        save("vault_baba", ok(client.get("/vault/documents", headers=baba)))
        policies = ok(client.get("/policies", headers=rahul))
        save("policies", policies)
        save(
            "hospitals",
            ok(
                client.get(
                    "/hospitals/network",
                    headers=rahul,
                    params={"policy_id": policies[0]["id"], "lat": 18.5913, "lng": 73.7389},
                )
            ),
        )

        # Saathi chat (M9): one reply per journey the app renders, then the list of conversations.
        def chat(text: str, conversation_id: str | None = None) -> Any:
            body = {"text": text, "conversation_id": conversation_id} if conversation_id else {"text": text}
            return ok(client.post("/assistant/messages", headers=rahul, json=body))

        save("assistant_greeting", chat("Hello"))
        save("assistant_greeting_hi", chat("नमस्ते"))
        save("assistant_greeting_mr", chat("नमस्कार, तुम्ही काय करू शकता?"))
        car = chat("I want to buy a car")
        car_id = car["conversation"]["id"]
        save("assistant_car_1", car)
        save("assistant_car_2", chat("8 lakh", car_id))
        save("assistant_car_conversation", ok(client.get(f"/assistant/conversations/{car_id}", headers=rahul)))
        save("assistant_emi", chat("Mera EMI Friday ko hai lekin salary Monday ko aayegi"))
        save("assistant_readiness", chat("How prepared am I for an emergency?"))
        save("assistant_hospital", chat(SOS_TEXT))
        save("assistant_conversations", ok(client.get("/assistant/conversations", headers=rahul)))

        # Goals (M10): Rahul's seeded goals, one goal on its own, and a goal drafted in chat.
        goals = ok(client.get("/goals", headers=rahul))
        save("goals", goals)
        save("goal", ok(client.get(f"/goals/{goals[0]['id']}", headers=rahul)))
        save("assistant_goal_draft", chat("I want to save 10 lakh for a car by December 2028"))

        # Loans and affordability (M11): the lender catalogue, a car-loan comparison, Rahul's verdict from his
        # consented accounts, Baba's request with no consent and no typed numbers, and both chat journeys.
        save("lenders", ok(client.get("/lenders", headers=rahul)))
        save(
            "loans_compare_car",
            ok(
                client.get(
                    "/loans/compare", headers=rahul, params={"category": "car", "amount": 640000, "tenure_months": 60}
                )
            ),
        )
        save("afford_car", ok(client.post("/afford", headers=rahul, json={"item": "car", "price": 800000})))
        save("afford_needs_input", ok(client.post("/afford", headers=baba, json={"item": "car", "price": 800000})))
        save("assistant_afford", chat("Can I afford a car for 8 lakh?"))
        save("assistant_loan", chat("I need a car loan of 6.4 lakh"))

        # Insights and the money picture (M12): Rahul's spending insights, net worth, credit estimate and one
        # simulation, a salary-late what-if, Baba's insights without the consent (403), and one chat reply per new
        # card, plus Baba's chat reply without the insights consent.
        save("insights", ok(client.get("/insights", headers=rahul)))
        refused = client.get("/insights", headers=baba)
        assert refused.status_code == 403, refused.text
        save("insights_needs_consent", refused.json())
        save("net_worth", ok(client.get("/net-worth", headers=rahul)))
        save("credit", ok(client.get("/credit", headers=rahul)))
        save("credit_simulate", ok(client.post("/credit/simulate", headers=rahul, json={"scenario": "pay_card_to_10"})))
        save(
            "what_if_salary_delay",
            ok(client.get("/cashflow/what-if", headers=rahul, params={"salary_delay_days": 10})),
        )
        save("assistant_insights", chat("How much did I spend last month?"))
        save("assistant_net_worth", chat("What is my net worth?"))
        save("assistant_credit", chat("What is my credit score?"))
        save("assistant_what_if", chat("What if my salary is late by 10 days?"))

        # FinSaathi Coach (C6, C7): Rahul's profile with a November snapshot and his own rent figure from December
        # (so the history has a change), his seeded budget plan, the two what-ifs from the brief, a saved combined
        # scenario, the car goal's on-track planner and the chat's scenario card. Nothing earlier reads these.
        travel("2026-11-02T10:00")
        ok(client.patch("/profile", headers=rahul, json={"emergency_fund_target_months": 6}))
        travel("2026-12-02T19:30")
        ok(client.patch("/profile", headers=rahul, json={"rent": 23400}))
        save("profile", ok(client.get("/profile", headers=rahul)))
        save("profile_history", ok(client.get("/profile/history", headers=rahul)))
        save("budget", ok(client.get("/budget", headers=rahul)))
        dining = {"type": "category_change", "category": "food", "pct": -30}
        rent = {"type": "fixed_cost_change", "category": "rent", "delta": 5000, "from_month": "2027-04"}
        save("plan_simulate_dining", ok(client.post("/plan/simulate", headers=rahul, json={"scenarios": [dining]})))
        save("plan_simulate_rent", ok(client.post("/plan/simulate", headers=rahul, json={"scenarios": [rent]})))
        combined = {"name": "Dining down, rent up", "scenarios": [dining, rent]}
        ok(client.post("/plan/scenarios", headers=rahul, json=combined))
        save("plan_scenarios", ok(client.get("/plan/scenarios", headers=rahul)))
        car_goal = next(g for g in goals if g["name"] == "Car")
        save("plan_on_track", ok(client.post(f"/plan/goals/{car_goal['id']}/on-track", headers=rahul, json={})))
        save("assistant_scenario", chat("What if I cut dining out by 30%?"))

        travel("2026-12-09T02:10")
        save(
            "transcript",
            ok(
                client.post(
                    "/speech/transcribe", headers=rahul, files={"audio": ("sos.m4a", b"\x00fixture", "audio/m4a")}
                )
            ),
        )
        case = ok(client.post("/cases", headers=rahul, json={"text": SOS_TEXT, "acting_for_user_id": users["baba"]}))
        save("case_planned", case)
        save("preauth", ok(client.get(f"/cases/{case['id']}/preauth", headers=rahul)))

        # Strict approvals (G4): every write waits for an approval. Rahul's phone registers a key (the software key
        # stands in for the Android Keystore), then each journey's approval runs KFS, the spoken confirmation, a
        # challenge and the signature. The executed `result` is what the journey endpoint used to return.
        save(
            "approval_device_challenge",
            ok(client.post("/approvals/devices/challenge", headers=rahul, json={"platform": "android"})),
        )
        phones = {users["rahul"]: SoftDevice(client, rahul), users["baba"]: SoftDevice(client, baba)}
        save("approval_devices", ok(client.get("/approvals/devices", headers=rahul)))

        def approve(approval: dict[str, Any]) -> Any:
            return phones[approval["required_approver_user_id"]].approve(approval)

        pending = ok(
            client.post(
                f"/cases/{case['id']}/approve", headers=rahul, json={"option_id": case["plan"]["recommended_option_id"]}
            )
        )
        save("case_approve_pending", pending)
        approval = pending["approval"]
        phone = phones[approval["required_approver_user_id"]]
        approver = {"X-Saathi-User": approval["required_approver_user_id"]}
        if approval["needs_kfs"]:
            save("approval_kfs", ok(client.post(f"/approvals/{approval['id']}/kfs", headers=approver, json={})))
        spoken_url = f"/approvals/{approval['id']}/spoken"
        save(
            "approval_spoken_mismatch",
            ok(client.post(spoken_url, headers=approver, json={"transcript": "haan, approve"})),
        )
        save(
            "approval_spoken",
            ok(client.post(spoken_url, headers=approver, json={"transcript": confirmation(approval)})),
        )
        started = phone.challenge(approval["id"])
        save("approval_challenge", started)
        signed = phone.signature(approval["id"], started)
        save("approval_executed", signed)
        save("case_approved", signed["result"])

        travel("2026-12-15T10:00")
        ok(client.post("/dev/signals/run"))
        owed = ok(client.get("/money-owed", headers=rahul))
        save("money_owed", owed)
        raising = ok(client.post(f"/money-owed/{owed[0]['id']}/raise", headers=rahul, json={}))
        save("money_owed_raise_pending", raising)
        save("money_owed_raised", approve(raising["approval"])["result"])

        travel("2026-12-23T10:00")
        letter = (REPO / "data" / "samples" / "settlement_letter_baba.txt").read_text(encoding="utf-8")
        appeal = ok(
            client.post("/appeals", headers=rahul, json={"letter_text": letter, "acting_for_user_id": users["baba"]})
        )
        save("appeal", appeal)
        save("appeals", ok(client.get("/appeals", headers=rahul)))
        sending = ok(client.post(f"/appeals/{appeal['id']}/approve-send", headers=rahul, json={}))
        save("appeal_send_pending", sending)
        save("appeal_sent", approve(sending["approval"])["result"])

        travel("2026-12-26T01:30")
        save("fraud_suspicious", ok(client.get("/fraud/suspicious", headers=rahul)))
        scam = ok(client.post("/fraud/sos", headers=rahul, json={}))
        save("fraud_sos_pending", scam)
        save("fraud_sos", approve(scam["approval"])["result"])

        # FinSaathi Coach (C0, C1, C4), last so the upload changes no earlier capture: the investment-advice reply,
        # an SBI statement upload, its transactions, a "fix similar" preview, the learned rule and the category chips.
        save("assistant_investment_advice", chat("Which mutual fund should I buy?"))
        statement = REPO / "data" / "fixtures" / "statements" / "sbi_statement.csv"
        uploaded = ok(
            client.post(
                "/imports",
                headers=rahul,
                files={"file": (statement.name, statement.read_bytes(), "text/csv")},
                data={"agree": "true"},
            )
        )
        save("imports", ok(client.get("/imports", headers=rahul)))
        save("import_detail", ok(client.get(f"/imports/{uploaded['id']}", headers=rahul)))
        save(
            "transactions_page",
            ok(client.get("/transactions", headers=rahul, params={"import_id": uploaded["id"], "page_size": 10})),
        )
        freshmenu = ok(
            client.get("/transactions", headers=rahul, params={"q": "freshmenu", "import_id": uploaded["id"]})
        )
        fix = freshmenu["items"][0]["id"]
        save(
            "transactions_similar",
            ok(client.get(f"/transactions/{fix}/similar", headers=rahul, params={"category": "dining"})),
        )
        ok(client.patch(f"/transactions/{fix}", headers=rahul, json={"category": "dining", "apply_to": "similar"}))
        save("category_rules", ok(client.get("/category-rules", headers=rahul)))
        save("categories", ok(client.get("/categories", headers=rahul)))

        # FinSaathi Coach (C2, C3, C5), after everything else: an HDFC PDF statement, one whose balances don't add
        # up, a batch of bank SMS, the subscription register they give with a "not using" answer, and the chat card.
        # alerts.json keeps the 2 December capture and gains one alert of each subscription kind.
        statements = REPO / "data" / "fixtures" / "statements"

        def upload_pdf(name: str) -> Any:
            body = (statements / name).read_bytes()
            files = {"file": (name, body, "application/pdf")}
            return ok(client.post("/imports", headers=rahul, files=files, data={"agree": "true"}))

        save("import_detail_pdf", ok(client.get(f"/imports/{upload_pdf('hdfc_statement.pdf')['id']}", headers=rahul)))
        save("import_needs_review", ok(client.get(f"/imports/{upload_pdf('hdfc_mismatch.pdf')['id']}", headers=rahul)))
        sms_fixture = json.loads((REPO / "data" / "fixtures" / "sms" / "bank_sms.json").read_text(encoding="utf-8"))
        batch = [{key: m[key] for key in ("sender", "body", "received_at")} for m in sms_fixture["messages"]]
        sms = ok(client.post("/imports/sms", headers=rahul, json={"messages": batch, "agree": True}))
        save("import_sms", ok(client.get(f"/imports/{sms['id']}", headers=rahul)))
        ok(client.post("/dev/signals/run"))
        register = ok(client.get("/subscriptions", headers=rahul))
        netflix = next(item for item in register["subscriptions"] if item["merchant"] == "Netflix")
        ok(client.patch(f"/subscriptions/{netflix['id']}", headers=rahul, json={"feedback": "not_using"}))
        save("subscriptions", ok(client.get("/subscriptions", headers=rahul)))
        save("assistant_subscriptions", chat("What am I paying for every month?"))
        kinds: dict[str, Any] = {}
        for alert in ok(client.get("/alerts", headers=rahul)):
            if alert["type"].startswith("subscription_"):
                kinds.setdefault(alert["type"], alert)
        save("alerts", alerts + [kinds[kind] for kind in sorted(kinds)])

        # FinSaathi Coach (C8, C9, C10), after everything else, for the synthetic persona Priya: the mid-month
        # off-plan nudge, the "review is ready" alert on 1 Dec, the review list and her November review, and an
        # investment answer with the disclosure. Rahul's captures above don't change.
        priya_dir = REPO / "data" / "fixtures" / "priya"
        travel("2026-11-05T09:00")
        priya = {"X-Saathi-User": ok(client.post("/dev/seed/priya", params={"stage": "start"}))["user_id"]}
        travel("2026-11-16T09:00")
        mid = json.loads((priya_dir / "sms_mid_november.json").read_text(encoding="utf-8"))["messages"]
        batch = [{key: m[key] for key in ("sender", "body", "received_at")} for m in mid]
        ok(client.post("/imports/sms", headers=priya, json={"messages": batch, "agree": True}))
        ok(client.post("/dev/signals/run"))
        coach_alerts = [
            a for a in ok(client.get("/alerts", headers=priya)) if a["type"] in ("budget_drift", "goal_slip")
        ]
        travel("2026-12-01T09:00")
        november = (priya_dir / "hdfc_november.pdf").read_bytes()
        ok(
            client.post(
                "/imports",
                headers=priya,
                files={"file": ("hdfc_november.pdf", november, "application/pdf")},
                data={"agree": "true"},
            )
        )
        ok(client.post("/dev/signals/run"))
        coach_alerts += [a for a in ok(client.get("/alerts", headers=priya)) if a["type"] == "monthly_review_ready"]
        save("alerts_coach", coach_alerts)
        save("reviews", ok(client.get("/reviews", headers=priya)))
        save("review_month", ok(client.get("/reviews/2026-11", headers=priya)))
        save(
            "assistant_investment_disclosure",
            ok(client.post("/assistant/messages", headers=priya, json={"text": "Which mutual fund should I buy?"})),
        )


if __name__ == "__main__":
    main()
