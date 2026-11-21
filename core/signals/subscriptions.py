"""The subscription register (docs/COACH_BUILD_PLAN.md C5), deterministic, rules in config/rules/subscriptions.yaml.

From the user's debits under a consent for bill alerts or spending insights (AA data and their own uploads):
1. candidates: debits in a subscription category, or naming a known service (`merchants`, which also groups every
   spelling of one service across an SMS and a statement);
2. cadence: per account and merchant, `detect_recurring` (core/signals/normalise.py) with each cadence's gaps,
   monthly first, then quarterly, then annual;
3. each subscription's status, first match wins: `paused_by_user` (the user said ignore), `marked_unused` (the user
   said they don't use it), `stopped` (`stopped_after` expected charges missed), `missed` (the expected date plus
   `grace_days` passed with no charge, judged only as far as the data reaches), `price_changed` (`find_bill_shocks`
   with the tighter fixed-price band), else `active`;
4. new subscriptions (`find_new_subscriptions`): a service first charged within the window, not yet recurring; listed
   but not counted in the totals until its cadence is known;
5. duplicates: two or more live subscriptions of the same kind (two music apps);
6. "still using it?" check-ins at 3 and 6 months, and before an annual renewal; an answer closes the check-in, and
   "not using" keeps a cancel reminder with the yearly cost until the charges stop.

Totals count every subscription with a known cadence that hasn't stopped, at its latest price: yearly cost = price x
charges a year (12, 4 or 1); the monthly total is the yearly total / 12, rounded to the paisa. Every number carries a
fact with its source.
"""

from __future__ import annotations

import calendar
import hashlib
import re
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.clock import IST
from core.gateway.audit import append_audit
from core.money import format_day, format_inr
from core.rules import load_rule_file
from core.signals.alerts import AlertDraft, SyncResult, sync_alerts
from core.signals.bill_shock import BillShockRules, bill_shock_rules, find_bill_shocks, find_new_subscriptions
from core.signals.context import Evidence, TxnView, UserFinance, finance_rows, load_finance
from core.signals.normalise import (
    RecurringCandidate,
    RecurringGroup,
    RecurringRules,
    counterparty_key,
    detect_recurring,
    recurring_rules,
)
from db.models import Account, StatementImport, SubscriptionFeedback, Transaction, User

ENGINE: Final = "core.signals.subscriptions"
RULES_SOURCE: Final = "config/rules/subscriptions.yaml"
# Data the register may read: AA data under a consent for bill alerts or spending insights, uploads likewise.
PURPOSES: Final = ("bill_shock_alerts", "spending_insights")
CADENCES: Final = ("monthly", "quarterly", "annual")
STATUSES: Final = ("active", "price_changed", "missed", "stopped", "paused_by_user", "marked_unused")
ANSWERS: Final = ("using", "not_using", "ignore")
ALERT_TYPES: Final = (
    "subscription_price_change",
    "subscription_missed",
    "subscription_stopped",
    "subscription_duplicate",
    "subscription_check_in",
    "subscription_new",
    "subscription_cancel_reminder",
)
LANGUAGES: Final = ("en", "hi", "mr")
_LIVE: Final = frozenset({"active", "price_changed"})
_NAMESPACE: Final = uuid.UUID("3d0c9a8e-5f0b-4e8e-9a43-2a6f1c9d7b21")
_PAISA: Final = Decimal("0.01")
_DIGIT: Final = re.compile(r"[0-9\u0966-\u096F]")


# --- rules ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Merchant:
    id: str
    label: str | None
    kind: str
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class Cadence:
    name: str
    months: int
    rules: RecurringRules

    @property
    def per_year(self) -> int:
        return 12 // self.months


@dataclass(frozen=True)
class SubscriptionRules:
    categories: frozenset[str]
    cadences: tuple[Cadence, ...]
    price: BillShockRules
    grace_days: int
    stopped_after: int
    check_in_months: tuple[int, ...]
    check_in_window_days: int
    before_renewal_days: int
    new: BillShockRules
    exempt_kinds: frozenset[str]
    merchants: tuple[Merchant, ...]
    kinds: dict[str, dict[str, str]]
    cadence_words: dict[str, dict[str, str]]
    alert_text: dict[str, dict[str, dict[str, str]]]
    suggestions: dict[str, dict[str, str]]
    last_verified: str

    def cadence(self, name: str) -> Cadence:
        return next(c for c in self.cadences if c.name == name)


