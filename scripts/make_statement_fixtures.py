"""Write the synthetic PDF statements and the transaction SMS fixture used by the C2/C3/C5 tests.

    .venv/Scripts/python scripts/make_statement_fixtures.py      (Windows)
    .venv/bin/python scripts/make_statement_fixtures.py          (macOS/Linux)

Writes data/fixtures/statements/*.pdf (one per bank profile in config/ingest/pdf_profiles.yaml, plus one whose
printed closing balance doesn't match its rows, a password-protected one and a scan without text) and
data/fixtures/sms/bank_sms.json (transaction and non-transaction SMS from eight senders, each with what a correct
reading gives). Everything is synthetic: made-up customers, account numbers and references. Needs the dev
dependency fpdf2.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from fpdf import FPDF
from fpdf.enums import EncryptionMethod, XPos, YPos

REPO = Path(__file__).resolve().parents[1]
STATEMENTS = REPO / "data" / "fixtures" / "statements"
SMS = REPO / "data" / "fixtures" / "sms"
IST = timezone(timedelta(hours=5, minutes=30))
CREATED = datetime(2026, 11, 30, 18, 0, tzinfo=IST)
# The password of kotak_protected.pdf (synthetic; the tests type it).
PROTECTED_PASSWORD = "SYNTH-4411"


# --- money and dates ------------------------------------------------------------------------------------------


def inr(amount: Decimal, *, grouping: str = "indian") -> str:
    """1,10,000.00 (Indian grouping) or 110,000.00 (western)."""
    whole, paise = f"{amount:.2f}".split(".")
    if grouping == "western":
        return f"{int(whole):,}.{paise}"
    head, tail = whole[:-3], whole[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join([*groups, tail]) + f".{paise}"


@dataclass(frozen=True)
class Row:
    day: date
    narration: str
    amount: Decimal
    credit: bool = False
    ref: str = ""
    # A second narration line (the statement wraps it).
    more: str = ""


def d(text: str) -> date:
    return date.fromisoformat(text)


def m(text: str) -> Decimal:
    return Decimal(text)


# --- PDF writing ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Column:
    label: str
    width: float
    align: str = "L"


class Statement:
    def __init__(self, *, size: float = 8, ruled: bool = False) -> None:
        self.pdf = FPDF(orientation="P", unit="mm", format="A4")
        self.pdf.set_auto_page_break(False)
        self.pdf.set_creation_date(CREATED)
        self.pdf.set_margins(10, 10, 10)
        self.size = size
        self.ruled = ruled
        self.pdf.set_font("Helvetica", size=size)

    def page(self) -> None:
        self.pdf.add_page()
        self.pdf.set_font("Helvetica", size=self.size)

    def line(self, text: str, *, bold: bool = False) -> None:
        self.pdf.set_font("Helvetica", style="B" if bold else "", size=self.size + (2 if bold else 0))
        self.pdf.cell(0, 6, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.pdf.set_font("Helvetica", size=self.size)

    def gap(self, height: float = 3) -> None:
        self.pdf.ln(height)

    def row(self, columns: list[Column], cells: list[str], *, header: bool = False) -> None:
        if header:
            self.pdf.set_font("Helvetica", style="B", size=self.size)
        for column, text in zip(columns, cells, strict=True):
            self.pdf.cell(
                column.width,
                6,
                text,
                border=1 if self.ruled else 0,
                align=column.align,
                new_x=XPos.RIGHT,
                new_y=YPos.TOP,
            )
        self.pdf.ln(6)
        if header:
            self.pdf.set_font("Helvetica", size=self.size)

    def save(self, name: str, *, password: str | None = None) -> None:
        if password:
            self.pdf.set_encryption(
                owner_password=f"{password}-owner", user_password=password, encryption_method=EncryptionMethod.AES_128
            )
        STATEMENTS.mkdir(parents=True, exist_ok=True)
        self.pdf.output(str(STATEMENTS / name))
        print(f"wrote data/fixtures/statements/{name}")


def running(opening: Decimal, rows: list[Row]) -> list[Decimal]:
    balance, out = opening, []
    for row in rows:
        balance = balance + row.amount if row.credit else balance - row.amount
        out.append(balance)
    return out


# --- the statements -------------------------------------------------------------------------------------------


def sbi() -> None:
    """Two pages without rules, read by word position; the header repeats on page 2."""
    opening = m("52000.00")
    rows = [
        Row(d("2026-09-01"), "NEFT-ACME TECHNOLOGIES PVT LTD-SALARY", m("110000.00"), True, "NEFT00101"),
        Row(d("2026-09-03"), "UPI/DR/724512345678/KAMLA DEVI/RENT", m("22000.00"), ref="UPI00102"),
        Row(d("2026-09-06"), "UPI/DR/724598765432/SWIGGY/Food", m("486.00"), ref="UPI00103"),
        Row(d("2026-09-10"), "NACH/DEMO HOUSING FINANCE/HOME LOAN EMI", m("16400.00"), ref="NACH00104"),
        Row(d("2026-09-14"), "POS 4512XXXXXXXX8812 RELIANCE FRESH", m("2318.40"), ref="POS00105"),
        Row(d("2026-09-21"), "UPI/DR/725112233445/BLR FRESHMENU/Lunch", m("412.00"), ref="UPI00106"),
        Row(d("2026-09-27"), "ATM WDL SBI ATM KOTHRUD", m("4000.00"), ref="ATM00107"),
        Row(d("2026-10-01"), "NEFT-ACME TECHNOLOGIES PVT LTD-SALARY", m("110000.00"), True, "NEFT00108"),
        Row(d("2026-10-03"), "UPI/DR/727712345678/KAMLA DEVI/RENT", m("22000.00"), ref="UPI00109"),
        Row(d("2026-10-10"), "NACH/DEMO HOUSING FINANCE/HOME LOAN EMI", m("16400.00"), ref="NACH00110"),
        Row(d("2026-10-19"), "ELECTRICITY BILL MSEDCL BILLDESK", m("1730.00"), ref="BIL00111"),
        Row(d("2026-11-01"), "NEFT-ACME TECHNOLOGIES PVT LTD-SALARY", m("110000.00"), True, "NEFT00112"),
        Row(d("2026-11-03"), "UPI/DR/730412345678/KAMLA DEVI/RENT", m("22000.00"), ref="UPI00113"),
        Row(d("2026-11-10"), "NACH/DEMO HOUSING FINANCE/HOME LOAN EMI", m("16400.00"), ref="NACH00114"),
        Row(d("2026-11-22"), "UPI/CR/731255556666/AMAZON PAY/REFUND", m("899.00"), True, "UPI00115"),
    ]
    balances = running(opening, rows)
    columns = [
        Column("Txn Date", 22),
        Column("Value Date", 22),
        Column("Description", 66),
        Column("Ref No.", 22),
        Column("Debit", 19, "R"),
        Column("Credit", 19, "R"),
        Column("Balance", 20, "R"),
    ]
    doc = Statement()
    for page, chunk in enumerate((rows[:9], rows[9:]), 1):
        doc.page()
        doc.line("State Bank of India", bold=True)
        doc.line("Account Name : Synthetic Customer One")
        doc.line("Account Number : XXXXXXX8812")
        doc.line("Statement From : 01 Sep 2026 to 30 Nov 2026")
        if page == 1:
            doc.line(f"Opening Balance : Rs. {inr(opening)}")
        doc.gap()
        doc.row(columns, [c.label for c in columns], header=True)
        start = 0 if page == 1 else 9
        for index, row in enumerate(chunk, start):
            when = f"{row.day.day:02d} {row.day:%b %Y}"
            amount = inr(row.amount)
            doc.row(
                columns,
                [when, when, row.narration, row.ref, "" if row.credit else amount, amount if row.credit else "",
                 inr(balances[index])],
            )  # fmt: skip
        doc.gap()
        if page == 2:
            doc.line(f"Closing Balance : Rs. {inr(balances[-1])}")
            doc.line("This is a computer generated statement and does not require a signature.")
        doc.line(f"Page {page} of 2")
    doc.save("sbi_statement.pdf")


def _ruled_hdfc(name: str, account: str, opening: Decimal, rows: list[Row], printed_closing: Decimal) -> None:
    columns = [
        Column("Date", 15),
        Column("Narration", 62),
        Column("Chq./Ref.No.", 27),
        Column("Value Dt", 15),
        Column("Withdrawal Amt.", 24, "R"),
        Column("Deposit Amt.", 23, "R"),
        Column("Closing Balance", 24, "R"),
    ]
    balances = running(opening, rows)
    doc = Statement(size=7.5, ruled=True)
    doc.page()
    doc.line("HDFC BANK Ltd.", bold=True)
    doc.line("Statement of account")
    doc.line(f"Account No : {account}")
    doc.line("Synthetic Customer Two")
    doc.gap()
    doc.row(columns, [c.label for c in columns], header=True)
    for row, balance in zip(rows, balances, strict=True):
        when = f"{row.day:%d/%m/%y}"
        amount = inr(row.amount, grouping="western")
        doc.row(
            columns,
            [when, row.narration, row.ref, when, "" if row.credit else amount, amount if row.credit else "",
             inr(balance, grouping="western")],
        )  # fmt: skip
    doc.gap()
    doc.line(f"Opening Balance : {inr(opening, grouping='western')}")
    doc.line(f"Closing Balance : {inr(printed_closing, grouping='western')}")
    doc.line("Generated On: 30/11/26")
    doc.save(name)


HDFC_ROWS = [
    Row(d("2026-10-01"), "NEFT CR-GLOBEX SOLUTIONS-SALARY", m("85000.00"), True, "0000NEFT9102"),
    Row(d("2026-10-04"), "UPI-ZOMATO-zomato@hdfcbank-727800013333", m("640.00"), ref="0000727800013333"),
    Row(d("2026-10-05"), "ACH D- TP ACH ICICI PRU-LIFE PREMIUM", m("2500.00"), ref="0000ACH77102"),
    Row(d("2026-10-16"), "UPI-BIGBASKET-bigbasket@hdfcbank-728800014444", m("1845.50"), ref="0000728800014444"),
    Row(d("2026-10-20"), "UPI-NETFLIX-netflix@icici-729300015555", m("649.00"), ref="0000729300015555"),
    Row(d("2026-11-01"), "NEFT CR-GLOBEX SOLUTIONS-SALARY", m("85000.00"), True, "0000NEFT9103"),
    Row(d("2026-11-05"), "ACH D- TP ACH ICICI PRU-LIFE PREMIUM", m("2500.00"), ref="0000ACH77103"),
    Row(d("2026-11-13"), "UPI-UBER INDIA-uber@axisbank-731200016666", m("287.60"), ref="0000731200016666"),
    Row(d("2026-11-20"), "UPI-NETFLIX-netflix@icici-732400017777", m("649.00"), ref="0000732400017777"),
    Row(d("2026-11-26"), "IMPS-P2A-ANITA SHARMA-FAMILY SUPPORT", m("6000.00"), ref="0000IMPS88102"),
]


def hdfc() -> None:
    """A ruled table, read cell by cell."""
    opening = m("15000.00")
    _ruled_hdfc("hdfc_statement.pdf", "50100XXXXX6630", opening, HDFC_ROWS, running(opening, HDFC_ROWS)[-1])


def hdfc_mismatch() -> None:
    """The printed closing balance includes a ₹2,499 debit that isn't in the table: needs review."""
    opening = m("15000.00")
    rows = HDFC_ROWS[:6]
    _ruled_hdfc("hdfc_mismatch.pdf", "50100XXXXX6631", opening, rows, running(opening, rows)[-1] - m("2499.00"))


