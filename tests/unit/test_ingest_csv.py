"""C1 statement parsing: each synthetic bank fixture reads with exact row counts and totals, and the messy cases
(blank lines, opening/closing balance rows, mixed date formats, ₹ and commas, Dr/Cr, trailing totals) are handled."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from core.config import REPO_ROOT
from core.ingest.csv_parser import decode, detect_delimiter, parse_amount, parse_csv, parse_date
from core.ingest.dedupe import candidates, fingerprint, normalise_narration, remove_duplicates
from core.ingest.models import ImportFileError, RawTxn
from core.ingest.service import check_upload, sniff_kind

FIXTURES = REPO_ROOT / "data" / "fixtures" / "statements"
D = Decimal

# file -> (profile, bank, masked account, rows, unreadable, debits, credits, closing balance)
EXPECTED = {
    "sbi_statement.csv": ("sbi", "State Bank of India", "XXXX4521", 19, 2, "130486.50", "331299.00", "245812.50"),
    "hdfc_statement.csv": ("hdfc", "HDFC Bank", "XXXX7788", 15, 1, "20174.40", "255000.00", "246825.60"),
    "icici_statement.csv": ("icici", "ICICI Bank", "XXXX6611", 8, 1, "7347.00", "144000.00", "146653.00"),
    "axis_statement.csv": ("axis", "Axis Bank", "XXXX3344", 7, 1, "9178.00", "128000.00", "119322.00"),
    "kotak_statement.csv": ("kotak", "Kotak Mahindra Bank", "XXXX9012", 8, 1, "36998.00", "116000.00", "81002.00"),
    "generic_statement.csv": ("generic", None, None, 7, 1, "16270.00", "100025.00", "88755.00"),
}


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_fixture_reads_with_exact_counts_and_totals(name: str) -> None:
    profile, bank, masked, rows, unreadable, debits, credits, closing = EXPECTED[name]
    result = parse_csv(fixture(name))
    assert (result.profile, result.bank, result.account_hint) == (profile, bank, masked)
    assert (len(result.rows), len(result.unreadable)) == (rows, unreadable)
    assert (result.debit_total, result.credit_total) == (D(debits), D(credits))
    assert result.closing_balance == D(closing)
    assert all(row.amount > 0 for row in result.rows)
    assert all(row.type in ("DEBIT", "CREDIT") for row in result.rows)


def test_the_fixture_list_covers_every_profile() -> None:
    from core.ingest.csv_parser import csv_rules

    assert {p.id for p in csv_rules().profiles} == {v[0] for v in EXPECTED.values()}
    assert {p.name for p in Path(FIXTURES).glob("*.csv")} == set(EXPECTED)


def test_unreadable_rows_say_why() -> None:
    reasons = {row.row: row.reason for row in parse_csv(fixture("sbi_statement.csv")).unreadable}
    assert reasons == {28: "unreadable date '31/13/2026'", 30: "no amount"}
    kotak = parse_csv(fixture("kotak_statement.csv")).unreadable
    assert [u.reason for u in kotak] == ["unknown debit/credit marker 'XX'"]
    hdfc = parse_csv(fixture("hdfc_statement.csv")).unreadable
    assert [u.reason for u in hdfc] == ["both a debit and a credit amount"]


def test_mixed_date_formats_and_rupee_signs_in_one_file() -> None:
    rows = {row.row: row for row in parse_csv(fixture("sbi_statement.csv")).rows}
    assert rows[11].txn_date == date(2026, 9, 5)  # 05-09-2026 between "01 Sep 2026" rows
    assert rows[19].txn_date == date(2026, 10, 6)  # 06/10/2026
    assert rows[13].amount == D("3250.50")  # "₹ 3,250.50"
    assert rows[9].amount == D("110000.00") and rows[9].type == "CREDIT"  # "1,10,000.00"
    assert rows[9].balance == D("155000.00")


def test_signed_amounts_dr_cr_suffixes_and_brackets() -> None:
    rows = parse_csv(fixture("generic_statement.csv")).rows
    assert [(row.type, row.amount) for row in rows] == [
        ("CREDIT", D("50000.00")),
        ("DEBIT", D("450.00")),
        ("DEBIT", D("300.00")),
        ("CREDIT", D("25.00")),
        ("CREDIT", D("50000.00")),
        ("DEBIT", D("520.00")),
        ("DEBIT", D("15000.00")),
    ]


def test_a_statement_that_runs_backwards_still_gets_the_latest_balance() -> None:
    result = parse_csv(fixture("icici_statement.csv"))
    assert result.rows[0].txn_date > result.rows[-1].txn_date
    assert result.closing_balance == D("146653.00")


def test_rows_carry_their_line_and_mode() -> None:
    rows = parse_csv(fixture("axis_statement.csv")).rows
    assert (rows[0].row, rows[0].mode, rows[0].narration) == (8, "NEFT", "NEFT/N123456/HOOLI INDIA/SALARY")
    assert {row.mode for row in rows if "ECS" in row.narration} == {"NACH"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1,23,456.50", (D("123456.50"), None)),
        ("₹ 2,450", (D("2450"), None)),
        ("Rs. 99.00", (D("99.00"), None)),
        ("INR 10", (D("10"), None)),
        ("500.00 Dr", (D("500.00"), "dr")),
        ("Cr 75", (D("75"), "cr")),
        ("-1,000.00", (D("-1000.00"), None)),
        ("(250.00)", (D("-250.00"), None)),
        ("+25", (D("25"), None)),
        ("", (None, None)),
        ("-", (None, None)),
        ("0.00", (None, None)),
    ],
)
def test_amounts(text: str, expected: tuple[Decimal | None, str | None]) -> None:
    assert parse_amount(text) == expected


def test_a_zero_balance_is_kept() -> None:
    assert parse_amount("0.00", keep_zero=True) == (D("0.00"), None)


def test_dates_with_a_time_are_read() -> None:
    assert parse_date("01/11/2026 10:32:00", ("%d/%m/%Y",)) == date(2026, 11, 1)
    assert parse_date("31/02/2026", ("%d/%m/%Y",)) is None


def test_encodings_and_delimiters() -> None:
    text = "Date|Description|Amount\n01/11/2026|SALARY|5000\n"
    assert detect_delimiter(text, (",", ";", "\t", "|")) == "|"
    assert decode(text.encode("utf-16")) == (text, "utf-16")
    assert decode(b"\xef\xbb\xbf" + "₹".encode()) == ("₹", "utf-8")
    assert decode("Café".encode("cp1252"))[1] == "cp1252"
    utf16 = parse_csv(text.encode("utf-16"))
    assert (len(utf16.rows), utf16.delimiter, utf16.encoding) == (1, "|", "utf-16")


def test_a_file_without_a_header_is_refused() -> None:
    with pytest.raises(ImportFileError) as refused:
        parse_csv(b"hello,world\n1,2\n")
    assert refused.value.status == 422


def test_a_forced_profile_must_match() -> None:
    with pytest.raises(ImportFileError):
        parse_csv(fixture("generic_statement.csv"), profile="hdfc")
    assert parse_csv(fixture("sbi_statement.csv"), profile="sbi").profile == "sbi"


@pytest.mark.parametrize(
    ("data", "status"),
    [
        (b"%PDF-1.7 ...", 415),
        (b"PK\x03\x04 xlsx", 415),
        (b"\xd0\xcf\x11\xe0 xls", 415),
        (b"\x89PNG\r\n\x1a\n", 415),
        (b"a,b\x00\x00c", 415),
        (b"", 422),
        (b"x" * (10 * 1024 * 1024 + 1), 413),
    ],
)
def test_uploads_are_sniffed_and_capped(data: bytes, status: int) -> None:
    with pytest.raises(ImportFileError) as refused:
        check_upload(data)
    assert refused.value.status == status


def test_a_text_csv_is_a_csv() -> None:
    assert sniff_kind(fixture("hdfc_statement.csv")) == "csv"


# --- duplicates ---------------------------------------------------------------------------------------------------


def raw(row: int, day: int, amount: str = "20.00", narration: str = "UPI/DR/1/CHAI POINT/chai@ybl") -> RawTxn:
    return RawTxn(row, date(2026, 11, day), D(amount), "DEBIT", narration, "UPI")


def test_narrations_normalise_for_fingerprints() -> None:
    assert normalise_narration(" upi/dr/123/Swiggy ") == "UPI DR 123 SWIGGY"


def test_a_row_a_day_off_is_a_duplicate_and_matching_is_one_to_one() -> None:
    account = uuid.uuid4()
    stored = [candidates(account, raw(1, 10))[0], candidates(account, raw(2, 10))[0]]
    # Three identical tea payments now; two were held (one a day earlier in the other export).
    shifted = [fingerprint(account, date(2026, 11, 9), "DEBIT", D("20.00"), "UPI/DR/1/CHAI POINT/chai@ybl")]
    split = remove_duplicates(account, [raw(5, 10), raw(6, 10), raw(7, 10)], [stored[0], *shifted])
    assert len(split.duplicates) == 2 and len(split.new) == 1
    other_account = remove_duplicates(uuid.uuid4(), [raw(5, 10)], stored)
    assert len(other_account.new) == 1, "fingerprints belong to one account"


def test_different_amounts_or_days_are_not_duplicates() -> None:
    account = uuid.uuid4()
    stored = [candidates(account, raw(1, 10))[0]]
    split = remove_duplicates(account, [raw(2, 12), raw(3, 10, amount="21.00")], stored)
    assert len(split.new) == 2