def _languages(where: str, value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or any(not str(value.get(lang) or "").strip() for lang in LANGUAGES):
        raise ValueError(f"subscriptions.yaml: {where} needs text in {list(LANGUAGES)}")
    texts = {lang: str(value[lang]) for lang in LANGUAGES}
    if any(_DIGIT.search(text) for text in texts.values()):
        raise ValueError(f"subscriptions.yaml: {where} has digits; numbers must come from facts")
    return texts


def parse_rules(
    data: dict[str, Any], base: RecurringRules | None = None, shock: BillShockRules | None = None
) -> SubscriptionRules:
    recurring = base or recurring_rules()
    shocks = shock or bill_shock_rules()
    cadences = []
    for name in CADENCES:
        spec = data["cadences"][name]
        cadences.append(
            Cadence(
                name=name,
                months=int(spec["months"]),
                rules=replace(
                    recurring,
                    min_gap_days=int(spec["min_gap_days"]),
                    max_gap_days=int(spec["max_gap_days"]),
                    min_occurrences=int(spec["min_occurrences"]),
                ),
            )
        )
    price = data["price_change"]
    alert_text = {
        kind: {part: _languages(f"alert_text.{kind}.{part}", texts) for part, texts in parts.items()}
        for kind, parts in data["alert_text"].items()
    }
    if set(alert_text) != set(ALERT_TYPES):
        raise ValueError(f"subscriptions.yaml: alert_text must cover exactly {sorted(ALERT_TYPES)}")
    categories = tuple(str(c) for c in data["categories"])
    suggestions = {str(k): _languages(f"suggestions.{k}", v) for k, v in data["suggestions"].items()}
    if set(suggestions) != {*ANSWERS, "cancel"}:
        raise ValueError("subscriptions.yaml: suggestions must cover every answer and `cancel`")
    return SubscriptionRules(
        categories=frozenset(categories),
        cadences=tuple(cadences),
        price=replace(
            shocks,
            ratio=Decimal(str(price["ratio"])),
            min_increase=Decimal(str(price["min_increase"])),
            history_occurrences=int(price["history_occurrences"]),
            recent_days=int(price["recent_days"]),
            bill_categories=categories,
        ),
        grace_days=int(data["missed"]["grace_days"]),
        stopped_after=int(data["missed"]["stopped_after"]),
        check_in_months=tuple(int(m) for m in data["check_in"]["months"]),
        check_in_window_days=int(data["check_in"]["window_days"]),
        before_renewal_days=int(data["check_in"]["before_annual_renewal_days"]),
        new=replace(
            shocks,
            new_subscription_categories=categories,
            new_subscription_days=int(data.get("new_within_days") or shocks.new_subscription_days),
        ),
        exempt_kinds=frozenset(str(k) for k in data["duplicate_exempt_kinds"]),
        merchants=tuple(
            Merchant(str(m["id"]), m.get("label"), str(m["kind"]), re.compile(str(m["pattern"]), re.IGNORECASE))
            for m in data["merchants"]
        ),
        kinds={str(k): _languages(f"kinds.{k}", v) for k, v in data["kinds"].items()},
        cadence_words={str(k): _languages(f"cadence_words.{k}", v) for k, v in data["cadence_words"].items()},
        alert_text=alert_text,
        suggestions=suggestions,
        last_verified=str(data["last_verified"]),
    )


@lru_cache
def subscription_rules() -> SubscriptionRules:
    return parse_rules(load_rule_file("subscriptions"))


# --- inputs ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class AccountInfo:
    id: uuid.UUID
    bank: str
    masked: str
    # The last day the data is known to cover: today for a live AA link, else the latest uploaded day.
    covered_until: date


@dataclass(frozen=True)
class TxnRow:
    """A transaction as the register needs it (db Transaction, or a test's synthetic row)."""

    account_id: uuid.UUID
    txn_date: date
    amount: Decimal
    type: str
    category: str | None
    narration: str
    counterparty: str | None
    evidence: Evidence


@dataclass(frozen=True)
class Answer:
    answer: str
    answered_at: datetime


@dataclass(frozen=True)
class _Charge:
    account: AccountInfo
    txn_date: date
    amount: Decimal
    key: str
    label: str
    kind: str
    category: str | None
    evidence: Evidence


def merchant_of(narration: str, counterparty: str | None, rules: SubscriptionRules) -> Merchant | None:
    text = f"{counterparty or ''} {narration}"
    return next((m for m in rules.merchants if m.pattern.search(text)), None)


def _label(merchant: Merchant | None, counterparty: str | None, key: str) -> str:
    if merchant is not None and merchant.label:
        return merchant.label
    if counterparty and "@" in counterparty:
        # A UPI ID: its name part ("epaper.subscription@okhdfcbank" -> "Epaper Subscription").
        name = " ".join(re.split(r"[._\-]+", counterparty.split("@", 1)[0])).strip()
        if name:
            return name.title()
    if counterparty:
        return counterparty.strip()
    return key.title() or "Subscription"


def _charges(rows: Sequence[TxnRow], accounts: dict[uuid.UUID, AccountInfo], rules: SubscriptionRules) -> list[_Charge]:
    found = []
    for row in rows:
        account = accounts.get(row.account_id)
        if row.type != "DEBIT" or account is None:
            continue
        merchant = merchant_of(row.narration, row.counterparty, rules)
        if merchant is None and (row.category or "") not in rules.categories:
            continue
        key = merchant.id if merchant else counterparty_key(row.narration, row.counterparty)
        found.append(
            _Charge(
                account=account,
                txn_date=row.txn_date,
                amount=row.amount,
                key=key,
                label=_label(merchant, row.counterparty, key),
                kind=merchant.kind if merchant else "other",
                category=row.category,
                evidence=row.evidence,
            )
        )
    return found


def subscription_id(user_id: uuid.UUID, account: AccountInfo, key: str) -> uuid.UUID:
    """Stable across re-uploads and re-fetches: the user, the bank, the account ending and the merchant."""
    return uuid.uuid5(_NAMESPACE, f"{user_id}|{account.bank}|{account.masked}|{key}")


def add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


# --- the register ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CheckIn:
    key: str
    due_on: date
    reason: str


@dataclass
class Subscription:
    id: uuid.UUID
    merchant: str
    merchant_key: str
    kind: str
    category: str | None
    account: AccountInfo
    cadence: str
    # False for a new subscription whose cadence isn't known yet (one or two charges).
    confirmed: bool
    amount: Decimal
    usual_amount: Decimal
    first_seen: date
    last_seen: date
    next_expected: date
    charges: int
    status: str = "active"
    # What the charges say, before the user's answer (a cancel reminder ends when this is `stopped`).
    detected_status: str = "active"
    new: bool = False
    first: _Charge | None = None
    latest: _Charge | None = None
    price_from: Decimal | None = None
    price_extra: Decimal | None = None
    missed_cycles: int = 0
    check_in: CheckIn | None = None
    answer: Answer | None = None
    duplicate_of: list[uuid.UUID] = field(default_factory=list)

    @property
    def per_year(self) -> int:
        return {"monthly": 12, "quarterly": 4, "annual": 1}[self.cadence]

    @property
    def yearly_cost(self) -> Decimal:
        return (self.amount * self.per_year).quantize(_PAISA)

    @property
    def counted(self) -> bool:
        return self.confirmed and self.status != "stopped"


@dataclass(frozen=True)
class Duplicate:
    kind: str
    members: tuple[Subscription, ...]

    @property
    def yearly(self) -> Decimal:
        return sum((m.yearly_cost for m in self.members), Decimal("0"))


@dataclass
class Register:
    today: date
    subscriptions: list[Subscription]
    duplicates: list[Duplicate]

    @property
    def counted(self) -> list[Subscription]:
        return [s for s in self.subscriptions if s.counted]

    @property
    def yearly_total(self) -> Decimal:
        return sum((s.yearly_cost for s in self.counted), Decimal("0"))

    @property
    def monthly_total(self) -> Decimal:
        return (self.yearly_total / 12).quantize(_PAISA, rounding=ROUND_HALF_UP)

    def get(self, sub_id: uuid.UUID) -> Subscription | None:
        return next((s for s in self.subscriptions if s.id == sub_id), None)


def _views(charges: Sequence[_Charge], category: str) -> UserFinance:
    """The charges as the bill-shock engine reads them: one payee per merchant."""
    views = tuple(
        TxnView(c.account.id, c.txn_date, c.amount, "DEBIT", "OTHERS", category, True, None, c.key, c.evidence)
        for c in charges
    )
    return UserFinance(accounts=(), transactions=views, streams=())


def _cadence_groups(charges: Sequence[_Charge], rules: SubscriptionRules) -> tuple[Cadence, list[RecurringGroup]]:
    candidates = [RecurringCandidate(i, c.txn_date, c.amount, "DEBIT", c.key) for i, c in enumerate(charges)]
    for cadence in rules.cadences:
        groups = detect_recurring(candidates, cadence.rules)
        if groups:
            return cadence, groups
    return rules.cadences[0], []


def _status(sub: Subscription, cadence: Cadence, today: date, rules: SubscriptionRules) -> None:
    judge_until = min(today, sub.account.covered_until)
    cycles = 0
    while add_months(sub.last_seen, (cycles + 1) * cadence.months) + timedelta(days=rules.grace_days) < judge_until:
        cycles += 1
    sub.missed_cycles = cycles
    if cycles >= rules.stopped_after:
        sub.status = "stopped"
    elif cycles:
        sub.status = "missed"
    elif sub.price_extra is not None:
        sub.status = "price_changed"


def _check_in(sub: Subscription, today: date, rules: SubscriptionRules) -> CheckIn | None:
    window = timedelta(days=rules.check_in_window_days)
    due: CheckIn | None = None
    for months in rules.check_in_months:
        on = add_months(sub.first_seen, months)
        if on <= today <= on + window:
            due = CheckIn(f"{months}m", on, f"{months}_months")
    if sub.cadence == "annual":
        start = sub.next_expected - timedelta(days=rules.before_renewal_days)
        if start <= today < sub.next_expected:
            due = CheckIn(f"renewal:{sub.next_expected.isoformat()}", start, "annual_renewal")
    if due is None:
        return None
    if sub.answer is not None and sub.answer.answered_at.astimezone(IST).date() >= due.due_on - window:
        return None
    return due


def build_register(
    user_id: uuid.UUID,
    rows: Sequence[TxnRow],
    accounts: Sequence[AccountInfo],
    today: date,
    answers: dict[uuid.UUID, Answer] | None = None,
    rules: SubscriptionRules | None = None,
) -> Register:
    config = rules or subscription_rules()
    answered = answers or {}
    by_id = {account.id: account for account in accounts}
    grouped: dict[uuid.UUID, list[_Charge]] = defaultdict(list)
    seen: dict[tuple[uuid.UUID, date, Decimal], uuid.UUID] = {}
    for charge in sorted(_charges(rows, by_id, config), key=lambda c: (c.txn_date, str(c.account.id))):
        sub_id = subscription_id(user_id, charge.account, charge.key)
        # The same account fetched twice (two consents) shows each charge twice: count it once.
        first_account = seen.setdefault((sub_id, charge.txn_date, charge.amount), charge.account.id)
        if first_account != charge.account.id:
            continue
        grouped[sub_id].append(charge)
    subscriptions: list[Subscription] = []
    unconfirmed: list[_Charge] = []
    for sub_id, charges in grouped.items():
        cadence, groups = _cadence_groups(charges, config)
        if not groups:
            unconfirmed.extend(charges)
            continue
        latest_group = max(groups, key=lambda g: g.members[-1].txn_date)
        first = charges[min(m.index for g in groups for m in g.members)]
        latest = charges[-1]
        sub = Subscription(
            id=sub_id,
            merchant=latest.label,
            merchant_key=latest.key,
            kind=latest.kind,
            category=latest.category,
            account=latest.account,
            cadence=cadence.name,
            confirmed=True,
            amount=latest.amount,
            usual_amount=latest_group.typical_amount.quantize(_PAISA),
            first_seen=first.txn_date,
            last_seen=latest.txn_date,
            next_expected=add_months(latest.txn_date, cadence.months),
            charges=len([c for c in charges if c.txn_date >= first.txn_date]),
            first=first,
            latest=latest,
            answer=answered.get(sub_id),
        )
        shocks = find_bill_shocks(_views(charges, next(iter(config.categories))), today, config.price)
        if shocks and shocks[-1].latest.txn_date == latest.txn_date:
            sub.price_from, sub.price_extra = shocks[-1].usual, shocks[-1].extra
        _status(sub, cadence, today, config)
        subscriptions.append(sub)
    for new in find_new_subscriptions(_views(unconfirmed, next(iter(config.categories))), today, config.new):
        charges = [c for c in unconfirmed if c.account.id == new.account_id and c.key == new.payee]
        first, latest = charges[0], charges[-1]
        sub_id = subscription_id(user_id, latest.account, latest.key)
        subscriptions.append(
            Subscription(
                id=sub_id,
                merchant=latest.label,
                merchant_key=latest.key,
                kind=latest.kind,
                category=latest.category,
                account=latest.account,
                cadence="monthly",
                confirmed=False,
                amount=latest.amount,
                usual_amount=latest.amount,
                first_seen=first.txn_date,
                last_seen=latest.txn_date,
                next_expected=add_months(latest.txn_date, 1),
                charges=len(charges),
                new=True,
                first=first,
                latest=latest,
                answer=answered.get(sub_id),
            )
        )
    for sub in subscriptions:
        sub.detected_status = sub.status
        if sub.answer is not None and sub.answer.answer == "ignore":
            sub.status = "paused_by_user"
        elif sub.answer is not None and sub.answer.answer == "not_using":
            sub.status = "marked_unused"
        if sub.status == "active" and sub.confirmed:
            sub.check_in = _check_in(sub, today, config)
    subscriptions.sort(key=lambda s: (-s.yearly_cost, s.merchant, str(s.id)))
    duplicates = []
    by_kind: dict[str, list[Subscription]] = defaultdict(list)
    for sub in subscriptions:
        if sub.status in _LIVE and sub.kind not in config.exempt_kinds:
            by_kind[sub.kind].append(sub)
    for kind, members in sorted(by_kind.items()):
        if len(members) >= 2:
            duplicates.append(Duplicate(kind, tuple(members)))
            for member in members:
                member.duplicate_of = [other.id for other in members if other.id != member.id]
    return Register(today=today, subscriptions=subscriptions, duplicates=duplicates)


# --- loading from the database --------------------------------------------------------------------------------


def _coverage(session: Session, accounts: Sequence[Account], today: date) -> dict[uuid.UUID, date]:
    uploaded = [a.id for a in accounts if a.consent_id is None]
    covered: dict[uuid.UUID, date] = {a.id: today for a in accounts if a.consent_id is not None}
    if uploaded:
        last_txn = session.execute(
            select(Transaction.account_id, func.max(Transaction.txn_date))
            .where(Transaction.account_id.in_(uploaded))
            .group_by(Transaction.account_id)
        ).all()
        last_upload = session.execute(
            select(StatementImport.account_id, func.max(StatementImport.date_to))
            .where(StatementImport.account_id.in_(uploaded))
            .group_by(StatementImport.account_id)
        ).all()
        for account_id, day in [*last_txn, *last_upload]:
            if day is not None and account_id is not None:
                covered[account_id] = max(covered.get(account_id, day), day)
    return covered


def answers_for(session: Session, user_id: uuid.UUID) -> dict[uuid.UUID, Answer]:
    rows = session.execute(select(SubscriptionFeedback).where(SubscriptionFeedback.user_id == user_id)).scalars()
    return {row.subscription_id: Answer(row.answer, row.answered_at) for row in rows}


def load_register(session: Session, user: User, now: datetime) -> tuple[Register, bool]:
    """The user's register and whether any consented account data was there to read."""
    today = now.astimezone(IST).date()
    accounts, rows = finance_rows(session, user.id, PURPOSES)
    covered = _coverage(session, accounts, today)
    infos = [
        AccountInfo(account.id, account.fip_name, account.masked_number, covered.get(account.id, today))
        for account in accounts
    ]
    txns = [
        TxnRow(
            account_id=row.account_id,
            txn_date=row.txn_date,
            amount=row.amount,
            type=row.type,
            category=row.category,
            narration=row.narration or "",
            counterparty=row.counterparty,
            evidence=Evidence(row.source, row.source_ref, row.observed_at),
        )
        for row in rows
    ]
    return build_register(user.id, txns, infos, today, answers_for(session, user.id)), bool(accounts)


# --- facts, views and alerts ----------------------------------------------------------------------------------


def _charge_fact(key: str, label: str, charge: _Charge) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": str(charge.amount),
        "date": charge.txn_date.isoformat(),
        **charge.evidence.as_dict(),
    }