def icici() -> None:
    """A ruled e-statement table with dd-mm-yyyy dates."""
    opening = m("30500.00")
    rows = [
        Row(d("2026-10-01"), "NEFT-INITECH LABS-SALARY", m("72000.00"), True),
        Row(d("2026-10-04"), "UPI/SWIGGY/swiggy@icici/Payment", m("318.00")),
        Row(d("2026-10-05"), "BIL/ONL/000777/AIRTEL POSTPAID", m("799.00")),
        Row(d("2026-10-18"), "MMT/IMPS/729112345678/MOM/FAMILY", m("3000.00")),
        Row(d("2026-11-01"), "NEFT-INITECH LABS-SALARY", m("72000.00"), True),
        Row(d("2026-11-05"), "BIL/ONL/000888/AIRTEL POSTPAID", m("799.00")),
        Row(d("2026-11-21"), "ATM/CASH WDL/ICICI ATM BANER", m("2000.00")),
    ]
    columns = [
        Column("Date", 20),
        Column("Particulars", 74),
        Column("Chq.No.", 18),
        Column("Withdrawals", 26, "R"),
        Column("Deposits", 26, "R"),
        Column("Balance", 26, "R"),
    ]
    balances = running(opening, rows)
    doc = Statement(ruled=True)
    doc.page()
    doc.line("ICICI Bank", bold=True)
    doc.line("Detailed Statement - SYNTHETIC CUSTOMER THREE")
    doc.line("Account Number XXXXXXXX5520")
    doc.line(f"Opening Balance: {inr(opening)}")
    doc.gap()
    doc.row(columns, [c.label for c in columns], header=True)
    for row, balance in zip(rows, balances, strict=True):
        amount = inr(row.amount)
        doc.row(
            columns,
            [f"{row.day:%d-%m-%Y}", row.narration, "-", "" if row.credit else amount, amount if row.credit else "",
             inr(balance)],
        )  # fmt: skip
    doc.gap()
    doc.line(f"Closing Balance: {inr(balances[-1])}")
    doc.save("icici_statement.pdf")


