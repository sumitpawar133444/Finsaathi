from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from core.recover.grounds import find_grounds
from core.recover.money_owed import compensation_due, kind_of, rule_for, tat_deadline, tat_rules

REASON = "Room category higher than eligible; reduced proportionately as per Clause 4.2."
CLAUSE = "Up to 1% of sum insured per day, except where the higher category was not chosen by the insured person."
NOTE = "Requested room category unavailable on admission; patient placed in single AC room by the hospital."


def test_room_ground_needs_reason_record_and_clause() -> None:
    [ground] = find_grounds(REASON, {"4.2": CLAUSE}, [NOTE])
    assert (ground.key, ground.supported_by) == (
        "room_upgrade_not_by_choice",
        ("reason", "hospital_record", "clause:4.2"),
    )
    assert find_grounds(REASON, {"4.2": CLAUSE}, ["Patient asked for a deluxe room."]) == []
    assert find_grounds(REASON, {"4.2": "Room rent up to 1% of sum insured."}, [NOTE]) == []


def test_other_grounds() -> None:
    assert [g.key for g in find_grounds("Discharge summary not submitted.", {}, [])] == ["document_missing"]
    assert [g.key for g in find_grounds("Deducted as per Clause 9.9.", {"9.9": None}, [])] == ["clause_not_applicable"]


def test_rbi_rules_match_the_circular() -> None:
    rules = tat_rules()
    assert {k: (r.tat_days, r.compensation_per_day) for k, r in rules.items()} == {
        "upi_p2p_debited_not_credited": (1, Decimal(100)),
        "upi_merchant_debited_not_confirmed": (5, Decimal(100)),
        "card_online_debited_not_confirmed": (5, Decimal(100)),
        "imps_debited_not_credited": (1, Decimal(100)),
    }


@pytest.mark.parametrize(
    ("kind", "deadline"),
    [
        ("failed_upi_merchant", date(2026, 12, 14)),
        ("failed_upi_p2p", date(2026, 12, 10)),
        ("refund", date(2026, 12, 14)),
        ("claim_payout", date(2026, 12, 9)),
    ],
)
def test_deadlines_count_calendar_days(kind: str, deadline: date) -> None:
    assert tat_deadline(kind, date(2026, 12, 9)) == deadline


@pytest.mark.parametrize(
    ("today", "owed"),
    [
        (date(2026, 12, 9), 0),
        (date(2026, 12, 14), 0),
        (date(2026, 12, 15), 100),
        (date(2026, 12, 17), 300),
        (date(2027, 1, 14), 3100),
    ],
)
def test_merchant_upi_compensation_accrues_from_day_6(today: date, owed: int) -> None:
    assert compensation_due("failed_upi_merchant", date(2026, 12, 9), today) == Decimal(owed)


def test_claim_payouts_have_no_rbi_compensation() -> None:
    assert rule_for("claim_payout") is None
    assert compensation_due("claim_payout", date(2026, 12, 9), date(2027, 3, 1)) == 0


@pytest.mark.parametrize(
    ("order", "kind"),
    [
        ({"mode": "UPI", "payee_type": "merchant"}, "failed_upi_merchant"),
        ({"mode": "UPI", "payee_type": "person"}, "failed_upi_p2p"),
        ({"mode": "CARD"}, "refund"),
        ({"mode": "NEFT"}, None),
    ],
)
def test_kind_of(order: dict[str, str], kind: str | None) -> None:
    assert kind_of(order) == kind