def _calc(key: str, label: str, value: Any, how: str, today: date) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": str(value) if isinstance(value, Decimal) else value,
        "source": ENGINE,
        "source_ref": how,
        "observed_at": datetime.combine(today, datetime.min.time(), tzinfo=IST).isoformat(),
    }


def subscription_facts(sub: Subscription, today: date) -> list[dict[str, Any]]:
    facts = []
    if sub.latest is not None:
        facts.append(_charge_fact("amount", f"Charged on {format_day(sub.latest.txn_date)}", sub.latest))
    if sub.first is not None and sub.first is not sub.latest:
        facts.append(_charge_fact("first_charge", f"First charged on {format_day(sub.first.txn_date)}", sub.first))
    if sub.confirmed:
        facts.append(_calc("usual_amount", "Usual charge", sub.usual_amount, "median of the recurring charges", today))
    facts.append(
        _calc("yearly_cost", "Cost a year", sub.yearly_cost, f"amount x {sub.per_year} ({sub.cadence})", today)
    )
    facts.append(
        _calc(
            "next_expected",
            "Next charge expected",
            sub.next_expected.isoformat(),
            f"last charge + {sub.cadence}",
            today,
        )
    )
    if sub.price_extra is not None and sub.price_from is not None:
        facts.append(_calc("price_from", "Price before", sub.price_from, "median of the earlier charges", today))
        facts.append(_calc("price_extra", "Price rise", sub.price_extra, "latest charge - price before", today))
    if sub.missed_cycles:
        how = f"expected dates + grace days ({RULES_SOURCE}) passed"
        facts.append(_calc("missed_charges", "Expected charges that didn't come", sub.missed_cycles, how, today))
    return facts


