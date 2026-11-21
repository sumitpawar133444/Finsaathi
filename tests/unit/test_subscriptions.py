"""C5: the subscription register (core/signals/subscriptions.py) on synthetic rows: cadences, statuses, check-ins,
duplicates, new subscriptions, totals, answers and the alert text in three languages."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from core.clock import IST
from core.rules import load_rule_file
from core.signals.context import Evidence
from core.signals.subscriptions import (
    ALERT_TYPES,
    AccountInfo,
    Answer,
    Register,
    Subscription,
    TxnRow,
    add_months,
    alert_drafts,
    build_register,
    register_view,
    subscription_id,
    subscription_rules,
)

USER = uuid.UUID("00000000-0000-0000-0000-000000000001")
TODAY = date(2026, 12, 26)
LIVE = AccountInfo(uuid.uuid4(), "Demo Bank", "XXXX1111", TODAY)
OBSERVED = datetime(2026, 12, 26, 10, tzinfo=IST)


def charge(day: date, amount: str, narration: str, *, account: AccountInfo = LIVE, category: str = "other") -> TxnRow:
    return TxnRow(
        account.id,
        day,
        Decimal(amount),
        "DEBIT",
        category,
        narration,
        None,
        Evidence("sms", f"imports/x#{day}", OBSERVED),
    )


def monthly(
    narration: str, amount: str, first: date, count: int, *, account: AccountInfo = LIVE, category: str = "other"
) -> list[TxnRow]:
    return [charge(add_months(first, i), amount, narration, account=account, category=category) for i in range(count)]


def register(
    rows: list[TxnRow],
    *,
    today: date = TODAY,
    accounts: list[AccountInfo] | None = None,
    answers: dict[uuid.UUID, Answer] | None = None,
) -> Register:
    return build_register(USER, rows, accounts or [LIVE], today, answers)


def by_merchant(reg: Register) -> dict[str, Subscription]:
    return {sub.merchant: sub for sub in reg.subscriptions}


def test_add_months_keeps_the_day_or_the_month_end() -> None:
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 11, 20), 2) == date(2027, 1, 20)


def test_a_monthly_subscription_is_active_with_its_next_charge_and_yearly_cost() -> None:
    reg = register(monthly("UPI DR NETFLIX REF 1", "649.00", date(2026, 8, 20), 5))
    [sub] = reg.subscriptions
    assert (sub.merchant, sub.kind, sub.cadence, sub.confirmed, sub.status) == (
        "Netflix",
        "video",
        "monthly",
        True,
        "active",
    )
    assert (sub.first_seen, sub.last_seen, sub.next_expected) == (
        date(2026, 8, 20),
        date(2026, 12, 20),
        date(2027, 1, 20),
    )
    assert (sub.amount, sub.yearly_cost, sub.charges) == (Decimal("649.00"), Decimal("7788.00"), 5)
    assert sub.id == subscription_id(USER, LIVE, "netflix")
    assert (reg.yearly_total, reg.monthly_total) == (Decimal("7788.00"), Decimal("649.00"))


def test_spellings_from_an_sms_and_a_statement_are_one_service() -> None:
    rows = [
        charge(date(2026, 9, 12), "119.00", "UPI DR spotify@ybl REF 6"),
        charge(date(2026, 10, 12), "119.00", "UPI/SPOTIFY/spotify@ybl/SUBSCRIPTION", category="subscription"),
        charge(date(2026, 11, 12), "119.00", "UPI DR spotify@ybl REF 7"),
    ]
    [sub] = register(rows).subscriptions
    assert (sub.merchant, sub.charges) == ("Spotify", 3)


def test_quarterly_and_annual_cadences() -> None:
    quarterly = [charge(add_months(date(2026, 3, 5), 3 * i), "390.00", "GOOGLE ONE PLAN") for i in range(4)]
    annual = [
        charge(date(2025, 1, 2), "1499.00", "AMAZON PRIME ANNUAL"),
        charge(date(2026, 1, 3), "1499.00", "AMAZON PRIME ANNUAL"),
    ]
    subs = by_merchant(register(quarterly + annual))
    google, prime = subs["Google One"], subs["Amazon Prime"]
    assert (google.cadence, google.yearly_cost, google.next_expected) == (
        "quarterly",
        Decimal("1560.00"),
        date(2027, 3, 5),
    )
    assert (prime.cadence, prime.yearly_cost, prime.next_expected) == ("annual", Decimal("1499.00"), date(2027, 1, 3))
    # 15 days before an annual renewal: "still using it?".
    assert prime.check_in is not None and prime.check_in.reason == "annual_renewal"


def test_a_price_rise_on_a_fixed_price_subscription() -> None:
    usual = monthly("UPI DR spotify@ybl", "119.00", date(2026, 6, 12), 6)
    [sub] = register([*usual, charge(date(2026, 12, 12), "139.00", "UPI DR spotify@ybl")]).subscriptions
    assert (sub.status, sub.price_from, sub.amount, sub.price_extra) == (
        "price_changed",
        Decimal("119.00"),
        Decimal("139.00"),
        Decimal("20.00"),
    )
    # A rise inside the fixed-price band (5%) is not a change.
    small = [*usual, charge(date(2026, 12, 12), "122.00", "UPI DR spotify@ybl")]
    assert register(small).subscriptions[0].status == "active"


def test_missed_then_stopped_and_only_as_far_as_the_data_reaches() -> None:
    rows = monthly("EPAPER SUBSCRIPTION", "149.00", date(2026, 7, 9), 5, category="subscription")
    [sub] = register(rows).subscriptions
    assert (sub.status, sub.missed_cycles, sub.next_expected) == ("missed", 1, date(2026, 12, 9))
    fresh = AccountInfo(LIVE.id, LIVE.bank, LIVE.masked, date(2027, 1, 20))
    [later] = register(rows, today=date(2027, 1, 20), accounts=[fresh]).subscriptions
    assert (later.status, later.missed_cycles) == ("stopped", 2)
    assert not later.counted
    stale = AccountInfo(LIVE.id, LIVE.bank, LIVE.masked, date(2026, 12, 10))
    [unknown] = register(rows, accounts=[stale]).subscriptions
    assert unknown.status == "active", "the upload ends before the grace days pass"


def test_check_ins_at_three_and_six_months_until_answered() -> None:
    rows = monthly("UPI DR GOOGLE ONE", "130.00", date(2026, 9, 24), 4)
    [sub] = register(rows).subscriptions
    assert sub.check_in is not None and (sub.check_in.key, sub.check_in.due_on) == ("3m", date(2026, 12, 24))
    answered = {sub.id: Answer("using", datetime(2026, 12, 25, 9, tzinfo=IST))}
    assert register(rows, answers=answered).subscriptions[0].check_in is None
    # Asked again at six months.
    later = [
        charge(date(2027, 1, 24), "130.00", "UPI DR GOOGLE ONE"),
        charge(date(2027, 2, 24), "130.00", "UPI DR GOOGLE ONE"),
    ]
    six = register(rows + later, today=date(2027, 3, 26), answers=answered).subscriptions[0]
    assert six.check_in is not None and six.check_in.key == "6m"


def test_answers_set_the_status() -> None:
    rows = monthly("UPI DR NETFLIX", "649.00", date(2026, 8, 20), 5)
    sub_id = subscription_id(USER, LIVE, "netflix")
    at = datetime(2026, 12, 25, tzinfo=IST)
    assert register(rows, answers={sub_id: Answer("not_using", at)}).subscriptions[0].status == "marked_unused"
    assert register(rows, answers={sub_id: Answer("ignore", at)}).subscriptions[0].status == "paused_by_user"


def test_duplicates_new_subscriptions_and_totals() -> None:
    rows = [
        *monthly("UPI DR spotify@ybl", "119.00", date(2026, 7, 12), 6),
        *monthly("UPI DR JIOSAAVN", "99.00", date(2026, 7, 5), 6),
        charge(date(2026, 12, 2), "199.00", "UPI/P2M/1/AUDIBLE"),
    ]
    reg = register(rows)
    subs = by_merchant(reg)
    assert subs["Audible"].new and not subs["Audible"].confirmed and not subs["Audible"].counted
    [duplicate] = reg.duplicates
    assert duplicate.kind == "music" and {m.merchant for m in duplicate.members} == {"Spotify", "JioSaavn"}
    assert duplicate.yearly == Decimal("2616.00")
    assert (reg.yearly_total, reg.monthly_total) == (Decimal("2616.00"), Decimal("218.00"))
    view = register_view(reg, True)
    assert view["totals"] == {"count": 2, "monthly": "218.00", "yearly": "2616.00"}
    assert {f["key"] for f in view["facts"]} == {"count", "yearly_total", "monthly_total"}
    assert all(f["source"] and f["source_ref"] and f["observed_at"] for f in view["facts"])


def test_the_monthly_total_is_rounded_to_the_paisa() -> None:
    annual = [charge(date(2025, 6, 2), "1499.00", "AMAZON PRIME"), charge(date(2026, 6, 3), "1499.00", "AMAZON PRIME")]
    assert register(annual).monthly_total == Decimal("124.92")


def test_the_same_account_fetched_twice_counts_each_charge_once() -> None:
    twin = AccountInfo(uuid.uuid4(), LIVE.bank, LIVE.masked, TODAY)
    rows = monthly("UPI DR NETFLIX", "649.00", date(2026, 8, 20), 5) + monthly(
        "UPI DR NETFLIX", "649.00", date(2026, 8, 20), 5, account=twin
    )
    [sub] = register(rows, accounts=[LIVE, twin]).subscriptions
    assert sub.charges == 5


def test_every_alert_kind_has_text_in_three_languages_and_facts() -> None:
    rows = [
        *monthly("UPI DR spotify@ybl", "119.00", date(2026, 6, 12), 6),
        charge(date(2026, 12, 12), "139.00", "UPI DR spotify@ybl"),
        *monthly("UPI DR JIOSAAVN", "99.00", date(2026, 7, 5), 6),
        *monthly("CULT FIT", "1499.00", date(2026, 6, 3), 4),
        *monthly("EPAPER SUBSCRIPTION", "149.00", date(2026, 7, 9), 5, category="subscription"),
        *monthly("UPI DR GOOGLE ONE", "130.00", date(2026, 9, 24), 4),
        charge(date(2026, 12, 2), "199.00", "UPI/P2M/1/AUDIBLE"),
        *monthly("UPI DR NETFLIX", "649.00", date(2026, 10, 20), 3),
    ]
    netflix = subscription_id(USER, LIVE, "netflix")
    reg = register(rows, answers={netflix: Answer("not_using", datetime(2026, 12, 26, tzinfo=IST))})
    drafts = alert_drafts(reg)
    kinds = sorted(d.type for d in drafts)
    assert kinds == sorted(ALERT_TYPES)
    for draft in drafts:
        assert set(draft.data["text"]) == {"en", "hi", "mr"}
        assert draft.title == draft.data["text"]["en"]["title"] and "{" not in draft.body
        assert draft.data["facts"] and all(f["source"] and f["source_ref"] for f in draft.data["facts"])
        # The apps read each suggestion's kind and text.
        assert all(
            s["kind"] and s["text"] and set(s["texts"]) == {"en", "hi", "mr"} for s in draft.data.get("suggestions", [])
        )
        assert "kind" not in draft.data, "data.kind means a fraud alert's kind to the apps"
    reminder = next(d for d in drafts if d.type == "subscription_cancel_reminder")
    assert reminder.title == "Cancel Netflix to save ₹7,788 a year" and reminder.data["yearly_cost"] == "7788.00"
    price = next(d for d in drafts if d.type == "subscription_price_change")
    assert price.title == "Spotify went up from ₹119 to ₹139"
    assert "₹240 more a year" in price.body
    assert "दिसंबर" in next(d for d in drafts if d.type == "subscription_missed").data["text"]["hi"]["title"]


def test_not_using_a_late_subscription_still_raises_the_reminder_but_not_once_it_stopped() -> None:
    rows = [
        *monthly("EPAPER SUBSCRIPTION", "149.00", date(2026, 7, 9), 5, category="subscription"),
        *monthly("CULT FIT", "1499.00", date(2026, 6, 3), 4),
    ]
    subs = by_merchant(register(rows))
    assert (subs["Epaper Subscription"].status, subs["cult.fit"].status) == ("missed", "stopped")
    at = datetime(2026, 12, 26, tzinfo=IST)
    answered = register(rows, answers={sub.id: Answer("not_using", at) for sub in subs.values()})
    drafts = [d for d in alert_drafts(answered) if d.type.startswith("subscription_")]
    [reminder] = drafts
    assert reminder.type == "subscription_cancel_reminder"
    assert reminder.title == "Cancel Epaper Subscription to save ₹1,788 a year"
    assert reminder.data["yearly_cost"] == "1788.00" and set(reminder.data["text"]) == {"en", "hi", "mr"}


def test_paused_subscriptions_raise_nothing_and_new_ones_can_be_left_to_the_bill_job() -> None:
    rows = [charge(date(2026, 12, 2), "199.00", "UPI/P2M/1/AUDIBLE")]
    assert [d.type for d in alert_drafts(register(rows))] == ["subscription_new"]
    assert alert_drafts(register(rows), skip_new_on=frozenset({LIVE.id})) == []
    sub_id = subscription_id(USER, LIVE, "audible")
    paused = register(rows, answers={sub_id: Answer("ignore", datetime(2026, 12, 26, tzinfo=IST))})
    assert alert_drafts(paused) == []


def test_a_years_old_stream_like_rahuls_raises_nothing() -> None:
    rows = monthly("UPI AUTOPAY STREAMING", "649.00", date(2025, 12, 20), 12, category="subscription")
    reg = register(rows, today=date(2026, 12, 2))
    assert [s.status for s in reg.subscriptions] == ["active"] and alert_drafts(reg) == []


def test_the_rule_file() -> None:
    data = load_rule_file("subscriptions")
    assert data["source"] and data["last_verified"]
    rules = subscription_rules()
    assert [c.name for c in rules.cadences] == ["monthly", "quarterly", "annual"]
    assert rules.price.ratio == Decimal("1.05") and rules.grace_days == 7
    assert set(rules.alert_text) == set(ALERT_TYPES)
    assert timedelta(days=rules.check_in_window_days) == timedelta(days=30)
