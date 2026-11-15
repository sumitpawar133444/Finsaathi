"""Loads data/fixtures/rahul/scenario.json (synthetic) and expands it into concrete transactions.

Shared by the dev seed and the mock Account Aggregator, so both serve exactly the same records.

The JSON describes recurring flows and a daily spending pattern instead of listing ~400 rows, so the numbers that
matter (salary, EMI, closing balances) stay readable. Expansion is deterministic: same file, same rows.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.config import get_settings

TxnType = Literal["CREDIT", "DEBIT"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FixtureUser(_Model):
    name: str
    phone: str = Field(pattern=r"^\+910\d{9}$")  # invalid +91 0 prefix: never a real subscriber
    dob: date
    city: str
    language: Literal["en", "hi", "mr", "hinglish"]
    preferences: dict[str, Any] = Field(default_factory=dict)


class FixtureMember(_Model):
    user: str
    relation: str
    owner_alias: str | None = None
    status: Literal["invited", "active", "revoked"]
    scopes: list[str]
    granted_at: datetime


class FixtureFamilyCircle(_Model):
    owner: str
    members: list[FixtureMember]


class FixtureConsent(_Model):
    key: str
    user: str
    provider: str
    template: str
    consent_handle: str
    consent_id: str
    status: str
    purpose_code: str
    purpose_code_note: str | None = None
    fi_types: list[str]
    data_range_from: date
    data_range_to: date
    data_life: str
    frequency: str
    approved_at: datetime
    expires_in_days: int = Field(gt=0)
    fetched_at: datetime
    playbook: str | None = None
    consent_types: tuple[Literal["SUMMARY", "TRANSACTIONS"], ...] = ("SUMMARY", "TRANSACTIONS")


class FixtureCreditConsent(_Model):
    key: str
    user: str
    granted_at: datetime
    note: str | None = None


class FixtureHolding(_Model):
    """An investment an FIP would share through the AA (M12), served by the mock only for its `fi_type`."""

    key: str
    user: str
    fi_type: str
    fi_type_note: str | None = None
    fip_id: str
    fip_name: str
    asset_class: Literal["fixed_deposit", "mutual_fund", "equity", "gold", "retirement"]
    name: str
    masked_ref: str
    units: Decimal | None = None
    current_value: Decimal = Field(ge=0)
    cost_value: Decimal | None = None
    valued_on: date
    details: dict[str, Any] = Field(default_factory=dict)


class FixtureAccount(_Model):
    key: str
    user: str
    consent: str
    fip_id: str
    fip_name: str
    fi_type: str
    masked_number: str
    closing_balance: Decimal


class FixtureMirror(_Model):
    account: str
    type: TxnType
    counterparty: str
    narration: str


class FixtureRecurring(_Model):
    key: str
    account: str
    type: TxnType
    mode: str
    category: str
    counterparty: str
    narration: str
    day: int = Field(ge=1, le=28)
    amount: Decimal | None = None
    amounts_by_month: dict[str, Decimal] | None = None
    amounts_by_month_note: str | None = None
    day_overrides: dict[str, int] = Field(default_factory=dict)
    mirror: FixtureMirror | None = None

    @model_validator(mode="after")
    def _one_amount_source(self) -> FixtureRecurring:
        if (self.amount is None) == (self.amounts_by_month is None):
            raise ValueError(f"recurring {self.key}: give exactly one of amount or amounts_by_month")
        return self

    def amount_for(self, month: str) -> Decimal | None:
        if self.amount is not None:
            return self.amount
        assert self.amounts_by_month is not None
        return self.amounts_by_month.get(month)


class FixtureOneOff(_Model):
    account: str
    date: date
    type: TxnType
    mode: str
    category: str
    counterparty: str
    narration: str
    amount: Decimal


class FixtureDiscretionary(_Model):
    account: str
    mode: str
    category: str
    note: str
    daily_amounts_cycle: list[Decimal] = Field(min_length=1)
    merchants: list[str] = Field(min_length=1)


class FixtureTransactions(_Model):
    history_start: date
    history_end: date
    recurring: list[FixtureRecurring]
    one_off: list[FixtureOneOff]
    discretionary: FixtureDiscretionary


class FixtureClause(_Model):
    clause_ref: str
    text: str


class FixturePolicy(_Model):
    key: str
    user: str
    insurer: str
    policy_number_masked: str
    type: str
    sum_insured: Decimal
    room_rent_cap_type: Literal["none", "percent_of_sum_insured", "fixed_per_day"]
    room_rent_cap_value: Decimal | None
    copay_pct: Decimal
    waiting_periods: dict[str, Any]
    renewal_date: date | None
    source: str
    source_ref: str
    observed_at: datetime
    clauses: list[FixtureClause]


class FixtureVaultDocument(_Model):
    key: str
    uploaded_by: str
    owner: str
    doc_type: str
    storage_key: str
    tags: list[str]
    title: str | None = None


class FixtureGoal(_Model):
    key: str
    user: str
    name: str
    type: Literal[
        "emergency_fund", "home", "vehicle", "education", "wedding", "travel", "retirement", "debt_repayment", "custom"
    ]
    target_amount: Decimal = Field(gt=0)
    target_date: date | None
    current_savings: Decimal = Field(ge=0)
    monthly_contribution: Decimal | None = Field(default=None, ge=0)
    priority: Literal["high", "medium", "low"]
    status: Literal["active", "paused", "completed"]
    created_at: datetime


class RahulScenario(_Model):
    model_config = ConfigDict(extra="forbid", frozen=True)

    fixture_id: str
    synthetic: Literal[True]
    notice: str
    timezone: str
    anchor: datetime
    anchor_note: str
    timeline: dict[str, datetime]
    users: dict[str, FixtureUser]
    family_circle: FixtureFamilyCircle
    aa_consents: list[FixtureConsent]
    credit_consents: list[FixtureCreditConsent] = Field(default_factory=list)
    holdings: list[FixtureHolding] = Field(default_factory=list)
    accounts: list[FixtureAccount]
    transactions: FixtureTransactions
    policies: list[FixturePolicy]
    vault_documents: list[FixtureVaultDocument]
    goals: list[FixtureGoal] = Field(default_factory=list)
    later: dict[str, Any]
    expected: dict[str, Any]

    @model_validator(mode="after")
    def _references_resolve(self) -> RahulScenario:
        users = set(self.users)
        consents = {consent.key for consent in self.aa_consents}
        accounts = {account.key for account in self.accounts}
        problems = [
            *(f"member {m.user}" for m in self.family_circle.members if m.user not in users),
            *(f"consent user {c.user}" for c in self.aa_consents if c.user not in users),
            *(f"account consent {a.consent}" for a in self.accounts if a.consent not in consents),
            *(f"recurring account {r.account}" for r in self.transactions.recurring if r.account not in accounts),
            *(f"one-off account {o.account}" for o in self.transactions.one_off if o.account not in accounts),
            *(f"policy user {p.user}" for p in self.policies if p.user not in users),
            *(f"goal user {g.user}" for g in self.goals if g.user not in users),
            *(f"holding user {h.user}" for h in self.holdings if h.user not in users),
            *(f"credit consent user {c.user}" for c in self.credit_consents if c.user not in users),
        ]
        if self.family_circle.owner not in users:
            problems.append(f"circle owner {self.family_circle.owner}")
        if self.transactions.discretionary.account not in accounts:
            problems.append("discretionary account")
        if problems:
            raise ValueError("unresolved fixture references: " + ", ".join(problems))
        return self


@dataclass(frozen=True)
class FixtureTxn:
    ref: str
    account: str
    txn_date: date
    type: TxnType
    mode: str
    amount: Decimal
    counterparty: str
    narration: str
    category: str
    recurring_key: str | None


def fixture_path() -> Path:
    return get_settings().fixtures_dir / "rahul" / "scenario.json"


@lru_cache
def _load(path: Path) -> RahulScenario:
    return RahulScenario.model_validate_json(path.read_text(encoding="utf-8"))


def load_scenario(path: Path | None = None) -> RahulScenario:
    return _load(path or fixture_path())


def _months(start: date, end: date) -> list[tuple[int, int]]:
    months, year, month = [], start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def expand_transactions(scenario: RahulScenario) -> list[FixtureTxn]:
    spec = scenario.transactions
    start, end = spec.history_start, spec.history_end
    rows: list[FixtureTxn] = []

    for year, month in _months(start, end):
        label = f"{year:04d}-{month:02d}"
        for item in spec.recurring:
            amount = item.amount_for(label)
            day = item.day_overrides.get(label, item.day)
            if amount is None or day > calendar.monthrange(year, month)[1]:
                continue
            when = date(year, month, day)
            if not start <= when <= end:
                continue
            ref = f"SYN-{item.key.upper()}-{when:%Y%m%d}"
            rows.append(
                FixtureTxn(
                    ref,
                    item.account,
                    when,
                    item.type,
                    item.mode,
                    amount,
                    item.counterparty,
                    item.narration,
                    item.category,
                    item.key,
                )
            )
            if item.mirror:
                rows.append(
                    FixtureTxn(
                        f"{ref}-M",
                        item.mirror.account,
                        when,
                        item.mirror.type,
                        item.mode,
                        amount,
                        item.mirror.counterparty,
                        item.mirror.narration,
                        item.category,
                        item.key,
                    )
                )

    for index, one_off in enumerate(spec.one_off):
        if start <= one_off.date <= end:
            rows.append(
                FixtureTxn(
                    f"SYN-ONEOFF-{one_off.date:%Y%m%d}-{index}",
                    one_off.account,
                    one_off.date,
                    one_off.type,
                    one_off.mode,
                    one_off.amount,
                    one_off.counterparty,
                    one_off.narration,
                    one_off.category,
                    None,
                )
            )

    daily = spec.discretionary
    for offset in range((end - start).days + 1):
        when = start + timedelta(days=offset)
        merchant = daily.merchants[offset % len(daily.merchants)]
        rows.append(
            FixtureTxn(
                f"SYN-UPI-{when:%Y%m%d}",
                daily.account,
                when,
                "DEBIT",
                daily.mode,
                daily.daily_amounts_cycle[offset % len(daily.daily_amounts_cycle)],
                merchant,
                f"UPI DR {merchant.upper()}",
                daily.category,
                None,
            )
        )

    return sorted(rows, key=lambda row: (row.txn_date, row.account, row.type != "CREDIT", row.ref))


def signed(txn: FixtureTxn) -> Decimal:
    return txn.amount if txn.type == "CREDIT" else -txn.amount


def opening_balances(scenario: RahulScenario, rows: list[FixtureTxn]) -> dict[str, Decimal]:
    """The balance each account must start the history with to close at its fixture closing_balance."""
    return {
        account.key: account.closing_balance - sum((signed(r) for r in rows if r.account == account.key), Decimal(0))
        for account in scenario.accounts
    }


def daily_closing_balances(scenario: RahulScenario, rows: list[FixtureTxn], account: str) -> dict[date, Decimal]:
    balance = opening_balances(scenario, rows)[account]
    by_day: dict[date, Decimal] = {}
    spec = scenario.transactions
    for offset in range((spec.history_end - spec.history_start).days + 1):
        day = spec.history_start + timedelta(days=offset)
        balance += sum((signed(r) for r in rows if r.account == account and r.txn_date == day), Decimal(0))
        by_day[day] = balance
    return by_day