def subscription_view(sub: Subscription, today: date) -> dict[str, Any]:
    return {
        "id": str(sub.id),
        "merchant": sub.merchant,
        "merchant_key": sub.merchant_key,
        "category": sub.kind,
        "txn_category": sub.category,
        "account": {"id": str(sub.account.id), "bank": sub.account.bank, "masked_number": sub.account.masked},
        "amount": str(sub.amount),
        "usual_amount": str(sub.usual_amount),
        "cadence": sub.cadence,
        "cadence_confirmed": sub.confirmed,
        "next_expected": sub.next_expected.isoformat(),
        "first_seen": sub.first_seen.isoformat(),
        "last_seen": sub.last_seen.isoformat(),
        "charges": sub.charges,
        "status": sub.status,
        "new": sub.new,
        "yearly_cost": str(sub.yearly_cost),
        "counted_in_totals": sub.counted,
        "price_change": None
        if sub.price_extra is None
        else {"from": str(sub.price_from), "to": str(sub.amount), "extra": str(sub.price_extra)},
        "missed_charges": sub.missed_cycles,
        "check_in": None
        if sub.check_in is None
        else {"key": sub.check_in.key, "reason": sub.check_in.reason, "due_on": sub.check_in.due_on.isoformat()},
        "duplicate_of": [str(other) for other in sub.duplicate_of],
        "feedback": None
        if sub.answer is None
        else {"answer": sub.answer.answer, "answered_at": sub.answer.answered_at.isoformat()},
        "facts": subscription_facts(sub, today),
    }