def axis() -> None:
    """No rules; balances with a Cr suffix; opening, total and closing as table rows."""
    opening = m("500.00")
    rows = [
        Row(d("2026-10-01"), "NEFT/N123456/HOOLI INDIA/SALARY", m("64000.00"), True),
        Row(d("2026-10-02"), "UPI/P2M/727512340000/PHONEPE RECHARGE", m("399.00")),
        Row(d("2026-10-07"), "ECS/BAJAJ FINANCE LTD/EMI", m("3500.00")),
        Row(d("2026-10-15"), "UPI/P2M/728812340000/ZOMATO LTD/FOOD", m("280.00")),
        Row(d("2026-11-01"), "NEFT/N223456/HOOLI INDIA/SALARY", m("64000.00"), True),
        Row(d("2026-11-07"), "ECS/BAJAJ FINANCE LTD/EMI", m("3500.00")),
        Row(d("2026-11-19"), "POS/AMAZON RETAIL/BLR", m("1499.00")),
    ]
    columns = [
        Column("Tran Date", 22),
        Column("Chq No", 16),
        Column("Particulars", 76),
        Column("Debit", 24, "R"),
        Column("Credit", 24, "R"),
        Column("Balance", 28, "R"),
    ]
    balances = running(opening, rows)
    doc = Statement()
    doc.page()
    doc.line("Axis Bank Limited", bold=True)
    doc.line("Name : SYNTHETIC CUSTOMER FOUR")
    doc.line("Account No : 917010XXXXXX7731")
    doc.line("Statement of Account for the period 01-10-2026 to 30-11-2026")
    doc.gap()
    doc.row(columns, [c.label for c in columns], header=True)
    doc.row(columns, ["", "", "OPENING BALANCE", "", "", f"{inr(opening, grouping='western')} Cr"])
    for row, balance in zip(rows, balances, strict=True):
        amount = inr(row.amount, grouping="western")
        doc.row(
            columns,
            [f"{row.day:%d-%m-%Y}", "", row.narration, "" if row.credit else amount, amount if row.credit else "",
             f"{inr(balance, grouping='western')} Cr"],
        )  # fmt: skip
    debits = sum((r.amount for r in rows if not r.credit), Decimal(0))
    credits = sum((r.amount for r in rows if r.credit), Decimal(0))
    doc.row(
        columns,
        ["", "", "TRANSACTION TOTAL", inr(debits, grouping="western"), inr(credits, grouping="western"), ""],
    )
    doc.row(columns, ["", "", "CLOSING BALANCE", "", "", f"{inr(balances[-1], grouping='western')} Cr"])
    doc.gap()
    doc.line("Unless the constituent notifies the bank immediately of any discrepancy the statement will be correct")
    doc.save("axis_statement.pdf")


KOTAK_COLUMNS = [
    Column("Date", 22),
    Column("Narration", 76),
    Column("Chq/Ref No", 22),
    Column("Withdrawal (Dr)", 24, "R"),
    Column("Deposit (Cr)", 22, "R"),
    Column("Balance", 24, "R"),
]


