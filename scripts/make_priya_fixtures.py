"""Write the synthetic "Priya" persona (docs/COACH_BUILD_PLAN.md section 5) into data/fixtures/priya/.

    .venv/Scripts/python scripts/make_priya_fixtures.py      (Windows)
    .venv/bin/python scripts/make_priya_fixtures.py          (macOS/Linux)

Priya is made up: her name, number, employer, landlord, accounts and references are synthetic. Files:
- hdfc_statement.pdf: her HDFC salary account, 12 months (Nov 2025 to Oct 2026), a ruled table over several pages
  (also the C10 "12-month PDF imports in under 10 s" check);
- sbi_statement.csv: her SBI account, May to Oct 2026 (the BLR*FRESHMENU lunches, the gym that stopped in July and
  Prime Video, which started in August);
- sms_start.json: 20 bank SMS she pastes on 5 Nov (nine repeat October statement rows, so they are skipped as
  duplicates; nine are 1 to 4 Nov; two are not transactions);
- sms_mid_november.json: the SMS of 5 to 15 Nov, pasted on 16 Nov (shopping runs ahead of plan);
- hdfc_november.pdf: the November statement, uploaded on 1 Dec (rows the SMS already gave are skipped);
- persona.json: the user, her goals, the dates of each stage and what each file holds.
Bills, rent, the EMI and subscriptions repeat monthly; everyday spending (groceries, food, shopping, cabs, cash)
varies in day and amount (a seeded generator), so only real fixed costs are found as recurring. Over Aug to Oct the
everyday categories add up to round plans (groceries 6,500, food 4,000, shopping 5,000 after rounding). Reuses the
PDF writer of scripts/make_statement_fixtures.py (needs the dev dependency fpdf2). Deterministic.
"""

from __future__ import annotations

import json
import random
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.make_statement_fixtures import Column, Row, Statement, inr, running  # noqa: E402

OUT = REPO / "data" / "fixtures" / "priya"
IST = timezone(timedelta(hours=5, minutes=30))
HDFC_ACCOUNT = "50100XXXXX4417"
SBI_ACCOUNT = "XXXXXXX5520"
HDFC_OPENING = Decimal("30000.00")
SBI_OPENING = Decimal("2000.00")
SALARY = Decimal("110000.00")
# Over Aug to Oct 2026 (indexes 9 to 11) these add up exactly, each month.
GROCERIES_MONTH = Decimal("6300.00")
FOOD_HDFC_MONTH = Decimal("3480.00")
CAFE_MONTH = Decimal("520.00")
SHOPPING_MONTH = Decimal("5000.00")
PLAN_MONTHS = (9, 10, 11)
NOVEMBER = 12


def m(text: str) -> Decimal:
    return Decimal(text)


def months(first: date, count: int) -> list[date]:
    out, day = [], first
    for _ in range(count):
        out.append(day)
        day = date(day.year + (day.month == 12), day.month % 12 + 1, 1)
    return out


def on(month: date, day: int) -> date:
    return month.replace(day=day)


ELECTRICITY = ["1580.00", "1612.00", "1595.00", "1630.00", "1568.00", "1640.00", "1622.00", "1606.00", "1574.00",
               "1615.00", "1598.00", "1626.00", "1610.00"]  # fmt: skip


class Varied:
    """Everyday spending for one month and account: days and amounts from a generator seeded by the month."""

    def __init__(self, seed: str) -> None:
        self.rng = random.Random(seed)

    def day(self, base: int, spread: int = 6) -> int:
        return max(1, min(28, base + self.rng.randint(-spread, spread)))

    def amount(self, low: int, high: int, step: int = 10) -> Decimal:
        return Decimal(self.rng.randrange(low, high + 1, step)).quantize(Decimal("0.01"))

    def split(self, total: Decimal, parts: int, low: int, high: int) -> list[Decimal]:
        """`parts` amounts in [low, high] (the last one fills up to `total`)."""
        while True:
            head = [self.amount(low, high) for _ in range(parts - 1)]
            last = total - sum(head, Decimal(0))
            if low <= last <= high:
                return [*head, last]

    def choice(self, values: list[str]) -> Decimal:
        return Decimal(self.rng.choice(values))