def totals_facts(register: Register) -> list[dict[str, Any]]:
    counted = register.counted
    return [
        _calc("count", "Subscriptions counted", len(counted), "known cadence, not stopped", register.today),
        _calc(
            "yearly_total",
            "Subscriptions a year",
            register.yearly_total,
            "sum of each subscription's latest price x charges a year",
            register.today,
        ),
        _calc("monthly_total", "Subscriptions a month", register.monthly_total, "yearly total / 12", register.today),
    ]


def register_view(register: Register, has_data: bool) -> dict[str, Any]:
    return {
        "as_of": register.today.isoformat(),
        "has_data": has_data,
        "subscriptions": [subscription_view(s, register.today) for s in register.subscriptions],
        "duplicates": [
            {
                "kind": d.kind,
                "ids": [str(m.id) for m in d.members],
                "merchants": [m.merchant for m in d.members],
                "yearly": str(d.yearly),
            }
            for d in register.duplicates
        ],
        "totals": {
            "count": len(register.counted),
            "monthly": str(register.monthly_total),
            "yearly": str(register.yearly_total),
        },
        "facts": totals_facts(register),
        "rules": {"source": RULES_SOURCE, "last_verified": subscription_rules().last_verified},
    }


def _day(value: date, language: str) -> str:
    if language == "en":
        return format_day(value)
    from core.assistant.replies import load_replies  # month names in Hindi and Marathi

    return load_replies().day(value, language)