def _kotak(name: str, account: str, opening: Decimal, rows: list[Row], password: str | None = None) -> None:
    balances = running(opening, rows)
    doc = Statement()
    doc.page()
    doc.line("Kotak Mahindra Bank", bold=True)
    doc.line("Account Statement")
    doc.line(f"Account No. {account}")
    doc.line("Period: 01-10-2026 to 30-11-2026")
    doc.line(f"Opening Balance: {inr(opening)}")
    doc.gap()
    doc.row(KOTAK_COLUMNS, [c.label for c in KOTAK_COLUMNS], header=True)
    for row, balance in zip(rows, balances, strict=True):
        amount = inr(row.amount)
        doc.row(
            KOTAK_COLUMNS,
            [f"{row.day:%d-%m-%Y}", row.narration, row.ref, "" if row.credit else amount, amount if row.credit else "",
             inr(balance)],
        )  # fmt: skip
        if row.more:
            doc.row(KOTAK_COLUMNS, ["", row.more, "", "", "", ""])
    doc.gap()
    doc.line(f"Closing Balance: {inr(balances[-1])}")
    doc.line("This is a computer generated statement.")
    doc.save(name, password=password)


def kotak() -> None:
    """No rules; one narration wraps on to a second line."""
    rows = [
        Row(d("2026-10-01"), "NEFT INWARD-WAYNE ENTERPRISES-SALARY", m("58000.00"), True, "NEFTIN0101"),
        Row(d("2026-10-03"), "UPI/RENT/landlord@okaxis/OCT RENT", m("18000.00"), ref="UPI0102"),
        Row(d("2026-10-12"), "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION", m("119.00"), ref="UPI0103"),
        Row(d("2026-10-21"), "UPI/DR/729900001234/SYNTHETIC CLINIC", m("650.00"), ref="UPI0104",
            more="CONSULTATION FEE DR MEHTA"),
        Row(d("2026-11-01"), "NEFT INWARD-WAYNE ENTERPRISES-SALARY", m("58000.00"), True, "NEFTIN0105"),
        Row(d("2026-11-03"), "UPI/RENT/landlord@okaxis/NOV RENT", m("18000.00"), ref="UPI0106"),
        Row(d("2026-11-12"), "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION", m("119.00"), ref="UPI0107"),
    ]  # fmt: skip
    _kotak("kotak_statement.pdf", "1234XXXX4410", m("2000.00"), rows)


def kotak_protected() -> None:
    """The same layout behind a password (AES-128)."""
    rows = [
        Row(d("2026-11-01"), "NEFT INWARD-WAYNE ENTERPRISES-SALARY", m("58000.00"), True, "NEFTIN0201"),
        Row(d("2026-11-04"), "UPI/DR/730400004321/BLR FRESHMENU/LUNCH", m("410.00"), ref="UPI0202"),
        Row(d("2026-11-09"), "UPI/DR/730900004322/DEMO KIRANA STORE", m("1260.00"), ref="UPI0203"),
    ]
    _kotak("kotak_protected.pdf", "1234XXXX4411", m("5000.00"), rows, PROTECTED_PASSWORD)


def generic() -> None:
    """A bank without a profile: one signed amount column with a Dr/Cr type column, ISO dates."""
    opening = m("5000.00")
    rows = [
        Row(d("2026-10-01"), "SALARY UMBRELLA CORP", m("50000.00"), True),
        Row(d("2026-10-05"), "UPI-SWIGGY-swiggy@icici", m("450.00")),
        Row(d("2026-10-07"), "METRO CARD RECHARGE", m("300.00")),
        Row(d("2026-11-01"), "SALARY UMBRELLA CORP", m("50000.00"), True),
        Row(d("2026-11-09"), "RENT NOVEMBER", m("15000.00")),
        Row(d("2026-11-30"), "INTEREST CREDIT", m("212.00"), True),
    ]
    columns = [Column("Date", 26), Column("Description", 90), Column("Amount", 26, "R"), Column("Type", 18, "R"),
               Column("Balance", 30, "R")]  # fmt: skip
    balances = running(opening, rows)
    doc = Statement()
    doc.page()
    doc.line("Statement of account", bold=True)
    doc.line("Customer: Synthetic Customer Five")
    doc.line("Account: XXXX9090")
    doc.line(f"Opening balance {inr(opening)}")
    doc.gap()
    doc.row(columns, [c.label for c in columns], header=True)
    for row, balance in zip(rows, balances, strict=True):
        doc.row(
            columns, [row.day.isoformat(), row.narration, inr(row.amount), "CR" if row.credit else "DR", inr(balance)]
        )
    doc.gap()
    doc.line(f"Closing balance {inr(balances[-1])}")
    doc.save("generic_statement.pdf")


def scanned() -> None:
    """A "scan": shapes only, no text layer."""
    doc = Statement()
    doc.page()
    for top in range(20, 260, 8):
        doc.pdf.rect(12, top, 120 + (top % 5) * 10, 3, style="F")
    doc.save("scanned_statement.pdf")


# --- the SMS --------------------------------------------------------------------------------------------------


def at(day: str, clock: str = "10:15") -> str:
    return datetime.fromisoformat(f"{day}T{clock}:00").replace(tzinfo=IST).isoformat()


def txn(sender: str, body: str, received: str, kind: str, amount: str, day: str, account: str) -> dict[str, Any]:
    return {
        "sender": sender,
        "body": body,
        "received_at": received,
        "expected": {"type": kind, "amount": amount, "date": day, "account": account},
    }


def other(sender: str, body: str, received: str) -> dict[str, Any]:
    return {"sender": sender, "body": body, "received_at": received, "expected": None}


