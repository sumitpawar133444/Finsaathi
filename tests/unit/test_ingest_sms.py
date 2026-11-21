"""C3: transaction SMS -> RawTxn rows (core/ingest/sms_parser.py) on the synthetic fixture of 100+ SMS from eight
senders, and the cross-source duplicate rule (core/ingest/dedupe.py)."""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest

from core.clock import IST
from core.config import REPO_ROOT
from core.ingest.dedupe import HeldTxn, account_ending, cross_source_duplicates, describes_same, same_account
from core.ingest.models import RawTxn
from core.ingest.sms_parser import (
    SmsMessage,
    message_hash,
    parse_rules,
    parse_sms,
    read_message,
    sender_header,
    sms_rules,
)
from core.rules import load_rule_file

FIXTURE = REPO_ROOT / "data" / "fixtures" / "sms" / "bank_sms.json"


def fixture() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = json.loads(FIXTURE.read_text(encoding="utf-8"))["messages"]
    return items


def message(item: dict[str, Any]) -> SmsMessage:
    return SmsMessage(item["sender"], item["body"], datetime.fromisoformat(item["received_at"]))


def test_the_fixture_is_big_enough_and_from_eight_senders() -> None:
    items = fixture()
    banks = {sms_rules().bank_for(item["sender"]).id for item in items if sms_rules().bank_for(item["sender"])}  # type: ignore[union-attr]
    assert len(items) >= 100
    assert banks == {"hdfc", "sbi", "icici", "axis", "kotak", "paytm", "pnb", "bob"}
    assert sum(1 for item in items if item["expected"]) >= 70
    assert sum(1 for item in items if item["expected"] is None) >= 25


def test_at_least_95_percent_of_transaction_sms_parse_exactly() -> None:
    transactions = [item for item in fixture() if item["expected"]]
    right = 0
    for number, item in enumerate(transactions, 1):
        outcome = read_message(number, message(item))
        txn = outcome.txn
        if outcome.kind != "transaction" or txn is None:
            continue
        expected = item["expected"]
        got = {
            "type": txn.type,
            "amount": f"{txn.amount:.2f}",
            "date": txn.txn_date.isoformat(),
            "account": (txn.account_hint or "")[-len(expected["account"]) :],
        }
        right += got == expected
    assert right / len(transactions) >= 0.95
    # The fixture is written to the templates: every one parses today.
    assert right == len(transactions)


def test_no_otp_offer_declined_or_reminder_sms_is_a_transaction() -> None:
    others = [item for item in fixture() if item["expected"] is None]
    outcomes = [read_message(n, message(item)) for n, item in enumerate(others, 1)]
    assert [o.kind for o in outcomes if o.kind == "transaction"] == []
    assert {o.kind for o in outcomes} == {"ignored"}


def test_a_parsed_sms_carries_merchant_reference_balance_and_its_place() -> None:
    item = next(i for i in fixture() if i["sender"] == "BZ-KOTAKB" and "139.00" in i["body"])
    outcome = read_message(7, message(item))
    txn = outcome.txn
    assert txn is not None
    assert (txn.type, txn.amount, txn.txn_date) == ("DEBIT", Decimal("139.00"), date(2026, 12, 12))
    assert (txn.bank, txn.account_hint, txn.counterparty, txn.reference) == (
        "Kotak Mahindra Bank",
        "XXXX9012",
        "spotify@ybl",
        "635212340004",
    )
    assert txn.narration == "UPI DR spotify@ybl REF 635212340004" and txn.mode == "UPI"
    assert txn.locator == "sms=7"


def test_the_balance_and_a_received_date_when_the_sms_has_none() -> None:
    paid = next(i for i in fixture() if i["sender"] == "VM-PAYTMB" and "CULT FIT" in i["body"])
    txn = read_message(1, message(paid)).txn
    assert txn is not None and txn.balance is not None
    assert txn.txn_date == datetime.fromisoformat(paid["received_at"]).astimezone(IST).date()


def test_card_spends_go_to_a_card_account() -> None:
    spend = next(i for i in fixture() if "ICICI Bank Card XX9001" in i["body"] and "spent" in i["body"])
    txn = read_message(1, message(spend)).txn
    assert txn is not None and txn.account_hint == "CARD9001" and txn.mode == "CARD"


def test_a_batch_counts_a_repeated_sms_once_and_lists_unreadable_ones() -> None:
    item = fixture()[0]
    odd = SmsMessage(
        "VM-HDFCBK", "Rs 500 debited from your wallet for something new", datetime(2026, 12, 1, tzinfo=IST)
    )
    result = parse_sms([message(item), message(item), odd])
    assert result.ignored >= 1
    assert len(result.rows) + len(result.unreadable) + result.ignored == 3
    assert [u.reason for u in result.unreadable] == ["looks like a transaction, but no template matches"]
    assert result.unreadable[0].as_dict()["where"] == "sms=3"