def _texts(kind: str, values: dict[str, Any], rules: SubscriptionRules) -> dict[str, dict[str, str]]:
    """Title and body in every language. `values` maps a placeholder to a string or to {language: string}."""
    out: dict[str, dict[str, str]] = {}
    for language in LANGUAGES:
        filled = {k: (v[language] if isinstance(v, dict) else v) for k, v in values.items()}
        out[language] = {part: texts[language].format(**filled) for part, texts in rules.alert_text[kind].items()}
    return out


def _dated(value: date) -> dict[str, str]:
    return {language: _day(value, language) for language in LANGUAGES}


def _suggestion(kind: str, key: str, rules: SubscriptionRules) -> dict[str, Any]:
    """An alert suggestion as the apps read it: a kind and an English `text`, plus the text in every language and,
    for an answer, what PATCH /subscriptions/{id} takes."""
    texts = rules.suggestions[key]
    found: dict[str, Any] = {"kind": kind, "text": texts["en"], "texts": dict(texts)}
    if kind == "feedback":
        found["answer"] = key
    return found


def _draft(kind: str, key: str, severity: str, values: dict[str, Any], data: dict[str, Any]) -> AlertDraft:
    rules = subscription_rules()
    text = _texts(kind, values, rules)
    return AlertDraft(
        type=kind,
        dedupe_key=key,
        severity=severity,
        title=text["en"]["title"],
        body=text["en"]["body"],
        data={**data, "text": text},
    )