def hdfc_everyday(index: int, month: date) -> list[Row]:
    tag = f"{month:%y%m}"
    v = Varied(f"priya-hdfc-{index}")
    fit = index in PLAN_MONTHS
    groceries = v.split(GROCERIES_MONTH, 3, 1300, 2900) if fit else [v.amount(1300, 2900) for _ in range(3)]
    food = v.split(FOOD_HDFC_MONTH, 4, 450, 1300) if fit else [v.amount(450, 1300) for _ in range(4)]
    shopping = v.split(SHOPPING_MONTH, 2, 1200, 3800) if fit else [v.amount(1200, 3800) for _ in range(2)]
    rows = [
        Row(on(month, v.day(5)), "UPI-BIGBASKET GROCERY-bigbasket@hdfcbank", groceries[0], ref=f"UPI{tag}G1"),
        Row(on(month, v.day(14)), "UPI-BIGBASKET GROCERY-bigbasket@hdfcbank", groceries[1], ref=f"UPI{tag}G2"),
        Row(on(month, v.day(22)), "UPI-DEMO KIRANA STORE-kirana@okaxis", groceries[2], ref=f"UPI{tag}G3"),
        Row(on(month, v.day(7)), "UPI-SWIGGY-swiggy@icici", food[0], ref=f"UPI{tag}F1"),
        Row(on(month, v.day(11)), "UPI-ZOMATO-zomato@hdfcbank", food[1], ref=f"UPI{tag}F2"),
        Row(on(month, v.day(17)), "UPI-SWIGGY-swiggy@icici", food[2], ref=f"UPI{tag}F3"),
        Row(on(month, v.day(23)), "UPI-ZOMATO-zomato@hdfcbank", food[3], ref=f"UPI{tag}F4"),
        Row(on(month, v.day(10)), "UPI-AMAZON PAY-amazon@apl", shopping[0], ref=f"UPI{tag}S1"),
        Row(on(month, v.day(21)), "UPI-MYNTRA DESIGNS-myntra@icici", shopping[1], ref=f"UPI{tag}S2"),
        Row(on(month, v.day(8)), "UPI-UBER INDIA-uber@axisbank", v.amount(180, 650), ref=f"UPI{tag}T1"),
        Row(on(month, v.day(13)), "UPI-OLA CABS-ola@ybl", v.amount(180, 650), ref=f"UPI{tag}T2"),
        Row(on(month, v.day(19)), "UPI-UBER INDIA-uber@axisbank", v.amount(180, 650), ref=f"UPI{tag}T3"),
        Row(on(month, v.day(24)), "UPI-OLA CABS-ola@ybl", v.amount(180, 650), ref=f"UPI{tag}T4"),
        Row(on(month, v.day(16)), "ATM WDL HDFC ATM KORAMANGALA", v.choice(["1000", "1500", "2000", "2500", "3000"]),
            ref=f"ATM{tag}A1"),
        Row(on(month, v.day(25, 3)), "UPI-BOOKMYSHOW-bms@icici", v.amount(450, 950), ref=f"UPI{tag}E1"),
    ]  # fmt: skip
    if index % 2 == 0:
        rows.append(
            Row(on(month, v.day(20)), "UPI-APOLLO PHARMACY-apollo@hdfcbank", v.amount(400, 900), ref=f"UPI{tag}H1")
        )
    return rows