def test_the_generic_templates_read_a_changed_wording() -> None:
    sms = SmsMessage(
        "XY-NEWBNK",
        "Rs.1,250.00 debited from your account XX4567 on 03-12-26 towards ACME STORE. Avl Bal Rs.9,000.00",
        datetime(2026, 12, 3, 12, tzinfo=IST),
    )
    txn = read_message(1, sms).txn
    assert txn is not None
    assert (txn.type, txn.amount, txn.txn_date, txn.account_hint) == (
        "DEBIT",
        Decimal("1250.00"),
        date(2026, 12, 3),
        "XXXX4567",
    )
    assert txn.balance == Decimal("9000.00") and txn.bank is None


def as_tuple(txn: RawTxn | None) -> tuple[object, ...] | None:
    if txn is None:
        return None
    return (txn.type, txn.amount, txn.txn_date, txn.account_hint, txn.bank, txn.counterparty, txn.reference)


@pytest.mark.parametrize("sender", ["", "PASTED", "  "])
def test_without_a_sender_the_body_alone_reads_every_transaction_sms_and_no_other(sender: str) -> None:
    items = fixture()
    transactions = [item for item in items if item["expected"]]
    right = 0
    for number, item in enumerate(transactions, 1):
        with_sender = read_message(number, message(item))
        bare = read_message(number, message({**item, "sender": sender}))
        # The same row, bank included, as when the sender is known.
        right += bare.kind == "transaction" and as_tuple(bare.txn) == as_tuple(with_sender.txn)
    assert right / len(transactions) >= 0.95
    assert right == len(transactions)
    others = [read_message(n, message({**item, "sender": sender})) for n, item in enumerate(items, 1)]
    pairs = zip(items, others, strict=True)
    wrong = [item["body"] for item, o in pairs if item["expected"] is None and o.kind != "ignored"]
    assert wrong == [], "no OTP, offer, declined or reminder SMS is read as a transaction"


def test_a_batch_mixing_sms_with_and_without_senders_reads_like_the_full_one() -> None:
    items = fixture()
    full = parse_sms([message(item) for item in items])
    mixed = parse_sms([message({**item, "sender": "" if n % 2 else item["sender"]}) for n, item in enumerate(items)])
    assert [as_tuple(row) for row in mixed.rows] == [as_tuple(row) for row in full.rows]
    assert (len(mixed.rows), mixed.ignored, mixed.unreadable) == (72, len(items) - 72, [])


def test_priyas_pasted_sms_without_a_sender_all_parse_into_her_two_accounts() -> None:
    path = REPO_ROOT / "data" / "fixtures" / "priya" / "sms_start.json"
    items = json.loads(path.read_text(encoding="utf-8"))["messages"]
    result = parse_sms([message({**item, "sender": ""}) for item in items])
    assert len(result.rows) == sum(1 for item in items if item["expected"]) == 18
    assert result.unreadable == [] and result.ignored == 2
    assert {(row.bank, row.account_hint) for row in result.rows} == {
        ("HDFC Bank", "XXXX4417"),
        ("State Bank of India", "XXXX5520"),
    }
    # The salary credit only fits a generic template; its bank comes from "-HDFC Bank" in the text.
    salary = next(row for row in result.rows if row.type == "CREDIT")
    assert (salary.amount, salary.bank) == (Decimal("110000.00"), "HDFC Bank")


def test_a_generic_match_takes_the_bank_of_the_same_account_in_the_batch() -> None:
    when = datetime(2026, 12, 3, 12, tzinfo=IST)
    sbi = "Dear UPI user A/C X4521 debited by 130.0 on date 24Nov26 trf to GOOGLE ONE Refno 61124770"
    named = SmsMessage("", sbi, when)
    bare = SmsMessage("", "Rs.1,250.00 debited from your account XX4521 on 03-12-26 towards ACME STORE.", when)
    result = parse_sms([named, bare])
    assert [(row.bank, row.account_hint) for row in result.rows] == [("State Bank of India", "XXXX4521")] * 2
    alone = read_message(1, bare).txn
    assert alone is not None and alone.bank is None


def test_when_two_banks_templates_fit_the_named_bank_then_the_fuller_match_wins() -> None:
    data = load_rule_file("sms_patterns", REPO_ROOT / "config" / "ingest")
    hdfc = next(bank for bank in data["banks"] if bank["id"] == "hdfc")
    copy = {**hdfc, "id": "copy", "bank": "Copy Bank", "senders": ["COPYBK"], "cues": ["Copy Bank"]}
    body = next(item["body"] for item in fixture() if item["body"].startswith("Sent Rs.99.00"))
    when = datetime(2026, 7, 5, tzinfo=IST)
    for banks in ([copy, hdfc], [hdfc, copy]):
        rules = parse_rules({**data, "banks": banks})
        txn = read_message(1, SmsMessage("", body, when), rules).txn
        assert txn is not None and txn.bank == "HDFC Bank", "the body says HDFC Bank"
        # A known sender still decides.
        txn = read_message(1, SmsMessage("VM-COPYBK", body, when), rules).txn
        assert txn is not None and txn.bank == "Copy Bank"
    # Neither named: the earlier bank in the file, every time.
    unnamed = {**copy, "cues": []}
    plain = {**hdfc, "cues": []}
    rules = parse_rules({**data, "banks": [unnamed, plain]})
    assert [read_message(1, SmsMessage("", body, when), rules).txn.bank for _ in range(3)] == ["Copy Bank"] * 3  # type: ignore[union-attr]


