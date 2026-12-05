"""Spoken confirmation checked by code, and canonical intent hashes (G4, plan §5 steps 1 and 3)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from core.approvals.intents import bundle_hash, canonical, intent_hash, intent_record, signing_payload
from core.approvals.softdevice import confirmation, spoken_amount
from core.approvals.spoken import amounts_in, check_confirmation, normalise
from core.gateway.tools import IntentTerms

PLAN = [Decimal("110000"), Decimal("30000")]
# Devanagari digits, built from code points (they look like Latin letters in source).
TO_DEVANAGARI = str.maketrans("0123456789", "".join(chr(0x0966 + n) for n in range(10)))


@pytest.mark.parametrize(
    "said",
    [
        "Haan, approve. 1,10,000 aur 30,000",
        "haan approve ek lakh das hazaar aur tees hazaar",
        "हाँ, मंज़ूर है, एक लाख दस हज़ार और तीस हज़ार",
        "हां मंजूर, एक लाख दस हजार और तीस हजार",
        "होय, मंजूर. एक लाख दहा हजार आणि तीस हजार",
        "Yes, I approve one lakh ten thousand rupees and thirty thousand",
        "I approve ₹1.1 lakh and ₹30k",
        "approve Rs. 110000 and Rs 30000",
        "हाँ " + "1,10,000 और 30,000".translate(TO_DEVANAGARI),
        "theek hai, kar do 30,000 aur 1,10,000",
    ],
)
def test_the_plan_confirmed_in_any_language_passes(said: str) -> None:
    result = check_confirmation(said, PLAN)
    assert result.ok, result
    assert sorted(result.heard) == [Decimal("30000.00"), Decimal("110000.00")]


@pytest.mark.parametrize(
    ("said", "reason"),
    [
        ("haan approve 1,00,000 aur 30,000", "amount_missing"),
        ("haan approve 1,10,000", "amount_missing"),
        ("haan approve 1,10,000 aur 30,000 aur 5,000", "amount_extra"),
        ("1,10,000 aur 30,000", "no_approval_phrase"),
        ("nahi, mat karo 1,10,000 aur 30,000", "negated"),
        ("no, don't approve 1,10,000 and 30,000", "negated"),
        ("नहीं, एक लाख दस हज़ार और तीस हज़ार", "negated"),
        ("नको, मंजूर नाही", "negated"),
        ("haan approve ek lakh aur tees hazaar", "amount_missing"),
    ],
)
def test_anything_else_is_refused(said: str, reason: str) -> None:
    result = check_confirmation(said, PLAN)
    assert not result.ok and result.reason == reason


def test_indian_scales_fractions_and_compounds() -> None:
    assert amounts_in(normalise("dedh lakh").split()) == [Decimal("150000.00")]
    assert amounts_in(normalise("साढ़े तीन लाख").split()) == [Decimal("350000.00")]
    assert amounts_in(normalise("अडीच लाख").split()) == [Decimal("250000.00")]
    assert amounts_in(normalise("one hundred twenty five thousand").split()) == [Decimal("125000.00")]
    assert amounts_in(normalise("twenty five thousand five hundred").split()) == [Decimal("25500.00")]
    assert amounts_in(normalise("das hazaar tees hazaar").split()) == [Decimal("10000.00"), Decimal("30000.00")]
    assert amounts_in(normalise("एक करोड़ दस लाख").split()) == [Decimal("11000000.00")]


def test_a_plan_without_amounts_needs_only_the_phrase() -> None:
    assert check_confirmation("haan, approve", []).ok
    assert not check_confirmation("haan approve 500", []).ok


def test_the_software_device_says_amounts_in_indian_digits() -> None:
    assert spoken_amount("110000.00") == "1,10,000"
    assert spoken_amount("1500.50") == "1,500.50"
    assert spoken_amount("10000000.00") == "1,00,00,000"
    assert confirmation({"amounts": ["30000.00", "110000.00"]}) == "haan, approve 30,000 aur 1,10,000"
    assert check_confirmation(confirmation({"amounts": ["30000.00", "110000.00"]}), PLAN).ok


def test_intent_hashes_are_canonical_and_stable() -> None:
    record = intent_record(
        uuid.UUID(int=1),
        IntentTerms("file_claim", Decimal("110000"), "Demo Hospital", "SYN-PREAUTH-2026-0001"),
        uuid.UUID(int=2),
        datetime(2026, 12, 9, 2, 10, tzinfo=UTC),
        "ab" * 16,
    )
    assert canonical(record) == (
        '{"account_or_policy_ref":"SYN-PREAUTH-2026-0001","acting_for":"00000000-0000-0000-0000-000000000002",'
        '"action":"file_claim","amount":"110000.00","case_id":"00000000-0000-0000-0000-000000000001",'
        '"counterparty":"Demo Hospital","created_at":"2026-12-09T02:10:00.000000+00:00",'
        '"nonce":"abababababababababababababababab"}'
    )
    assert intent_hash(record) == intent_hash(dict(reversed(list(record.items()))))
    assert intent_hash({**record, "amount": "110000.01"}) != intent_hash(record)
    with pytest.raises(ValueError):
        canonical({**record, "extra": 1})
    bundle = bundle_hash(uuid.UUID(int=3), [intent_hash(record)])
    assert signing_payload(bundle, "challenge") == f"saathi-approval-v1\n{bundle}\nchallenge".encode()