def hdfc_november_everyday(month: date) -> list[Row]:
    """November by hand: what the SMS of 1 to 15 Nov show (shopping runs ahead of plan), then the rest."""
    tag = f"{month:%y%m}"
    return [
        Row(on(month, 4), "UPI-BIGBASKET GROCERY-bigbasket@hdfcbank", m("1850.00"), ref=f"UPI{tag}G1"),
        Row(on(month, 13), "UPI-BIGBASKET GROCERY-bigbasket@hdfcbank", m("1900.00"), ref=f"UPI{tag}G2"),
        Row(on(month, 23), "UPI-DEMO KIRANA STORE-kirana@okaxis", m("1640.00"), ref=f"UPI{tag}G3"),
        Row(on(month, 2), "UPI-SWIGGY-swiggy@icici", m("300.00"), ref=f"UPI{tag}F1"),
        Row(on(month, 6), "UPI-SWIGGY-swiggy@icici", m("350.00"), ref=f"UPI{tag}F2"),
        Row(on(month, 9), "UPI-ZOMATO-zomato@hdfcbank", m("400.00"), ref=f"UPI{tag}F3"),
        Row(on(month, 27), "UPI-ZOMATO-zomato@hdfcbank", m("880.00"), ref=f"UPI{tag}F4"),
        Row(on(month, 8), "UPI-MYNTRA DESIGNS-myntra@icici", m("2185.00"), ref=f"UPI{tag}S1"),
        Row(on(month, 12), "UPI-AMAZON PAY-amazon@apl", m("1549.00"), ref=f"UPI{tag}S2"),
        Row(on(month, 20), "UPI-AMAZON PAY-amazon@apl", m("1299.00"), ref=f"UPI{tag}S3"),
        Row(on(month, 26), "UPI-MYNTRA DESIGNS-myntra@icici", m("1499.00"), ref=f"UPI{tag}S4"),
        Row(on(month, 8), "UPI-UBER INDIA-uber@axisbank", m("310.00"), ref=f"UPI{tag}T1"),
        Row(on(month, 14), "UPI-OLA CABS-ola@ybl", m("420.00"), ref=f"UPI{tag}T2"),
        Row(on(month, 19), "UPI-UBER INDIA-uber@axisbank", m("390.00"), ref=f"UPI{tag}T3"),
        Row(on(month, 28), "UPI-OLA CABS-ola@ybl", m("540.00"), ref=f"UPI{tag}T4"),
        Row(on(month, 17), "ATM WDL HDFC ATM KORAMANGALA", m("2000.00"), ref=f"ATM{tag}A1"),
        Row(on(month, 29), "UPI-BOOKMYSHOW-bms@icici", m("700.00"), ref=f"UPI{tag}E1"),
        Row(on(month, 21), "UPI-APOLLO PHARMACY-apollo@hdfcbank", m("640.00"), ref=f"UPI{tag}H1"),
    ]


def hdfc_month(index: int, month: date) -> list[Row]:
    """One month of Priya's HDFC salary account. `index` 0 is Nov 2025; 12 is Nov 2026."""
    tag = f"{month:%y%m}"
    rows = [
        Row(on(month, 1), "NEFT CR-NIMBUS ANALYTICS PVT LTD-SALARY", SALARY, True, f"NEFT{tag}01"),
        Row(on(month, 3), "UPI-SUNITA RAO-sunita.rao@okicici-RENT", m("25000.00"), ref=f"UPI{tag}0301"),
        Row(on(month, 5), "ACH D- DEMO HEALTH INSURANCE-PREMIUM", m("1800.00"), ref=f"ACH{tag}0501"),
        Row(on(month, 5), "UPI-JIOSAAVN-jiosaavn@ybl-SUBSCRIPTION", m("99.00"), ref=f"UPI{tag}0502"),
        Row(on(month, 7), "NACH-DEMO FINANCE LTD-PERSONAL LOAN EMI", m("11500.00"), ref=f"NACH{tag}0701"),
        Row(on(month, 10), "ACH D- CAMS-SIP INSTALMENT", m("35000.00"), ref=f"ACH{tag}1001"),
        Row(on(month, 12), "UPI-SPOTIFY-spotify@ybl-SUBSCRIPTION", m("139.00" if index >= 11 else "119.00"),
            ref=f"UPI{tag}1201"),
        Row(on(month, 15), "ACT FIBERNET BROADBAND BILL", m("999.00"), ref=f"BIL{tag}1501"),
        Row(on(month, 18), "MSEDCL ELECTRICITY BILL", m(ELECTRICITY[index]), ref=f"BIL{tag}1801"),
        Row(on(month, 20), "UPI-NETFLIX-netflix@icici", m("649.00"), ref=f"UPI{tag}2001"),
        Row(on(month, 22), "AIRTEL POSTPAID BILL", m("599.00"), ref=f"BIL{tag}2201"),
        Row(on(month, 24), "UPI-GOOGLE ONE-SUBSCRIPTION", m("130.00"), ref=f"UPI{tag}2401"),
        Row(on(month, 25), "IMPS-P2A-MEENA IYER-FAMILY SUPPORT", m("5000.00"), ref=f"IMPS{tag}2501"),
    ]  # fmt: skip
    if index >= 6:
        rows.append(Row(on(month, 2), "SELF TRANSFER TO SBI XX5520", m("10000.00"), ref=f"IMPS{tag}0201"))
    rows += hdfc_november_everyday(month) if index == NOVEMBER else hdfc_everyday(index, month)
    return sorted(rows, key=lambda r: (r.day, r.credit is False, r.ref))


