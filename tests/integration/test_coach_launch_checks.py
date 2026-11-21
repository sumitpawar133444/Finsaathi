"""C10 launch checks: a 12-month PDF imports in under 10 seconds, the upload limit holds, and deleting uploads removes
everything read from them (transactions, accounts, files, snapshots, and what the coach computed from them)."""

from __future__ import annotations

import json
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from core.ingest.service import import_settings
from core.storage.objects import get_object_store
from db.models import Account, ProfileSnapshot, StatementImport, Transaction, UserConsent

PRIYA = REPO_ROOT / "data" / "fixtures" / "priya"
PDF_SECONDS = 10.0


@pytest.fixture
def priya(client: TestClient) -> dict[str, str]:
    get_clock().travel_to(parse_travel_target("2026-11-05T09:00"), freeze=True)
    response = client.post("/dev/seed/priya", params={"stage": "none"})
    assert response.status_code == 200, response.text
    return {"X-Saathi-User": response.json()["user_id"]}


def upload(client: TestClient, who: dict[str, str], name: str) -> dict[str, Any]:
    path = PRIYA / name
    if path.suffix == ".json":
        items = json.loads(path.read_text(encoding="utf-8"))["messages"]
        batch = [{key: item[key] for key in ("sender", "body", "received_at")} for item in items]
        response = client.post("/imports/sms", headers=who, json={"messages": batch, "agree": True})
    else:
        kind = "application/pdf" if path.suffix == ".pdf" else "text/csv"
        files = {"file": (name, path.read_bytes(), kind)}
        response = client.post("/imports", headers=who, files=files, data={"agree": "true"})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_a_twelve_month_pdf_imports_in_under_ten_seconds(client: TestClient, priya: dict[str, str]) -> None:
    started = time.perf_counter()
    body = upload(client, priya, "hdfc_statement.pdf")
    elapsed = time.perf_counter() - started
    assert elapsed < PDF_SECONDS, f"{elapsed:.1f}s"
    assert (body["status"], body["profile"], body["masked_account"]) == ("completed", "hdfc", "XXXX4417")
    assert (body["period"]["from"], body["period"]["to"][:7]) == ("2025-11-01", "2026-10"), "twelve months"
    persona = json.loads((PRIYA / "persona.json").read_text(encoding="utf-8"))
    assert body["rows"] == {"parsed": 348, "added": 348, "duplicate": 0, "unreadable": 0}
    assert body["rows"]["parsed"] == persona["expected"]["hdfc_statement_rows"]
    assert body["closing_balance"] == persona["expected"]["hdfc_october_closing"], "the balance check passed"
    assert body["review"] == []


def test_uploads_over_the_limit_are_refused(client: TestClient, priya: dict[str, str]) -> None:
    too_big = b"Date,Narration,Amount\n" + b"x" * import_settings().max_bytes
    files = {"file": ("big.csv", too_big, "text/csv")}
    response = client.post("/imports", headers=priya, files=files, data={"agree": "true"})
    assert response.status_code == 413


def test_deleting_the_uploads_removes_everything(client: TestClient, priya: dict[str, str], session: Session) -> None:
    uploads = [upload(client, priya, name) for name in ("hdfc_statement.pdf", "sbi_statement.csv", "sms_start.json")]
    client.post("/dev/signals/run")
    session.expire_all()
    rows = session.execute(select(StatementImport)).scalars().all()
    keys = [row.storage_key for row in rows]
    consents = [row.consent_id for row in rows]
    store = get_object_store()
    assert all(store.get(key) for key in keys)
    assert client.get("/subscriptions", headers=priya).json()["subscriptions"]
    assert session.execute(select(func.count()).select_from(ProfileSnapshot)).scalar_one() >= 1
    for body in uploads:
        response = client.delete(f"/imports/{body['id']}", headers=priya)
        assert response.status_code == 200, response.text
    session.expire_all()
    for model in (Transaction, StatementImport, Account, ProfileSnapshot):
        assert session.execute(select(func.count()).select_from(model)).scalar_one() == 0, model.__name__
    for key in keys:
        with pytest.raises(FileNotFoundError):
            store.get(key)
    for consent_id in consents:
        given = session.get(UserConsent, consent_id)
        assert given is not None and given.revoked_at is not None, "the upload consent is withdrawn"
    assert client.get("/transactions", headers=priya).json()["items"] == []
    assert client.get("/subscriptions", headers=priya).json()["subscriptions"] == []
    assert client.get("/reviews", headers=priya).json()["months"] == []
    assert client.get("/budget", headers=priya).json()["categories"] == []
