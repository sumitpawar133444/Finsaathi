"""Capture real Saathi 2.0 API responses for the Rahul scenario into test/fixtures/api/*.json.

The Dart models and widget tests read these files, so a change in the API's JSON shows up as a failing Flutter
test. Run from the repo root after changing a response shape:

    .venv/Scripts/python apps/mobile/tool/export_fixtures.py      (Windows)
    .venv/bin/python apps/mobile/tool/export_fixtures.py          (macOS/Linux)

Everything runs in-process against a throwaway SQLite database with synthetic data only.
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
    }
)
sys.path[:0] = [str(REPO), str(REPO / "services")]

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from saathi_api.main import create_app  # noqa: E402

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


def save(name: str, body: Any) -> None:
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
        save("alerts", ok(client.get("/alerts", headers=rahul)))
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
        approved = ok(
            client.post(
                f"/cases/{case['id']}/approve",
                headers=rahul,
                json={"option_id": case["plan"]["recommended_option_id"], "method": "biometric"},
            )
        )
        save("case_approved", approved)

        travel("2026-12-15T10:00")
        ok(client.post("/dev/signals/run"))
        save("money_owed", ok(client.get("/money-owed", headers=rahul)))

        travel("2026-12-23T10:00")
        letter = (REPO / "data" / "samples" / "settlement_letter_baba.txt").read_text(encoding="utf-8")
        appeal = ok(
            client.post("/appeals", headers=rahul, json={"letter_text": letter, "acting_for_user_id": users["baba"]})
        )
        save("appeal", appeal)
        save("appeals", ok(client.get("/appeals", headers=rahul)))

        travel("2026-12-26T01:30")
        save("fraud_suspicious", ok(client.get("/fraud/suspicious", headers=rahul)))
        save("fraud_sos", ok(client.post("/fraud/sos", headers=rahul, json={"method": "biometric"})))


if __name__ == "__main__":
    main()