def ddmmyy(day: str, sep: str = "-") -> str:
    value = date.fromisoformat(day)
    return f"{value:%d}{sep}{value:%m}{sep}{value:%y}"


def mon(day: str) -> str:
    return f"{date.fromisoformat(day):%d%b%y}"


def hdfc_sms() -> list[dict[str, Any]]:
    s = "VM-HDFCBK"
    out = []

    def sent(day: str, amount: str, to: str, ref: str) -> None:
        value = date.fromisoformat(day)
        body = (f"Sent Rs.{amount}\nFrom HDFC Bank A/C *7788\nTo {to}\nOn {value:%d/%m/%y}\nRef {ref}\nNot You?\n"
                "Call 18002586161/SMS BLOCK UPI to 7308080808")  # fmt: skip
        out.append(txn(s, body, at(day), "DEBIT", amount.replace(",", ""), day, "7788"))

    def salary(day: str, balance: str) -> None:
        on = f"{date.fromisoformat(day):%d-%b-%y}".upper()
        body = (
            f"Update! INR 85,000.00 deposited in HDFC Bank A/c XX7788 on {on} for NEFT Cr-GLOBEX SOLUTIONS-SALARY."
            f"Avl bal INR {balance}. Cheque deposits in A/C are subject to clearing"
        )
        out.append(txn(s, body, at(day, "09:05"), "CREDIT", "85000.00", day, "7788"))

    salary("2026-09-01", "97,000.00")
    sent("2026-09-02", "520.00", "ZOMATO", "624500001111")
    for day in ("2026-07-05", "2026-08-05", "2026-09-05", "2026-10-05", "2026-11-05", "2026-12-05"):
        sent(day, "99.00", "JIOSAAVN", f"6{day[5:7]}{day[8:10]}00009999")
    salary("2026-10-01", "1,75,441.00")
    sent("2026-10-08", "760.00", "ZOMATO", "627800003333")
    sent("2026-10-15", "1,245.00", "BIGBASKET", "628800004444")
    sent("2026-10-20", "649.00", "NETFLIX", "629300005555")
    salary("2026-11-01", "2,55,287.00")
    sent("2026-11-12", "312.40", "UBER INDIA", "631200006666")
    sent("2026-11-20", "649.00", "NETFLIX", "632400007777")
    salary("2026-12-01", "3,30,112.60")
    sent("2026-12-20", "649.00", "NETFLIX", "635400008888")
    out.append(
        txn(
            s,
            "Spent Rs.2,340.00 On HDFC Bank Card 5678 At MYNTRA DESIGNS On 2026-12-06:18:22:10.Not You? To "
            "Block+Reissue Call 18002586161/SMS BLOCK CC 5678 to 7308080808",
            at("2026-12-06", "18:22"),
            "DEBIT",
            "2340.00",
            "2026-12-06",
            "5678",
        )
    )
    out += [
        other(s, "482913 is the OTP for txn of INR 1,245.00 at BIGBASKET on HDFC Bank card ending 5678. Valid till "
                 "10:42. Do not share OTP for security reasons", at("2026-10-15", "10:12")),
        other(s, "Alert: Rs.649.00 will be debited from HDFC Bank A/C *7788 on 20-12-26 towards NETFLIX e-mandate. "
                 "To cancel, visit hdfcbank.com/emandate", at("2026-12-17")),
        other(s, "Dear Customer, you are pre-approved for an HDFC Bank Personal Loan of Rs 5,00,000. Apply now: "
                 "hdfcbank.com/pl T&C", at("2026-11-08")),
        other(s, "Avl bal in HDFC Bank A/c XX7788 is INR 2,46,825.60 as on 30-NOV-26", at("2026-11-30", "21:00")),
    ]  # fmt: skip
    return out


def sbi_sms() -> list[dict[str, Any]]:
    u, b = "AD-SBIUPI", "AX-SBIINB"
    out = []

    def upi(day: str, amount: str, to: str, ref: str) -> None:
        body = (
            f"Dear UPI user A/C X4521 debited by {amount} on date {mon(day)} trf to {to} Refno {ref}. "
            "If not u? call 1800111109. -SBI"
        )
        out.append(txn(u, body, at(day), "DEBIT", f"{Decimal(amount):.2f}", day, "4521"))

    upi("2026-09-05", "450.0", "SWIGGY", "624598765432")
    upi("2026-09-18", "389.0", "BLR FRESHMENU", "625112233445")
    upi("2026-12-07", "2000.0", "RAMESH KUMAR", "634112349999")
    for day in ("2026-09-24", "2026-10-24", "2026-11-24", "2026-12-24"):
        upi(day, "130.0", "GOOGLE ONE", f"6{day[5:7]}{day[8:10]}77001234")
    out.append(
        txn(b, "Dear Customer, Rs.5000 withdrawn at SBI ATM PUNE from A/cX4521 on 25Sep26 Transaction Number 7007. "
               "Available Balance Rs.106710.50. If not you, call 1800111109 -SBI", at("2026-09-25", "19:40"),
            "DEBIT", "5000.00", "2026-09-25", "4521")
    )  # fmt: skip
    out.append(
        txn(b, "Your A/C XXXXX4521 Credited INR 1,10,000.00 on 01/11/26 -Deposit by transfer from ACME TECHNOLOGIES "
               "PVT LTD. Avl Bal INR 2,84,518.50-SBI", at("2026-11-01", "09:30"), "CREDIT", "110000.00",
            "2026-11-01", "4521")
    )  # fmt: skip
    out.append(
        txn(b, "Your A/C XXXXX4521 has a debit by NACH of Rs 14,200.00 on 10/11/26 towards HDFC BANK LTD CAR LOAN. "
               "Avl Bal Rs 2,44,933.50-SBI", at("2026-11-10", "07:10"), "DEBIT", "14200.00", "2026-11-10", "4521")
    )  # fmt: skip
    out.append(
        txn(u, "Dear SBI UPI User, ur A/cX4521 credited by Rs1299 on 22Nov26 by AMAZON PAY (Ref no 631255556666)",
            at("2026-11-22", "16:02"), "CREDIT", "1299.00", "2026-11-22", "4521")
    )  # fmt: skip
    out += [
        other(b, "OTP for online purchase of Rs. 2,499.00 at FLIPKART thru State Bank Debit Card ending 3001 is "
                 "774411. Do not share this with anyone.", at("2026-10-11")),
        other(b, "Get instant Personal Loan up to Rs.5,00,000 in your SBI account. Pre-approved offer! Apply on YONO. "
                 "T&C apply", at("2026-10-20")),
        other(u, "Dear SBI UPI User, your UPI txn of Rs 500.00 to ramesh@oksbi has failed. Amount if debited will be "
                 "reversed within 48 hours.", at("2026-11-15")),
    ]  # fmt: skip
    return out


