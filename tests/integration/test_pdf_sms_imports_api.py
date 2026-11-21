"""C2 and C3 over HTTP: PDF statements through POST /imports (balance check, passwords, scans) and transaction SMS
through POST /imports/sms, with no double counting across SMS, statements and Account Aggregator data."""

from __future__ import annotations

import json
import logging
import re
import uuid
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from core.storage.objects import get_object_store
from db.models import Account, StatementImport, Transaction, UserConsent
from integrations.llm.provider import MockLLMProvider, get_llm_provider

STATEMENTS = REPO_ROOT / "data" / "fixtures" / "statements"
SMS_FIXTURE = REPO_ROOT / "data" / "fixtures" / "sms" / "bank_sms.json"
PASSWORD = "SYNTH-4411"
# PDF -> (profile, rows, debits, credits)
PDFS = {
    "sbi_statement.pdf": ("sbi", 15, "124146.40", "330899.00"),
    "hdfc_statement.pdf": ("hdfc", 10, "15071.10", "170000.00"),
    "icici_statement.pdf": ("icici", 7, "6916.00", "144000.00"),
    "axis_statement.pdf": ("axis", 7, "9178.00", "128000.00"),
    "kotak_statement.pdf": ("kotak", 7, "36888.00", "116000.00"),
    "generic_statement.pdf": ("generic", 6, "15750.00", "100212.00"),
}
CSVS = ("hdfc_statement.csv", "sbi_statement.csv", "icici_statement.csv", "axis_statement.csv", "kotak_statement.csv")
# SMS in the fixture that are the same payments as rows of the CSV fixtures above.
MIRRORED = 23


@pytest.fixture
def people(client: TestClient) -> Iterator[dict[str, dict[str, str]]]:
    get_clock().travel_to(parse_travel_target("2026-12-26T10:00"), freeze=True)
    # The row locator never reaches a real model in tests, whatever .env holds.
    client.app.dependency_overrides[get_llm_provider] = MockLLMProvider  # type: ignore[attr-defined]
    users = client.post("/dev/seed/rahul").json()["users"]
    yield {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}
    client.app.dependency_overrides.clear()  # type: ignore[attr-defined]


def upload(client: TestClient, who: dict[str, str], name: str, **form: str) -> Any:
    body = (STATEMENTS / name).read_bytes()
    kind = "application/pdf" if name.endswith(".pdf") else "text/csv"
    return client.post("/imports", headers=who, files={"file": (name, body, kind)}, data={"agree": "true", **form})


def created(response: Any) -> dict[str, Any]:
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def sms_batch() -> list[dict[str, Any]]:
    items = json.loads(SMS_FIXTURE.read_text(encoding="utf-8"))["messages"]
    return [{key: item[key] for key in ("sender", "body", "received_at")} for item in items]


def post_sms(client: TestClient, who: dict[str, str], messages: list[dict[str, Any]], agree: bool = True) -> Any:
    return client.post("/imports/sms", headers=who, json={"messages": messages, "agree": agree})


def stored(session: Session, import_id: str) -> list[Transaction]:
    session.expire_all()
    rows = session.execute(select(Transaction).where(Transaction.import_id == uuid.UUID(import_id))).scalars().all()
    return list(rows)


def count(session: Session, model: Any) -> int:
    session.expire_all()
    return int(session.execute(select(func.count()).select_from(model)).scalar_one())


# --- PDF ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(PDFS))
def test_every_pdf_fixture_imports_with_page_and_line_evidence(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, name: str
) -> None:
    profile, rows, debits, credits = PDFS[name]
    body = created(upload(client, people["baba"], name))
    assert (body["kind"], body["status"], body["profile"]) == ("pdf", "completed", profile)
    assert body["rows"] == {"parsed": rows, "added": rows, "duplicate": 0, "unreadable": 0}
    assert body["totals"] == {"debit": debits, "credit": credits}
    assert body["review"] == []
    assert all(
        f["source"] == "statement_pdf" and f["source_ref"].startswith(f"imports/{body['id']}") for f in body["facts"]
    )
    ref = re.compile(rf"^imports/{body['id']}#page=\d+&line=\d+$")
    txns = stored(session, body["id"])
    assert len(txns) == rows
    assert all(t.source == "statement_pdf" and ref.match(t.source_ref) and t.fingerprint for t in txns)