HDFC_COLUMNS = [
    Column("Date", 15),
    Column("Narration", 62),
    Column("Chq./Ref.No.", 27),
    Column("Value Dt", 15),
    Column("Withdrawal Amt.", 24, "R"),
    Column("Deposit Amt.", 23, "R"),
    Column("Closing Balance", 24, "R"),
]
ROWS_PER_PAGE = 34


def hdfc_pdf(name: str, opening: Decimal, rows: list[Row], period: str) -> Decimal:
    """A ruled HDFC statement over as many pages as it needs, the header repeated on each. Returns the closing."""
    balances = running(opening, rows)
    pages = [rows[i : i + ROWS_PER_PAGE] for i in range(0, len(rows), ROWS_PER_PAGE)]
    doc = Statement(size=7.5, ruled=True)
    for number, chunk in enumerate(pages, 1):
        doc.page()
        doc.line("HDFC BANK Ltd.", bold=True)
        doc.line("Statement of account")
        doc.line(f"Account No : {HDFC_ACCOUNT}")
        doc.line(f"Statement period : {period}")
        doc.line("Priya Sharma (synthetic customer)")
        doc.gap()
        doc.row(HDFC_COLUMNS, [c.label for c in HDFC_COLUMNS], header=True)
        start = (number - 1) * ROWS_PER_PAGE
        for offset, row in enumerate(chunk):
            when = f"{row.day:%d/%m/%y}"
            amount = inr(row.amount, grouping="western")
            doc.row(
                HDFC_COLUMNS,
                [when, row.narration, row.ref, when, "" if row.credit else amount, amount if row.credit else "",
                 inr(balances[start + offset], grouping="western")],
            )  # fmt: skip
        doc.gap()
        if number == len(pages):
            doc.line(f"Opening Balance : {inr(opening, grouping='western')}")
            doc.line(f"Closing Balance : {inr(balances[-1], grouping='western')}")
            doc.line("Generated On: synthetic fixture")
        doc.line(f"Page {number} of {len(pages)}")
    OUT.mkdir(parents=True, exist_ok=True)
    doc.pdf.output(str(OUT / name))
    print(f"wrote data/fixtures/priya/{name} ({len(rows)} rows, {len(pages)} pages)")
    return balances[-1]


def sbi_month(index: int, month: date) -> list[Row]:
    """One month of Priya's SBI account (opened in May 2026). `index` 0 is May 2026; 5 is Oct 2026."""
    tag = f"{month:%y%m}"
    v = Varied(f"priya-sbi-{index}")
    rows = [Row(on(month, 2), "SELF TRANSFER FROM HDFC XX4417", m("10000.00"), True, f"IMPS{tag}0201")]
    if month <= date(2026, 7, 1):
        rows.append(Row(on(month, 28), f"UPI/DR/6{tag}2801/CULT FIT/cultfit@ybl/MEMBERSHIP", m("1499.00"),
                        ref=f"UPI{tag}2801"))  # fmt: skip
    if month >= date(2026, 8, 1):
        rows.append(Row(on(month, 2), f"UPI/DR/6{tag}0201/PRIME VIDEO/primevideo@apl/SUBSCRIPTION", m("129.00"),
                        ref=f"UPI{tag}0202"))  # fmt: skip
    cafe = v.split(CAFE_MONTH, 2, 120, 400) if index >= 3 else [v.amount(120, 400) for _ in range(2)]
    entries = [
        (v.day(8), "BLR*FRESHMENU/freshmenu@ybl/Lunch", v.amount(330, 560)),
        (v.day(20), "BLR*FRESHMENU/freshmenu@ybl/Lunch", v.amount(330, 560)),
        (v.day(11), "THIRD WAVE CAFE/thirdwave@ybl/Coffee", cafe[0]),
        (v.day(24, 4), "THIRD WAVE CAFE/thirdwave@ybl/Coffee", cafe[1]),
        (v.day(13), "UBER INDIA/uber@axisbank/Ride", v.amount(220, 480)),
        (v.day(26, 2), "UBER INDIA/uber@axisbank/Ride", v.amount(220, 480)),
    ]
    for n, (day, what, amount) in enumerate(entries, 1):
        rows.append(Row(on(month, day), f"UPI/DR/6{tag}{day:02d}{n}/{what}", amount, ref=f"UPI{tag}{n:02d}"))
    rows.append(
        Row(on(month, v.day(19)), "ATM WDL SBI ATM INDIRANAGAR", v.choice(["1500", "2000", "2500", "3000", "3500"]),
            ref=f"ATM{tag}A1")
    )  # fmt: skip
    return sorted(rows, key=lambda r: (r.day, r.credit is False, r.ref))


