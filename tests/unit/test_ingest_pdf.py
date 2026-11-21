"""C2: PDF statements -> RawTxn rows (core/ingest/pdf_parser.py) on the synthetic fixtures, the balance check, the
password and scan cases, and the LLM row locator's number check."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from core.config import REPO_ROOT
from core.ingest.models import ImportFileError
from core.ingest.pdf_parser import (
    BALANCE_MISMATCH,
    LLM_ROWS_DROPPED,
    LOCATE_TASK,
    PASSWORD_REQUIRED,
    SCANNED,
    parse_pdf,
    pdf_rules,
)
from core.rules import load_rule_file
from integrations.llm.provider import LLMError, MockLLMProvider

FIXTURES = REPO_ROOT / "data" / "fixtures" / "statements"
PASSWORD = "SYNTH-4411"
# file -> (profile, bank, account, rows, debits, credits, opening, printed closing)
EXPECTED = {
    "sbi_statement.pdf": (
        "sbi", "State Bank of India", "XXXX8812", 15, "124146.40", "330899.00", "52000.00", "258752.60",
    ),
    "hdfc_statement.pdf": ("hdfc", "HDFC Bank", "XXXX6630", 10, "15071.10", "170000.00", "15000.00", "169928.90"),
    "icici_statement.pdf": ("icici", "ICICI Bank", "XXXX5520", 7, "6916.00", "144000.00", "30500.00", "167584.00"),
    "axis_statement.pdf": ("axis", "Axis Bank", "XXXX7731", 7, "9178.00", "128000.00", "500.00", "119322.00"),
    "kotak_statement.pdf": (
        "kotak", "Kotak Mahindra Bank", "XXXX4410", 7, "36888.00", "116000.00", "2000.00", "81112.00",
    ),
    "generic_statement.pdf": ("generic", None, "XXXX9090", 6, "15750.00", "100212.00", "5000.00", "89462.00"),
}  # fmt: skip


def read(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_profile_fixture_parses_and_reconciles(name: str) -> None:
    profile, bank, account, rows, debits, credits, opening, closing = EXPECTED[name]
    result = parse_pdf(read(name))
    assert (result.kind, result.profile, result.bank, result.account_hint) == ("pdf", profile, bank, account)
    assert len(result.rows) == rows and result.unreadable == []
    assert (result.debit_total, result.credit_total) == (Decimal(debits), Decimal(credits))
    assert (result.opening_balance, result.stated_closing_balance) == (Decimal(opening), Decimal(closing))
    # The balance check passes: opening + credits - debits is the printed closing balance.
    assert result.review == []
    assert Decimal(opening) + Decimal(credits) - Decimal(debits) == Decimal(closing)
    assert result.closing_balance == Decimal(closing)
    for row in result.rows:
        assert row.locator and row.locator.startswith("page=") and "&line=" in row.locator
        assert row.amount > 0 and row.narration


def test_rows_keep_their_page_line_and_columns() -> None:
    result = parse_pdf(read("sbi_statement.pdf"))
    first, last = result.rows[0], result.rows[-1]
    assert (first.txn_date.isoformat(), first.type, first.amount, first.balance) == (
        "2026-09-01",
        "CREDIT",
        Decimal("110000.00"),
        Decimal("162000.00"),
    )
    assert first.narration == "NEFT-ACME TECHNOLOGIES PVT LTD-SALARY" and first.reference == "NEFT00101"
    assert first.locator == "page=1&line=7"
    # Page 2 repeats the header; its rows say so.
    assert last.locator is not None and last.locator.startswith("page=2&")
    assert (last.type, last.amount) == ("CREDIT", Decimal("899.00"))


def test_a_ruled_table_is_read_cell_by_cell() -> None:
    result = parse_pdf(read("hdfc_statement.pdf"))
    zomato = result.rows[1]
    assert zomato.narration == "UPI-ZOMATO-zomato@hdfcbank-727800013333"
    assert (zomato.reference, zomato.amount, zomato.balance) == (
        "0000727800013333",
        Decimal("640.00"),
        Decimal("99360.00"),
    )
    assert zomato.value_date is not None and zomato.value_date.isoformat() == "2026-10-04"


def test_a_narration_that_wraps_is_joined() -> None:
    result = parse_pdf(read("kotak_statement.pdf"))
    assert [r.narration for r in result.rows if "CLINIC" in r.narration] == [
        "UPI/DR/729900001234/SYNTHETIC CLINIC CONSULTATION FEE DR MEHTA"
    ]


def test_dr_cr_suffixes_and_table_balance_rows() -> None:
    result = parse_pdf(read("axis_statement.pdf"))
    # OPENING BALANCE, TRANSACTION TOTAL and CLOSING BALANCE rows are skipped, not transactions.
    assert result.ignored >= 3
    assert result.rows[0].balance == Decimal("64500.00")


def test_a_statement_whose_rows_dont_add_up_needs_review_with_the_gap() -> None:
    result = parse_pdf(read("hdfc_mismatch.pdf"))
    [item] = result.review
    assert item["code"] == BALANCE_MISMATCH
    assert (item["opening_balance"], item["credits"], item["debits"]) == ("15000.00", "170000.00", "5634.50")
    assert (item["computed_closing"], item["stated_closing"], item["gap"]) == ("179365.50", "176866.50", "-2499.00")


def test_a_protected_pdf_needs_its_password() -> None:
    data = read("kotak_protected.pdf")
    for password in (None, "", "wrong-password"):
        with pytest.raises(ImportFileError) as raised:
            parse_pdf(data, password=password)
        assert (raised.value.status, raised.value.code) == (422, PASSWORD_REQUIRED)
        assert "wrong-password" not in str(raised.value)
    result = parse_pdf(data, password=PASSWORD)
    assert (result.profile, result.account_hint, len(result.rows)) == ("kotak", "XXXX4411", 3)
    assert result.review == []


def test_a_scan_without_text_needs_review() -> None:
    result = parse_pdf(read("scanned_statement.pdf"))
    assert result.rows == [] and [item["code"] for item in result.review] == [SCANNED]


def test_bytes_that_only_start_like_a_pdf_are_refused() -> None:
    with pytest.raises(ImportFileError) as raised:
        parse_pdf(b"%PDF-1.4 fake")
    assert raised.value.status == 415


def test_a_forced_unknown_layout_is_refused() -> None:
    with pytest.raises(ImportFileError, match="Unknown statement layout"):
        parse_pdf(read("sbi_statement.pdf"), profile="nope")


def test_the_rule_file_has_its_source_and_a_generic_profile_last() -> None:
    data = load_rule_file("pdf_profiles", REPO_ROOT / "config" / "ingest")
    assert "TODO(verify)" in data["source"] and data["last_verified"]
    rules = pdf_rules()
    assert [p.id for p in rules.profiles] == ["sbi", "hdfc", "icici", "axis", "kotak", "generic"]
    assert rules.profiles[-1].signature == ()


# --- the LLM row locator --------------------------------------------------------------------------------------


def untabled_pdf() -> bytes:
    """A page of statement lines with no column header: only the row locator can find the rows."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=9)
    for text in (
        "Mini statement - Synthetic Co-operative Bank",
        "05/11/2026 UPI SWIGGY ORDER 450.00 Dr 12,000.00",
        "07/11/2026 SALARY CREDIT ACME 25,000.00 Cr 37,000.00",
        "Thank you for banking with us",
    ):
        pdf.cell(0, 6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    return bytes(pdf.output())


class Locator:
    """Returns what the mock locates plus one row whose amount was made up."""

    def __init__(self, extra: bool = True) -> None:
        self.extra = extra
        self.calls: list[str] = []

    def locate(self, task: str, text: str) -> dict[str, Any]:
        self.calls.append(task)
        found = MockLLMProvider().locate(task, text)
        if self.extra:
            day, thanks = text.index("05/11/2026"), text.index("Thank")
            found["rows"].append(
                {
                    "type": "DEBIT",
                    "date": {"value": "05/11/2026", "start": day, "end": day + 10},
                    # "999.00" is nowhere in the page: the row must go.
                    "amount": {"value": "999.00", "start": thanks, "end": thanks + 6},
                    "narration": None,
                    "balance": None,
                }
            )
        return found


def test_the_llm_only_locates_rows_and_made_up_amounts_are_dropped() -> None:
    locator = Locator()
    result = parse_pdf(untabled_pdf(), llm=locator)
    assert locator.calls == [LOCATE_TASK]
    assert [(r.txn_date.isoformat(), r.type, r.amount, r.balance) for r in result.rows] == [
        ("2026-11-05", "DEBIT", Decimal("450.00"), Decimal("12000.00")),
        ("2026-11-07", "CREDIT", Decimal("25000.00"), Decimal("37000.00")),
    ]
    assert result.rows[0].narration == "UPI SWIGGY ORDER" and result.rows[0].locator == "page=1&line=2"
    assert [(item["code"], item["dropped"]) for item in result.review] == [(LLM_ROWS_DROPPED, 1)]


def test_without_a_locator_a_page_without_a_table_is_unreadable() -> None:
    with pytest.raises(ImportFileError) as raised:
        parse_pdf(untabled_pdf())
    assert raised.value.status == 422


def test_an_llm_error_means_no_rows_not_a_crash() -> None:
    class Broken:
        def locate(self, task: str, text: str) -> dict[str, Any]:
            raise LLMError("provider down")

    with pytest.raises(ImportFileError):
        parse_pdf(untabled_pdf(), llm=Broken())


def test_spans_that_dont_match_the_text_are_dropped() -> None:
    class Shifted:
        def locate(self, task: str, text: str) -> dict[str, Any]:
            rows = MockLLMProvider().locate(task, text)["rows"]
            for row in rows:
                row["amount"] = {**row["amount"], "start": row["amount"]["start"] + 1}
            return {"rows": rows}

    with pytest.raises(ImportFileError):
        parse_pdf(untabled_pdf(), llm=Shifted())


def test_the_mock_locates_statement_rows_as_spans() -> None:
    text = "header\n05/11/2026 UPI SWIGGY ORDER 450.00 Dr 12,000.00\n"
    [row] = MockLLMProvider().locate(LOCATE_TASK, text)["rows"]
    assert row["type"] == "DEBIT"
    for key in ("date", "narration", "amount", "balance"):
        assert text[row[key]["start"] : row[key]["end"]] == row[key]["value"]
