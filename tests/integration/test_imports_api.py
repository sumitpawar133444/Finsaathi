"""C1 over HTTP: POST /imports, GET /imports, GET /imports/{id}, DELETE /imports/{id}, and imported transactions in
insights and what-ifs under the upload's own statement_import consent."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from core.storage.objects import get_object_store
from db.models import Account, AuditLog, StatementImport, Transaction, UserConsent

FIXTURES = REPO_ROOT / "data" / "fixtures" / "statements"
# file -> (rows parsed, unreadable, debits, credits)
EXPECTED = {
    "sbi_statement.csv": (19, 2, "130486.50", "331299.00"),
    "hdfc_statement.csv": (15, 1, "20174.40", "255000.00"),
    "icici_statement.csv": (8, 1, "7347.00", "144000.00"),
    "axis_statement.csv": (7, 1, "9178.00", "128000.00"),
    "kotak_statement.csv": (8, 1, "36998.00", "116000.00"),
    "generic_statement.csv": (7, 1, "16270.00", "100025.00"),
}


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def upload(client: TestClient, who: dict[str, str], name: str, *, agree: bool = True, data: bytes | None = None) -> Any:
    body = data if data is not None else (FIXTURES / name).read_bytes()
    return client.post(
        "/imports",
        headers=who,
        files={"file": (name, body, "text/csv")},
        data={"agree": "true" if agree else "false"},
    )


def imported(client: TestClient, who: dict[str, str], name: str) -> dict[str, Any]:
    response = upload(client, who, name)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_fixture_imports_with_exact_counts(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, name: str
) -> None:
    rows, unreadable, debits, credits = EXPECTED[name]
    body = imported(client, people["baba"], name)
    assert body["rows"] == {"parsed": rows, "added": rows, "duplicate": 0, "unreadable": unreadable}
    assert body["totals"] == {"debit": debits, "credit": credits}
    assert body["status"] == "completed" and body["kind"] == "csv"
    assert len(body["unreadable_rows"]) == unreadable
    assert all(row["reason"] and row["row"] for row in body["unreadable_rows"])
    for fact in body["facts"]:
        assert fact["source"] == "statement_csv"
        assert fact["source_ref"].startswith(f"imports/{body['id']}")
        assert fact["observed_at"]
    session.expire_all()
    stored = session.execute(select(Transaction).where(Transaction.import_id == uuid.UUID(body["id"]))).scalars().all()
    assert len(stored) == rows
    assert sum((t.amount for t in stored if t.type == "DEBIT"), Decimal(0)) == Decimal(debits)
    for txn in stored:
        assert txn.source == "statement_csv"
        assert txn.source_ref.startswith(f"imports/{body['id']}#row=")
        assert txn.fingerprint and txn.category and txn.category_source in ("rules", "fallback")


def test_importing_twice_adds_nothing(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    first = imported(client, people["baba"], "sbi_statement.csv")
    again = imported(client, people["baba"], "sbi_statement.csv")
    assert again["rows"] == {"parsed": 19, "added": 0, "duplicate": 19, "unreadable": 2}
    assert again["account_id"] == first["account_id"]
    session.expire_all()
    count = session.execute(
        select(func.count()).select_from(Transaction).where(Transaction.account_id == uuid.UUID(first["account_id"]))
    ).scalar_one()
    assert count == 19


def test_an_upload_is_its_own_consent_and_account(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    body = imported(client, people["baba"], "hdfc_statement.csv")
    assert body["consent"]["purpose"] == "statement_import"
    assert body["consent"]["used_by"] == ["transactions_view", "spending_insights", "cashflow_what_if"]
    assert "Deleting the upload deletes" in body["consent_text"]
    session.expire_all()
    account = session.get(Account, uuid.UUID(body["account_id"]))
    assert account is not None
    assert (account.source, account.fip_name, account.masked_number, account.consent_id) == (
        "statement",
        "HDFC Bank",
        "XXXX7788",
        None,
    )
    assert account.current_balance == Decimal("246825.60")
    assert account.source_ref == f"imports/{body['id']}#closing_balance"
    actions = set(session.execute(select(AuditLog.action)).scalars())
    assert {"import.consent_granted", "import.created"} <= actions


def test_the_file_is_stored_encrypted(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    body = imported(client, people["baba"], "kotak_statement.csv")
    session.expire_all()
    row = session.get(StatementImport, uuid.UUID(body["id"]))
    assert row is not None
    store = get_object_store()
    assert store.get(row.storage_key) == (FIXTURES / "kotak_statement.csv").read_bytes()
    on_disk = (store._root / row.storage_key).read_bytes()  # type: ignore[attr-defined]
    assert b"WAYNE ENTERPRISES" not in on_disk


def test_list_and_detail(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = imported(client, people["baba"], "axis_statement.csv")
    listing = client.get("/imports", headers=people["baba"]).json()
    assert [item["id"] for item in listing["imports"]] == [body["id"]]
    assert listing["consent"]["purpose"] == "statement_import"
    assert listing["limits"] == {"max_bytes": 10485760, "kinds": ["csv", "pdf"]}
    assert {p["id"] for p in listing["profiles"]} >= {"sbi", "hdfc", "icici", "axis", "kotak", "generic"}
    detail = client.get(f"/imports/{body['id']}", headers=people["baba"]).json()
    assert detail["unreadable_rows"] == [
        {"row": 14, "reason": "unreadable date '32-11-2026'", "text": detail["unreadable_rows"][0]["text"]}
    ]
    assert detail["period"] == {"from": "2026-10-01", "to": "2026-11-19"}
    assert detail["bank"] == "Axis Bank" and detail["masked_account"] == "XXXX3344"


def test_someone_elses_upload_is_not_found(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    body = imported(client, people["baba"], "axis_statement.csv")
    assert client.get(f"/imports/{body['id']}", headers=people["rahul"]).status_code == 404
    assert client.delete(f"/imports/{body['id']}", headers=people["rahul"]).status_code == 404
    assert client.get("/imports", headers=people["rahul"]).json()["imports"] == []


def test_deleting_removes_every_row_and_the_file(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    body = imported(client, people["baba"], "sbi_statement.csv")
    session.expire_all()
    key = session.get(StatementImport, uuid.UUID(body["id"])).storage_key  # type: ignore[union-attr]
    response = client.delete(f"/imports/{body['id']}", headers=people["baba"])
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] == {"transactions": 19, "file": True, "account": True}
    session.expire_all()
    assert (
        session.execute(
            select(func.count()).select_from(Transaction).where(Transaction.import_id == uuid.UUID(body["id"]))
        ).scalar_one()
        == 0
    )
    assert session.get(Account, uuid.UUID(body["account_id"])) is None
    assert not (get_object_store()._root / key).exists()  # type: ignore[attr-defined]
    consent = session.get(UserConsent, uuid.UUID(body["consent"]["id"]))
    assert consent is not None and consent.revoked_at is not None, "the record of what was agreed stays, revoked"
    assert client.get(f"/imports/{body['id']}", headers=people["baba"]).status_code == 404


def test_deleting_one_of_two_overlapping_uploads_keeps_the_other_complete(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    first = imported(client, people["baba"], "sbi_statement.csv")
    second = imported(client, people["baba"], "sbi_statement.csv")
    response = client.delete(f"/imports/{first['id']}", headers=people["baba"])
    assert response.json()["deleted"]["restored_from_other_uploads"] == 19
    session.expire_all()
    held = session.execute(
        select(func.count()).select_from(Transaction).where(Transaction.import_id == uuid.UUID(second["id"]))
    ).scalar_one()
    assert held == 19
    detail = client.get(f"/imports/{second['id']}", headers=people["baba"]).json()
    assert detail["rows"]["added"] == 19 and detail["rows"]["duplicate"] == 0


@pytest.mark.parametrize(
    ("data", "status"),
    [(b"%PDF-1.4 fake", 415), (b"PK\x03\x04", 415), (b"just text without a header", 422), (b"", 422)],
)
def test_bad_uploads_are_refused_and_nothing_is_kept(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, data: bytes, status: int
) -> None:
    assert upload(client, people["baba"], "x.csv", data=data).status_code == status
    session.expire_all()
    assert session.execute(select(func.count()).select_from(StatementImport)).scalar_one() == 0
    assert (
        session.execute(
            select(func.count()).select_from(UserConsent).where(UserConsent.purpose == "statement_import")
        ).scalar_one()
        == 0
    )


def test_an_upload_over_ten_megabytes_is_refused(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    assert upload(client, people["baba"], "big.csv", data=b"a" * (10 * 1024 * 1024 + 1)).status_code == 413


def test_without_agreeing_nothing_is_read(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    response = upload(client, people["baba"], "sbi_statement.csv", agree=False)
    assert response.status_code == 422
    assert response.json()["consent"]["purpose"] == "statement_import"


# --- imported data in insights and what-ifs -----------------------------------------------------------------------


def test_insights_and_what_ifs_use_imported_transactions(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    assert client.get("/insights", headers=baba).status_code == 403, "no insights consent and no uploads yet"
    imported(client, baba, "sbi_statement.csv")
    response = client.get("/insights", headers=baba)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["month"] == "2026-11"
    # November in the SBI fixture: salary 1,10,000 (the Amazon refund is not income); rent, EMI, Swiggy, Freshmenu.
    assert (body["income"], body["spending"]) == ("110000.00", "40005.00")
    sources = {fact["source"] for fact in body["facts"] if fact["key"] == "income"}
    assert sources == {"statement_csv"}
    what_if = client.get("/cashflow/what-if", headers=baba, params={"salary_delay_days": 5})
    assert what_if.status_code == 200, what_if.text
    assert what_if.json()["account"]["masked_number"] == "XXXX4521"
    session.expire_all()
    allowed = (
        session.execute(
            select(AuditLog).where(AuditLog.tool == "aa.fetch_insights_data", AuditLog.action == "gateway.allow")
        )
        .scalars()
        .all()
    )
    assert allowed and allowed[-1].consent_id is not None


def test_uploads_are_not_used_for_purposes_their_consent_does_not_list(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    baba = people["baba"]
    imported(client, baba, "sbi_statement.csv")
    assert client.get("/net-worth", headers=baba).status_code == 403


def test_deleting_the_upload_takes_its_data_out_of_insights(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    baba = people["baba"]
    body = imported(client, baba, "sbi_statement.csv")
    assert client.get("/insights", headers=baba).status_code == 200
    client.delete(f"/imports/{body['id']}", headers=baba)
    assert client.get("/insights", headers=baba).status_code == 403