def alert_drafts(
    register: Register, *, skip_new_on: frozenset[uuid.UUID] = frozenset(), rules: SubscriptionRules | None = None
) -> list[AlertDraft]:
    """One draft per condition. `skip_new_on`: accounts whose new subscriptions the bill-alert job already reports
    (its `new_subscription` alert), so they aren't announced twice."""
    config = rules or subscription_rules()
    today = register.today
    drafts: list[AlertDraft] = []
    for sub in register.subscriptions:
        if sub.status == "paused_by_user":
            continue
        facts = subscription_facts(sub, today)
        base = {"subscription_id": str(sub.id), "merchant": sub.merchant, "status": sub.status, "facts": facts}
        cadence = config.cadence_words[sub.cadence]
        common = {
            "merchant": sub.merchant,
            "amount": format_inr(sub.amount),
            "yearly": format_inr(sub.yearly_cost),
            "cadence": cadence,
        }
        actions = [_suggestion("feedback", answer, config) for answer in ANSWERS]
        if sub.status == "marked_unused":
            # A late (`missed`) charge may still come, so only `stopped` ends the reminder.
            if sub.detected_status == "stopped":
                continue
            drafts.append(
                _draft(
                    "subscription_cancel_reminder",
                    f"subscription_cancel_reminder:{sub.id}",
                    "medium",
                    common,
                    {
                        **base,
                        "yearly_cost": str(sub.yearly_cost),
                        "suggestions": [_suggestion("cancel", "cancel", config)],
                    },
                )
            )
            continue
        if sub.status == "price_changed" and sub.latest and sub.price_from is not None and sub.price_extra:
            yearly_extra = (sub.price_extra * sub.per_year).quantize(_PAISA)
            facts.append(
                _calc(
                    "yearly_extra", "More a year", yearly_extra, f"price rise x {sub.per_year} ({sub.cadence})", today
                )
            )
            drafts.append(
                _draft(
                    "subscription_price_change",
                    f"subscription_price_change:{sub.id}:{sub.latest.txn_date.isoformat()}",
                    "medium",
                    {
                        **common,
                        "old": format_inr(sub.price_from),
                        "new": format_inr(sub.amount),
                        "extra": format_inr(sub.price_extra),
                        "yearly_extra": format_inr(yearly_extra),
                        "date": _dated(sub.latest.txn_date),
                    },
                    {
                        **base,
                        "from": str(sub.price_from),
                        "to": str(sub.amount),
                        "extra": str(sub.price_extra),
                        "suggestions": actions,
                    },
                )
            )
        if sub.status == "missed":
            drafts.append(
                _draft(
                    "subscription_missed",
                    f"subscription_missed:{sub.id}:{sub.next_expected.isoformat()}",
                    "low",
                    {**common, "expected": _dated(sub.next_expected)},
                    {**base, "expected_on": sub.next_expected.isoformat()},
                )
            )
        if sub.status == "stopped":
            drafts.append(
                _draft(
                    "subscription_stopped",
                    f"subscription_stopped:{sub.id}:{sub.last_seen.isoformat()}",
                    "low",
                    {**common, "last": _dated(sub.last_seen), "cycles": str(sub.missed_cycles)},
                    {**base, "last_seen": sub.last_seen.isoformat(), "missed_charges": sub.missed_cycles},
                )
            )
        if sub.check_in is not None and sub.first is not None:
            drafts.append(
                _draft(
                    "subscription_check_in",
                    f"subscription_check_in:{sub.id}:{sub.check_in.key}",
                    "low",
                    {**common, "first": _dated(sub.first_seen)},
                    {**base, "check_in": sub.check_in.reason, "suggestions": actions},
                )
            )
        if sub.new and sub.first is not None and sub.account.id not in skip_new_on:
            drafts.append(
                _draft(
                    "subscription_new",
                    f"subscription_new:{sub.id}",
                    "low",
                    {**common, "first": _dated(sub.first_seen)},
                    {**base, "suggestions": actions},
                )
            )
    for duplicate in register.duplicates:
        names = ", ".join(m.merchant for m in duplicate.members)
        facts = [
            fact
            for member in duplicate.members
            for fact in subscription_facts(member, today)
            if fact["key"] in ("amount", "yearly_cost")
        ]
        facts.append(_calc("duplicate_yearly", "Together a year", duplicate.yearly, "sum of their yearly costs", today))
        facts.append(_calc("duplicate_count", "Subscriptions of this kind", len(duplicate.members), "count", today))
        ids = sorted(str(m.id) for m in duplicate.members)
        members_key = hashlib.sha256(":".join(ids).encode()).hexdigest()[:16]
        drafts.append(
            _draft(
                "subscription_duplicate",
                f"subscription_duplicate:{duplicate.kind}:{members_key}",
                "low",
                {
                    "count": str(len(duplicate.members)),
                    "kind": config.kinds.get(duplicate.kind, config.kinds["other"]),
                    "names": names,
                    "yearly": format_inr(duplicate.yearly),
                },
                {
                    "category": duplicate.kind,
                    "subscription_ids": ids,
                    "merchants": [m.merchant for m in duplicate.members],
                    "facts": facts,
                },
            )
        )
    return drafts