def test_without_a_sender_the_same_sms_twice_still_counts_once() -> None:
    item = {**fixture()[0], "sender": ""}
    result = parse_sms([message(item), message(item)])
    assert (len(result.rows), result.ignored) == (1, 1)


def test_sender_headers_and_hashes() -> None:
    assert sender_header("VM-HDFCBK") == sender_header("vm-hdfcbk-s") == "HDFCBK"
    a = SmsMessage("VM-HDFCBK", "x", datetime(2026, 1, 1, tzinfo=IST))
    assert message_hash(a) == message_hash(SmsMessage("AD-HDFCBK", " x ", datetime(2026, 1, 1, tzinfo=IST)))


def test_the_rule_file_says_where_it_comes_from_and_refuses_bad_templates() -> None:
    data = load_rule_file("sms_patterns", REPO_ROOT / "config" / "ingest")
    assert "TODO(verify)" in data["source"]
    broken = {**data, "generic": [{"type": "DEBIT", "pattern": "debited"}]}
    with pytest.raises(ValueError, match="amount group"):
        parse_rules(broken)


# --- cross-source duplicates ----------------------------------------------------------------------------------


def raw(day: date, amount: str, narration: str, counterparty: str | None = None, ref: str | None = None) -> RawTxn:
    return RawTxn(1, day, Decimal(amount), "DEBIT", narration, "UPI", counterparty=counterparty, reference=ref)


def held(day: date, amount: str, narration: str, source: str = "statement_csv", masked: str = "XXXX9012") -> HeldTxn:
    return HeldTxn(uuid.uuid4(), masked, day, "DEBIT", Decimal(amount), narration, None, source)


def test_account_endings_match_across_bank_spellings_but_not_cards() -> None:
    assert account_ending("XXXXXXXX4521") == (False, "4521")
    assert same_account("XXXX4521", "XXXXXXXX4521") and same_account("XXXX611", "XXXX6611")
    assert not same_account("CARD4521", "XXXX4521") and not same_account("XXXX4521", "XXXX4522")
    assert not same_account(None, "XXXX4521") and not same_account("XXXX", "XXXX")


def test_an_sms_and_a_statement_row_are_one_payment_by_reference_or_merchant() -> None:
    assert describes_same(("UPI DR SWIGGY REF 624598765432", "SWIGGY", None), ("UPI/DR/624598765432/X", None, None))
    assert describes_same(("UPI DR spotify@ybl", "spotify@ybl", None), ("UPI/SPOTIFY/spotify@ybl/SUB", None, None))
    assert not describes_same(("UPI DR zomato@ybl", "zomato@ybl", None), ("UPI/SWIGGY/swiggy@ybl/FOOD", None, None))
    # Rail and handle words say nothing about the merchant.
    assert not describes_same(("UPI DR x@ybl", "UPI YBL", None), ("UPI/OTHER/y@ybl", None, None))


def test_cross_source_matching_is_one_to_one_within_a_day() -> None:
    day = date(2026, 10, 12)
    sms = [(raw(day, "119.00", "UPI DR spotify@ybl", "spotify@ybl"), "XXXX9012")] * 2
    stored = [held(date(2026, 10, 13), "119.00", "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION")]
    assert cross_source_duplicates(sms, stored, rows_are_sms=True) == [True, False]
    far = [held(date(2026, 10, 14), "119.00", "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION")]
    assert cross_source_duplicates(sms[:1], far, rows_are_sms=True) == [False]
    other_amount = [held(day, "139.00", "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION")]
    assert cross_source_duplicates(sms[:1], other_amount, rows_are_sms=True) == [False]


def test_sms_are_only_matched_against_other_sources() -> None:
    day = date(2026, 10, 12)
    sms = [(raw(day, "119.00", "UPI DR spotify@ybl", "spotify@ybl"), "XXXX9012")]
    stored_sms = [held(day, "119.00", "UPI DR spotify@ybl REF 1", source="sms")]
    assert cross_source_duplicates(sms, stored_sms, rows_are_sms=True) == [False]
    # A statement row arriving after the SMS is matched against it.
    statement = [(raw(day, "119.00", "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION"), "XXXX9012")]
    stored = [
        HeldTxn(uuid.uuid4(), "XXXX9012", day, "DEBIT", Decimal("119.00"), "UPI DR spotify@ybl", "spotify@ybl", "sms")
    ]
    assert cross_source_duplicates(statement, stored, rows_are_sms=False) == [True]