def sbi_csv(rows: list[Row]) -> Decimal:
    balances = running(SBI_OPENING, rows)
    lines = [
        "State Bank of India",
        "Account Name :,Priya Sharma (synthetic)",
        f"Account Number :,{SBI_ACCOUNT}",
        "Branch :,SYNTHETIC BRANCH INDIRANAGAR",
        "Statement From :,01 May 2026 to 31 Oct 2026",
        "",
        "Txn Date,Value Date,Description,Ref No./Cheque No.,Debit,Credit,Balance",
        f',,Opening Balance,,,,"{inr(SBI_OPENING)}"',
    ]
    for row, balance in zip(rows, balances, strict=True):
        when = f"{row.day.day:02d} {row.day:%b %Y}"
        amount = f'"{inr(row.amount)}"'
        lines.append(
            f"{when},{when},{row.narration},{row.ref},{'' if row.credit else amount},{amount if row.credit else ''},"
            f'"{inr(balance)}"'
        )
    debits = sum((r.amount for r in rows if not r.credit), Decimal(0))
    credits = sum((r.amount for r in rows if r.credit), Decimal(0))
    lines += [
        f',,Closing Balance,,,,"{inr(balances[-1])}"',
        f',,Total,,"{inr(debits)}","{inr(credits)}",',
        "",
        "*** End of Statement ***",
    ]
    (OUT / "sbi_statement.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote data/fixtures/priya/sbi_statement.csv ({len(rows)} rows)")
    return balances[-1]


# --- SMS ------------------------------------------------------------------------------------------------------


def at(day: date, clock: str = "10:15") -> str:
    return datetime.fromisoformat(f"{day.isoformat()}T{clock}:00").replace(tzinfo=IST).isoformat()


@dataclass(frozen=True)
class Sms:
    sender: str
    body: str
    received_at: str
    expected: dict[str, Any] | None

    def as_dict(self) -> dict[str, Any]:
        return {"sender": self.sender, "body": self.body, "received_at": self.received_at, "expected": self.expected}


def hdfc_sent(day: date, amount: Decimal, to: str, ref: str, clock: str = "10:15") -> Sms:
    body = (f"Sent Rs.{inr(amount)}\nFrom HDFC Bank A/C *4417\nTo {to}\nOn {day:%d/%m/%y}\nRef {ref}\nNot You?\n"
            "Call 18002586161/SMS BLOCK UPI to 7308080808")  # fmt: skip
    expected = {"type": "DEBIT", "amount": f"{amount:.2f}", "date": day.isoformat(), "account": "4417"}
    return Sms("VM-HDFCBK", body, at(day, clock), expected)


def sbi_upi(day: date, amount: Decimal, to: str, ref: str, clock: str = "13:05") -> Sms:
    body = (f"Dear UPI user A/C X5520 debited by {amount.normalize():f} on date {day:%d%b%y} trf to {to} Refno {ref}. "
            "If not u? call 1800111109. -SBI")  # fmt: skip
    expected = {"type": "DEBIT", "amount": f"{amount:.2f}", "date": day.isoformat(), "account": "5520"}
    return Sms("AD-SBIUPI", body, at(day, clock), expected)