def icici_sms() -> list[dict[str, Any]]:
    s = "JD-ICICIB"
    out = [
        txn(s, "ICICI Bank Acct XX611 debited for Rs 450.00 on 04-Nov-26; SWIGGY credited. UPI:630811112222. Call "
               "18002662 for dispute. SMS BLOCK 611 to 9215676766.", at("2026-11-04", "13:10"), "DEBIT", "450.00",
            "2026-11-04", "611"),
        txn(s, "Dear Customer, Acct XX611 is credited with Rs 72,000.00 on 01-Nov-26 from INITECH LABS. "
               "UPI:630100001111-ICICI Bank.", at("2026-11-01", "08:45"), "CREDIT", "72000.00", "2026-11-01", "611"),
        txn(s, "INR 1,499.00 spent using ICICI Bank Card XX9001 on 09-Nov-26 on AMAZON. Avl Limit: INR 1,48,501.00. "
               "If not you, call 1800 2662/SMS BLOCK 9001 to 9215676766", at("2026-11-09", "21:30"), "DEBIT",
            "1499.00", "2026-11-09", "9001"),
        txn(s, "INR 3,250.00 spent using ICICI Bank Card XX9001 on 28-Nov-26 on CROMA RETAIL. Avl Limit: INR "
               "1,45,251.00. If not you, call 1800 2662/SMS BLOCK 9001 to 9215676766", at("2026-11-28", "17:05"),
            "DEBIT", "3250.00", "2026-11-28", "9001"),
        txn(s, "INR 899.00 spent using ICICI Bank Card XX9001 on 14-Dec-26 on BOOKMYSHOW. Avl Limit: INR 1,44,352.00. "
               "If not you, call 1800 2662/SMS BLOCK 9001 to 9215676766", at("2026-12-14", "20:15"), "DEBIT",
            "899.00", "2026-12-14", "9001"),
        other(s, "Your transaction of INR 12,000.00 on ICICI Bank Credit Card XX9001 at CROMA has been declined due "
                 "to insufficient credit limit.", at("2026-11-27")),
        other(s, "ICICI Bank Credit Card XX9001: Total amount due INR 4,197.00 is due on 15-Dec-26. Pay now via "
                 "iMobile.", at("2026-12-01")),
        other(s, "Dear Customer, 551203 is the OTP for your transaction of INR 3,250.00 at CROMA RETAIL on ICICI Bank "
                 "Card XX9001. OTPs are SECRET. Do not disclose it to anyone.", at("2026-11-28", "17:03")),
    ]  # fmt: skip
    return out


def axis_sms() -> list[dict[str, Any]]:
    s = "VK-AXISBK"
    out = []

    def debit(day: str, amount: str, info: str, clock: str = "14:22:10") -> None:
        body = (f"INR {amount} debited\nA/c no. XX3344\n{ddmmyy(day)}, {clock}\n{info}\nNot you? SMS BLOCKUPI Cust "
                "ID to 919951860002\nAxis Bank")  # fmt: skip
        out.append(txn(s, body, at(day, clock[:5]), "DEBIT", amount.replace(",", ""), day, "3344"))

    def credit(day: str, amount: str, info: str, balance: str) -> None:
        body = (
            f"INR {amount} credited\nA/c no. XX3344\n{ddmmyy(day)}, 09:01:15 IST\n{info}\nAvl Bal-INR {balance}\n"
            "Axis Bank"
        )
        out.append(txn(s, body, at(day, "09:01"), "CREDIT", amount.replace(",", ""), day, "3344"))

    debit("2026-10-02", "399.00", "UPI/P2M/627512340000/PHONEPE RECHARGE")
    credit("2026-11-01", "64000.00", "NEFT/N223456/HOOLI INDIA/SALARY", "124321.00")
    credit("2026-12-01", "64000.00", "NEFT/N323456/HOOLI INDIA/SALARY", "182822.00")
    debit("2026-12-02", "199.00", "UPI/P2M/635612340000/AUDIBLE", "08:00:01")
    debit("2026-12-11", "1,180.00", "UPI/P2M/636112340000/DEMO PHARMACY")
    out += [
        other(s, "Axis Bank: Shop on Flipkart & get 10% cashback up to Rs.1,500 with your Axis Bank Credit Card. "
                 "Offer valid till 31-12-26. T&C apply", at("2026-12-03")),
        other(s, "OTP 229104 for INR 1,180.00 txn at DEMO PHARMACY on Axis Bank card XX3344. Valid for 3 mins. Never "
                 "share OTP with anyone. -Axis Bank", at("2026-12-11", "14:20")),
    ]  # fmt: skip
    return out