def test_a_pdf_that_doesnt_add_up_needs_review_with_the_gap_as_a_fact(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    body = created(upload(client, people["baba"], "hdfc_mismatch.pdf"))
    assert body["status"] == "needs_review"
    assert [item["code"] for item in body["review"]] == ["balance_mismatch"]
    facts = {f["key"]: f for f in body["facts"]}
    gap = facts["balance_check_gap"]
    assert (gap["value"], gap["source"], gap["source_ref"]) == (
        "-2499.00",
        "statement_pdf",
        f"imports/{body['id']}#balance_check",
    )
    assert facts["balance_check_stated_closing"]["value"] == "176866.50"
    assert facts["balance_check_computed_closing"]["value"] == "179365.50"
    # Its rows are still read (and shown), flagged rather than silently accepted.
    assert body["rows"]["added"] == 6
    listed = client.get("/imports", headers=people["baba"]).json()["imports"]
    assert [(item["status"], item["review"][0]["gap"]) for item in listed] == [("needs_review", "-2499.00")]


def test_a_protected_pdf_needs_its_password_which_is_never_kept(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    baba = people["baba"]
    caplog.set_level(logging.DEBUG)
    for form in ({}, {"password": "not-the-password"}):
        response = upload(client, baba, "kotak_protected.pdf", **form)
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "pdf_password_required"
        assert "not-the-password" not in response.text
    assert count(session, StatementImport) == 0, "nothing is kept without the password"
    assert session.execute(select(UserConsent).where(UserConsent.purpose == "statement_import")).first() is None
    body = created(upload(client, baba, "kotak_protected.pdf", password=PASSWORD))
    assert (body["status"], body["rows"]["added"], body["masked_account"]) == ("completed", 3, "XXXX4411")
    assert PASSWORD not in caplog.text and PASSWORD not in json.dumps(body)
    session.expire_all()
    row = session.get(StatementImport, uuid.UUID(body["id"]))
    assert row is not None
    assert PASSWORD not in json.dumps([row.errors, row.review, row.original_name, row.profile])
    # The stored file is the upload as sent: still protected.
    assert get_object_store().get(row.storage_key) == (STATEMENTS / "kotak_protected.pdf").read_bytes()


def test_a_scanned_pdf_needs_review_because_ocr_is_not_available(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    body = created(upload(client, people["baba"], "scanned_statement.pdf"))
    assert (body["status"], body["rows"]["parsed"]) == ("needs_review", 0)
    assert [item["code"] for item in body["review"]] == ["scanned_pdf_ocr_unavailable"]


def test_only_unknown_file_types_get_415(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    png = client.post(
        "/imports",
        headers=people["baba"],
        files={"file": ("statement.png", b"\x89PNG\r\n\x1a\n....", "image/png")},
        data={"agree": "true"},
    )
    assert png.status_code == 415
    whole = (STATEMENTS / "sbi_statement.pdf").read_bytes()
    cut = whole[: len(whole) // 2]
    truncated = client.post(
        "/imports", headers=people["baba"], files={"file": ("cut.pdf", cut, "application/pdf")}, data={"agree": "true"}
    )
    assert truncated.status_code == 415, "a PDF without its end-of-file marker is incomplete"
    listing = client.get("/imports", headers=people["baba"]).json()
    assert listing["limits"]["kinds"] == ["csv", "pdf"]
    assert listing["sms"]["max_messages"] == 500
    assert {p["id"] for p in listing["pdf_profiles"]} == {"sbi", "hdfc", "icici", "axis", "kotak", "generic"}


def test_deleting_a_pdf_upload_removes_its_rows(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    body = created(upload(client, people["baba"], "sbi_statement.pdf"))
    deleted = client.delete(f"/imports/{body['id']}", headers=people["baba"]).json()["deleted"]
    assert deleted == {"transactions": 15, "file": True, "account": True}
    assert stored(session, body["id"]) == []


# --- SMS ------------------------------------------------------------------------------------------------------


def test_an_sms_batch_imports_with_sms_evidence_across_accounts(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    body = created(post_sms(client, people["baba"], sms_batch()))
    assert (body["kind"], body["status"], body["content_type"]) == ("sms", "completed", "application/json")
    assert body["rows"] == {"parsed": 72, "added": 72, "duplicate": 0, "unreadable": 0}
    assert body["consent"]["purpose"] == "statement_import"
    txns = stored(session, body["id"])
    ref = re.compile(rf"^imports/{body['id']}#sms=\d+$")
    assert len(txns) == 72 and all(t.source == "sms" and ref.match(t.source_ref) for t in txns)
    banks = {
        (a.fip_name, a.masked_number)
        for a in session.execute(select(Account).where(Account.id.in_({t.account_id for t in txns}))).scalars()
    }
    assert {bank for bank, _ in banks} == {
        "HDFC Bank", "State Bank of India", "ICICI Bank", "Axis Bank", "Kotak Mahindra Bank", "Paytm Payments Bank",
        "Punjab National Bank", "Bank of Baroda",
    }  # fmt: skip
    assert ("ICICI Bank", "CARD9001") in banks and ("HDFC Bank", "XXXX7788") in banks
    again = created(post_sms(client, people["baba"], sms_batch()))
    assert again["rows"] == {"parsed": 72, "added": 0, "duplicate": 72, "unreadable": 0}


def test_sms_pasted_without_senders_import_into_the_same_accounts(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    bare = [{key: value for key, value in item.items() if key != "sender"} for item in sms_batch()]
    body = created(post_sms(client, baba, bare))
    assert body["rows"] == {"parsed": 72, "added": 72, "duplicate": 0, "unreadable": 0}
    txns = stored(session, body["id"])
    banks = {
        (a.fip_name, a.masked_number)
        for a in session.execute(select(Account).where(Account.id.in_({t.account_id for t in txns}))).scalars()
    }
    assert ("ICICI Bank", "CARD9001") in banks and ("HDFC Bank", "XXXX7788") in banks and len(banks) == 10
    # The same SMS later with their senders are the same payments.
    again = created(post_sms(client, baba, sms_batch()))
    assert again["rows"] == {"parsed": 72, "added": 0, "duplicate": 72, "unreadable": 0}


def test_sms_limits_and_consent(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    baba = people["baba"]
    one = sms_batch()[:1]
    assert post_sms(client, baba, one, agree=False).status_code == 422
    assert post_sms(client, baba, one * 501).status_code == 422
    otp = [
        {"sender": "VM-HDFCBK", "body": "123456 is your OTP. Do not share it.", "received_at": "2026-12-01T10:00:00"}
    ]
    refused = post_sms(client, baba, otp)
    assert refused.status_code == 422 and "OTP" in refused.json()["detail"]
    assert client.get("/imports", headers=baba).json()["imports"] == []


def test_the_same_payments_via_csv_and_sms_are_counted_once(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    csv_rows = sum(created(upload(client, baba, name))["rows"]["added"] for name in CSVS)
    body = created(post_sms(client, baba, sms_batch()))
    assert body["rows"]["duplicate"] == MIRRORED and body["rows"]["added"] == 72 - MIRRORED
    session.expire_all()
    baba_id = uuid.UUID(baba["X-Saathi-User"])
    rows = session.execute(
        select(Transaction, Account.masked_number).join(Account).where(Account.user_id == baba_id)
    ).all()
    assert len(rows) == csv_rows + 72 - MIRRORED
    keys = [(masked[-3:], t.txn_date, t.type, t.amount) for t, masked in rows]
    sms_keys = {k for k, (t, _) in zip(keys, rows, strict=True) if t.source == "sms"}
    csv_keys = {k for k, (t, _) in zip(keys, rows, strict=True) if t.source == "statement_csv"}
    assert sms_keys & csv_keys == set(), "no payment is held from both sources"


def test_statements_arriving_after_the_sms_skip_the_same_payments(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    baba = people["baba"]
    created(post_sms(client, baba, sms_batch()))
    duplicates = sum(created(upload(client, baba, name))["rows"]["duplicate"] for name in CSVS)
    assert duplicates == MIRRORED


def test_an_sms_already_held_from_the_account_aggregator_is_skipped(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    rahul = people["rahul"]
    # Rahul's AA salary account XXXXXXXX4521 paid Demo Streaming 649 on 20 Nov 2026.
    mirror = {
        "sender": "AD-SBIUPI",
        "body": "Dear UPI user A/C X4521 debited by 649.0 on date 20Nov26 trf to DEMO STREAMING Refno 632099990001. "
        "If not u? call 1800111109. -SBI",
        "received_at": "2026-11-20T10:00:00+05:30",
    }
    other = {**mirror, "body": mirror["body"].replace("649.0", "650.0"), "received_at": "2026-11-20T10:05:00+05:30"}
    body = created(post_sms(client, rahul, [mirror, other]))
    assert body["rows"] == {"parsed": 2, "added": 1, "duplicate": 1, "unreadable": 0}


def test_deleting_a_statement_restores_the_sms_it_had_made_duplicates(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    hdfc = created(upload(client, baba, "hdfc_statement.csv"))
    sms = created(post_sms(client, baba, sms_batch()))
    skipped = sms["rows"]["duplicate"]
    assert skipped == 9
    deleted = client.delete(f"/imports/{hdfc['id']}", headers=baba).json()["deleted"]
    assert deleted["restored_from_other_uploads"] == skipped
    detail = client.get(f"/imports/{sms['id']}", headers=baba).json()
    assert detail["rows"]["added"] == 72 and detail["rows"]["duplicate"] == 0
    assert len(stored(session, sms["id"])) == 72


def test_deleting_an_sms_upload_removes_its_rows_and_the_accounts_it_made(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    baba = people["baba"]
    body = created(post_sms(client, baba, sms_batch()))
    accounts_before = count(session, Account)
    deleted = client.delete(f"/imports/{body['id']}", headers=baba).json()["deleted"]
    assert deleted["transactions"] == 72 and deleted["account"] is True and deleted["accounts"] >= 8
    assert stored(session, body["id"]) == []
    assert count(session, Account) == accounts_before - deleted["accounts"]


def test_sms_rows_feed_insights(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    baba = people["baba"]
    created(post_sms(client, baba, sms_batch()))
    response = client.get("/insights", headers=baba, params={"month": "2026-11"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert Decimal(body["income"]) > 0
    assert "sms" in {fact["source"] for fact in body["facts"] if fact["key"] == "income"}