def other(sender: str, body: str, day: date, clock: str = "11:00") -> Sms:
    return Sms(sender, body, at(day, clock), None)


def d(text: str) -> date:
    return date.fromisoformat(text)


def _last(rows: list[Row], word: str) -> Row:
    return [row for row in rows if word in row.narration][-1]


def sms_start(october_hdfc: list[Row], october_sbi: list[Row]) -> list[Sms]:
    """Pasted on 5 Nov: nine repeat October statement rows (skipped as duplicates), nine new rows from 1 to 4 Nov,
    an OTP and an offer."""
    repeats_hdfc = [
        ("KIRANA", "DEMO KIRANA STORE"),
        ("FAMILY", "MEENA IYER FAMILY SUPPORT"),
        ("MYNTRA", "MYNTRA DESIGNS"),
        ("ZOMATO", "ZOMATO"),
        ("OLA", "OLA CABS"),
        ("UBER", "UBER INDIA"),
    ]
    repeats_sbi = [("FRESHMENU", "BLR FRESHMENU"), ("CAFE", "THIRD WAVE CAFE"), ("UBER", "UBER INDIA")]  # fmt: skip
    messages = []
    for n, (word, payee) in enumerate(repeats_hdfc, 1):
        row = _last(october_hdfc, word)
        messages.append(hdfc_sent(row.day, row.amount, payee, f"62{row.day:%m%d}000{n:02d}01"))
    for n, (word, payee) in enumerate(repeats_sbi, 1):
        row = _last(october_sbi, word)
        messages.append(sbi_upi(row.day, row.amount, payee, f"62{row.day:%m%d}110{n:02d}01"))
    salary = (
        "Rs 1,10,000.00 credited to A/c XX4417 on 01-11-26 by NEFT from NIMBUS ANALYTICS PVT LTD SALARY. -HDFC Bank"
    )
    messages += [
        Sms("VM-HDFCBK", salary, at(d("2026-11-01"), "09:05"),
            {"type": "CREDIT", "amount": "110000.00", "date": "2026-11-01", "account": "4417"}),
        hdfc_sent(d("2026-11-02"), m("300.00"), "SWIGGY", "630600000601"),
        hdfc_sent(d("2026-11-03"), m("25000.00"), "SUNITA RAO RENT", "630700000301", "08:30"),
        hdfc_sent(d("2026-11-04"), m("1850.00"), "BIGBASKET GROCERY", "630800000401"),
        sbi_upi(d("2026-11-03"), m("410"), "BLR FRESHMENU", "630703110301"),
        sbi_upi(d("2026-11-04"), m("240"), "THIRD WAVE CAFE", "630804110401"),
        sbi_upi(d("2026-11-04"), m("295"), "UBER INDIA", "630804110402", "19:40"),
        hdfc_sent(d("2026-11-04"), m("310.00"), "UBER INDIA", "630800000801", "21:10"),
        hdfc_sent(d("2026-11-02"), m("180.00"), "CHAI POINT", "630600000602", "17:45"),
        other("VM-HDFCBK", "382910 is the OTP for txn of INR 1,850.00 at BIGBASKET on HDFC Bank card ending 5678. "
              "Do not share OTP for security reasons", d("2026-11-04"), "10:13"),
        other("AD-SBIINB", "Get instant Personal Loan up to Rs.5,00,000 in your SBI account. Pre-approved offer! "
              "Apply on YONO. T&C apply", d("2026-11-02")),
    ]  # fmt: skip
    return messages


def sms_mid_november() -> list[Sms]:
    """Pasted on 16 Nov: 5 to 15 Nov. Shopping runs ahead of plan; a BLR*FRESHMENU lunch arrives already learned."""
    return [
        hdfc_sent(d("2026-11-06"), m("350.00"), "SWIGGY", "631000000601"),
        hdfc_sent(d("2026-11-08"), m("2185.00"), "MYNTRA DESIGNS", "631200000801"),
        hdfc_sent(d("2026-11-08"), m("310.00"), "UBER INDIA", "631200000802", "20:40"),
        hdfc_sent(d("2026-11-09"), m("400.00"), "ZOMATO", "631300000901"),
        hdfc_sent(d("2026-11-12"), m("1549.00"), "AMAZON PAY", "631600001201"),
        hdfc_sent(d("2026-11-13"), m("1900.00"), "BIGBASKET GROCERY", "631700001301"),
        hdfc_sent(d("2026-11-14"), m("420.00"), "OLA CABS", "631800001401"),
        sbi_upi(d("2026-11-09"), m("460"), "BLR FRESHMENU", "631309110901"),
        sbi_upi(d("2026-11-11"), m("280"), "THIRD WAVE CAFE", "631511111101"),
        other("VM-HDFCBK", "551203 is the OTP for txn of INR 1,549.00 at AMAZON on HDFC Bank card ending 5678. "
              "Do not share OTP for security reasons", d("2026-11-12"), "11:58"),
    ]  # fmt: skip