def kotak_sms() -> list[dict[str, Any]]:
    s = "BZ-KOTAKB"
    out = []

    def sent(day: str, amount: str, vpa: str, ref: str) -> None:
        body = (f"Sent Rs.{amount} from Kotak Bank AC X9012 to {vpa} on {ddmmyy(day)}.UPI Ref {ref}. Not you, "
                "https://kotak.com/KBANKT/Fraud")  # fmt: skip
        out.append(txn(s, body, at(day), "DEBIT", amount.replace(",", ""), day, "9012"))

    for day in ("2026-06-12", "2026-07-12", "2026-08-12", "2026-09-12", "2026-10-12", "2026-11-12"):
        sent(day, "119.00", "spotify@ybl", f"62{day[5:7]}{day[8:10]}340004")
    sent("2026-12-12", "139.00", "spotify@ybl", "635212340004")
    sent("2026-10-03", "18,000.00", "landlord@okaxis", "627612340002")
    sent("2026-11-16", "410.00", "freshmenu@ybl", "632012340009")
    out.append(
        txn(s, "Received Rs.58,000.00 in your Kotak Bank AC X9012 from WAYNE ENTERPRISES on 01-12-26.UPI Ref:"
               "633512340001.", at("2026-12-01", "09:40"), "CREDIT", "58000.00", "2026-12-01", "9012")
    )  # fmt: skip
    out += [
        other(s, "482201 is the OTP to make a payment of Rs.2,000.00 to AMAZON from Kotak Bank. OTP valid for 5 mins. "
                 "DO NOT SHARE it with anyone. -Kotak Bank", at("2026-11-21")),
        other(s, "ramesh@okaxis has requested money of Rs.1,500.00 on Kotak Bank UPI. Approve only if you know them.",
              at("2026-12-04")),
    ]  # fmt: skip
    return out


def paytm_sms() -> list[dict[str, Any]]:
    s = "VM-PAYTMB"
    out = []
    balance = Decimal("12000.00")

    def paid(day: str, amount: str, to: str, ref: str, clock: str = "10:15") -> None:
        nonlocal balance
        balance -= Decimal(amount.replace(",", ""))
        body = (f"Paid Rs.{amount} to {to} from Paytm Payments Bank a/c XX2210. UPI Ref: {ref}. Updated Bal: "
                f"Rs.{inr(balance)}")  # fmt: skip
        out.append(txn(s, body, at(day, clock), "DEBIT", amount.replace(",", ""), day, "2210"))

    def received(day: str, amount: str, sender: str, ref: str) -> None:
        nonlocal balance
        balance += Decimal(amount.replace(",", ""))
        body = (f"Received Rs.{amount} from {sender} in your Paytm Payments Bank a/c XX2210. UPI Ref: {ref}. "
                f"Updated Bal: Rs.{inr(balance)}")  # fmt: skip
        out.append(txn(s, body, at(day, "12:00"), "CREDIT", amount.replace(",", ""), day, "2210"))

    for day in ("2026-06-03", "2026-07-03", "2026-08-03", "2026-09-03"):
        paid(day, "1,499.00", "CULT FIT", f"62{day[5:7]}{day[8:10]}551100", "07:30")
    paid("2026-10-14", "180.00", "CHAI POINT", "628711112222")
    received("2026-11-05", "2,000.00", "RAMESH KUMAR", "630911113333")
    paid("2026-11-18", "245.00", "OLA CABS", "632211114444")
    paid("2026-12-09", "560.00", "DEMO KIRANA STORE", "634311115555")
    received("2026-12-15", "1,200.00", "ANITA SHARMA", "634911117777")
    paid("2026-12-22", "320.00", "CHAI POINT", "635611116666")
    out += [
        other(s, "Payment of Rs.350.00 to Chai Point failed. Money, if debited, will be refunded to your Paytm "
                 "Payments Bank a/c XX2210 within 3 working days.", at("2026-10-13")),
        other(s, "Recharge your mobile with Paytm & win cashback up to Rs.100! Use code SAVE100. T&C apply.",
              at("2026-11-02")),
        other(s, "Your OTP for Paytm login is 118922. Don't share it with anyone - Paytm Payments Bank",
              at("2026-12-09", "10:10")),
    ]  # fmt: skip
    return out


def pnb_sms() -> list[dict[str, Any]]:
    s = "AX-PNBSMS"
    out = [
        txn(s, f"A/c XX5501 debited INR 1,200.00 Dt {ddmmyy('2026-11-03')} 13:22:01 thru UPI:630712345678. Bal INR "
               "22,800.00 Not u?Fwd this SMS to 9264092640 to block UPI.-PNB", at("2026-11-03", "13:22"), "DEBIT",
            "1200.00", "2026-11-03", "5501"),
        txn(s, f"A/c XX5501 credited INR 30,000.00 Dt {ddmmyy('2026-11-01')} 10:00:01 thru NEFT. Bal INR 34,000.00 "
               "-PNB", at("2026-11-01", "10:00"), "CREDIT", "30000.00", "2026-11-01", "5501"),
        txn(s, f"A/c XX5501 debited INR 2,750.00 Dt {ddmmyy('2026-11-19')} 18:40:12 thru UPI:632312345678. Bal INR "
               "20,050.00 Not u?Fwd this SMS to 9264092640 to block UPI.-PNB", at("2026-11-19", "18:40"), "DEBIT",
            "2750.00", "2026-11-19", "5501"),
        txn(s, f"A/c XX5501 credited INR 30,000.00 Dt {ddmmyy('2026-12-01')} 10:00:03 thru NEFT. Bal INR 50,050.00 "
               "-PNB", at("2026-12-01", "10:00"), "CREDIT", "30000.00", "2026-12-01", "5501"),
        txn(s, f"A/c XX5501 debited INR 640.00 Dt {ddmmyy('2026-12-07')} 09:12:44 thru UPI:634112345678. Bal INR "
               "49,410.00 Not u?Fwd this SMS to 9264092640 to block UPI.-PNB", at("2026-12-07", "09:12"), "DEBIT",
            "640.00", "2026-12-07", "5501"),
        other(s, "Your PNB Credit Card bill of Rs.12,450.00 is due on 15-12-26. Pay now to avoid late fee.",
              at("2026-12-05")),
        other(s, "PNB: 662190 is your OTP for UPI PIN reset. Do not share it with anyone.", at("2026-11-25")),
    ]  # fmt: skip
    return out