# --- the job and the user's answers ---------------------------------------------------------------------------


class SubscriptionNotFound(LookupError):
    pass


def drafts_for(session: Session, user: User, now: datetime) -> list[AlertDraft]:
    register, _ = load_register(session, user, now)
    # New subscriptions on accounts the bill-alert job reads already get its `new_subscription` alert.
    covered = frozenset(account.id for account in load_finance(session, user.id, "bill_shock_alerts").accounts)
    return alert_drafts(register, skip_new_on=covered)


def sync_subscription_alerts(session: Session, user: User, now: datetime) -> SyncResult:
    return sync_alerts(session, user.id, ALERT_TYPES, drafts_for(session, user, now))


def record_answer(session: Session, user: User, sub_id: uuid.UUID, answer: str, now: datetime) -> Subscription:
    """Stores the user's answer (one per subscription; a new answer replaces the old), audits it and refreshes the
    subscription alerts at once: "not_using" raises the cancel reminder with the yearly cost, "ignore" silences
    the subscription, "using" closes its check-in."""
    if answer not in ANSWERS:
        raise ValueError(f"answer must be one of {list(ANSWERS)}")
    register, _ = load_register(session, user, now)
    sub = register.get(sub_id)
    if sub is None:
        raise SubscriptionNotFound("Subscription not found.")
    row = session.execute(
        select(SubscriptionFeedback).where(
            SubscriptionFeedback.user_id == user.id, SubscriptionFeedback.subscription_id == sub_id
        )
    ).scalar_one_or_none()
    previous = row.answer if row is not None else None
    if row is None:
        row = SubscriptionFeedback(user_id=user.id, subscription_id=sub_id)
        session.add(row)
    row.answer, row.answered_at = answer, now
    row.merchant, row.amount, row.cadence, row.yearly_cost = sub.merchant, sub.amount, sub.cadence, sub.yearly_cost
    session.flush()
    append_audit(
        session,
        action="subscription.feedback",
        actor_user_id=user.id,
        payload={"subscription": sub_id, "answer": answer, "previous": previous, "yearly_cost": str(sub.yearly_cost)},
    )
    sync_subscription_alerts(session, user, now)
    updated, _ = load_register(session, user, now)
    found = updated.get(sub_id)
    assert found is not None
    return found