def write_sms(name: str, messages: list[Sms], note: str) -> None:
    body = {"note": note, "messages": [message.as_dict() for message in messages]}
    (OUT / name).write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    count = sum(1 for message in messages if message.expected)
    print(f"wrote data/fixtures/priya/{name} ({len(messages)} SMS, {count} transactions)")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    hdfc_months = [hdfc_month(index, month) for index, month in enumerate(months(date(2025, 11, 1), 12))]
    hdfc_rows = [row for rows in hdfc_months for row in rows]
    october_close = hdfc_pdf("hdfc_statement.pdf", HDFC_OPENING, hdfc_rows, "01/11/2025 to 31/10/2026")
    november_rows = hdfc_month(NOVEMBER, date(2026, 11, 1))
    november_close = hdfc_pdf("hdfc_november.pdf", october_close, november_rows, "01/11/2026 to 30/11/2026")
    sbi_months = [sbi_month(index, month) for index, month in enumerate(months(date(2026, 5, 1), 6))]
    sbi_rows = [row for rows in sbi_months for row in rows]
    sbi_close = sbi_csv(sbi_rows)
    start = sms_start(hdfc_months[-1], sbi_months[-1])
    write_sms("sms_start.json", start, "Synthetic SMS Priya pastes on 5 Nov 2026 (scripts/make_priya_fixtures.py).")
    write_sms(
        "sms_mid_november.json",
        sms_mid_november(),
        "Synthetic SMS Priya pastes on 16 Nov 2026 (scripts/make_priya_fixtures.py).",
    )
    persona = {
        "note": "Synthetic persona for the FinSaathi Coach demo (docs/COACH_BUILD_PLAN.md section 5). Not a real "
        "person; written by scripts/make_priya_fixtures.py.",
        "fixture_id": "priya-coach-2026-11",
        "user": {
            "name": "Priya Sharma",
            "phone": "+910000000301",
            "language": "en",
            "city": "Bengaluru",
            "dob": "1996-04-18",
        },
        "stages": {
            "start": "2026-11-05T09:00:00+05:30",
            "mid_month": "2026-11-16T09:00:00+05:30",
            "month_end": "2026-12-01T09:00:00+05:30",
        },
        "files": {
            "start": ["hdfc_statement.pdf", "sbi_statement.csv", "sms_start.json"],
            "mid_month": ["sms_mid_november.json"],
            "month_end": ["hdfc_november.pdf"],
        },
        "goals": [
            {
                "key": "goa",
                "name": "Goa trip",
                "type": "travel",
                "target_amount": "60000",
                "current_savings": "21000",
                "monthly_contribution": "10000",
                "target_date": "2027-03-31",
                "priority": "medium",
            },
            {
                "key": "home",
                "name": "Home down payment",
                "type": "home",
                "target_amount": "1500000",
                "current_savings": "300000",
                "monthly_contribution": "20000",
                "target_date": "2029-12-31",
                "priority": "high",
            },
        ],
        "expected": {
            "hdfc_statement_rows": len(hdfc_rows),
            "hdfc_october_closing": str(october_close),
            "hdfc_november_rows": len(november_rows),
            "hdfc_november_closing": str(november_close),
            "sbi_rows": len(sbi_rows),
            "sbi_closing": str(sbi_close),
            "sms_start": len(start),
        },
    }
    (OUT / "persona.json").write_text(json.dumps(persona, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote data/fixtures/priya/persona.json")


if __name__ == "__main__":
    main()