def bob_sms() -> list[dict[str, Any]]:
    s = "CP-BOBTXN"
    out = []
    balance = Decimal("9970.00")

    def debit(day: str, amount: str, vpa: str, ref: str, clock: str = "20:11:42") -> None:
        nonlocal balance
        balance -= Decimal(amount)
        value = date.fromisoformat(day)
        body = (f"Rs.{amount} Dr. from A/C XXXXXX7120 and Cr. to {vpa}. Ref:{ref}. AvlBal:Rs{balance:.2f}"
                f"({value:%Y:%m:%d} {clock}). Not you? Call 18005700-BOB")  # fmt: skip
        out.append(txn(s, body, at(day, clock[:5]), "DEBIT", f"{Decimal(amount):.2f}", day, "7120"))

    for day in ("2026-07-09", "2026-08-09", "2026-09-09", "2026-10-09", "2026-11-09"):
        debit(day, "149", "epaper.subscription@okhdfcbank", f"6{day[5:7]}{day[8:10]}20001234", "07:00:05")
    debit("2026-11-14", "180", "zomato@hdfcbank", "631911112222")
    balance += Decimal("25000")
    out.append(
        txn(s, f"Rs.25000 Credited to A/c ...7120 thru NEFT UTR SBIN226305123456 by SYNTHETIC EMPLOYER on 01-12-26. "
               f"Total Bal:Rs.{balance:.2f}CR. Avlbl Amt:Rs.{balance:.2f}(01-12-2026 10:05:32) - Bank of Baroda",
            at("2026-12-01", "10:05"), "CREDIT", "25000.00", "2026-12-01", "7120")
    )  # fmt: skip
    debit("2026-12-20", "260", "swiggy@icici", "635411113333")
    out += [
        other(s, "Bank of Baroda: Get a Car Loan at attractive rates! Offer for a limited period. Visit "
                 "bankofbaroda.in T&C", at("2026-10-01")),
        other(s, "Dear Customer, 410077 is the OTP for your Baroda Connect login. Do not share it with anyone.",
              at("2026-11-20")),
    ]  # fmt: skip
    return out


def unrelated_sms() -> list[dict[str, Any]]:
    return [
        other("VM-SWIGGY", "Your Swiggy order #48121 is out for delivery. Track it in the app.",
              at("2026-11-07", "20:10")),
        other("JM-MSEDCL", "Your electricity bill of Rs 1,840 for consumer no 170012345678 is generated. Due date "
                           "25-11-26. Pay on mahadiscom.in", at("2026-11-10")),
        other("JX-JIOINF", "Recharge now with Rs.299 plan & get 2GB/day. Click jio.com/r", at("2026-11-12")),
        other("VM-AMAZON", "Your Amazon order of 1 item has been shipped and will arrive by Thursday.",
              at("2026-11-20", "11:00")),
        other("VM-DELHIV", "Your parcel AWB 778812 is out for delivery today.", at("2026-11-21", "09:30")),
        other("AD-BLINKT", "Flat 50% off on your first order! Use code NEW50. T&C", at("2026-12-02")),
        other("VM-IRCTCI", "PNR 4512367890: Train 12127 confirmed, coach B2 seat 45.", at("2026-12-08")),
        other("VM-HDFCBK", "Your HDFC Bank NetBanking password was changed on 12-11-26. If not you, call 18002586161.",
              at("2026-11-12", "22:00")),
    ]  # fmt: skip


def write_sms() -> None:
    messages = [
        *hdfc_sms(), *sbi_sms(), *icici_sms(), *axis_sms(), *kotak_sms(), *paytm_sms(), *pnb_sms(), *bob_sms(),
        *unrelated_sms(),
    ]  # fmt: skip
    messages.sort(key=lambda item: (item["received_at"], item["sender"], item["body"]))
    SMS.mkdir(parents=True, exist_ok=True)
    body = {
        "note": "Synthetic bank and UPI SMS for the C3 tests (scripts/make_statement_fixtures.py). `expected` is what "
        "a correct reading gives (null: not a transaction); POST /imports/sms takes sender, body and received_at.",
        "messages": messages,
    }
    path = SMS / "bank_sms.json"
    path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    transactions = sum(1 for item in messages if item["expected"])
    print(f"wrote data/fixtures/sms/bank_sms.json ({len(messages)} SMS, {transactions} transactions)")


def main() -> None:
    sbi()
    hdfc()
    hdfc_mismatch()
    icici()
    axis()
    kotak()
    kotak_protected()
    generic()
    scanned()
    write_sms()


if __name__ == "__main__":
    main()
