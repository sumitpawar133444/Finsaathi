"""Builders for synthetic signal-engine inputs (no database)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from core.signals.context import AccountView, Evidence, Household, PolicyView, Stream, TxnView, UserFinance

OBSERVED = datetime(2026, 12, 2, 13, 30, tzinfo=UTC)


def evidence(ref: str) -> Evidence:
    return Evidence(source="test", source_ref=ref, observed_at=OBSERVED)


def account(balance: str, as_of: date = date(2026, 12, 2), name: str = "salary") -> AccountView:
    return AccountView(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, name),
        fip_name=f"{name} bank",
        masked_number=f"XX{name}",
        balance=Decimal(balance),
        as_of=as_of,
        evidence=evidence(f"account:{name}"),
    )


def stream(
    acct: AccountView,
    txn_type: str,
    amount: str,
    day: int,
    last: date,
    *,
    category: str,
    mode: str = "NEFT",
    counterparty: str | None = None,
) -> Stream:
    return Stream(
        group_id=uuid.uuid4(),
        account_id=acct.id,
        type=txn_type,
        category=category,
        mode=mode,
        amount=Decimal(amount),
        day=day,
        last_date=last,
        occurrences=6,
        counterparty=counterparty,
        evidence=evidence(f"stream:{category}:{day}"),
    )


def daily_spend(
    acct: AccountView, amount: str, end: date = date(2026, 12, 2), days: int = 90, category: str = "groceries"
) -> list[TxnView]:
    return [
        TxnView(acct.id, end - timedelta(days=n), Decimal(amount), "DEBIT", "UPI", category, False, None)
        for n in range(days)
    ]


def finance(
    accounts: list[AccountView], streams: list[Stream] | None = None, transactions: list[TxnView] | None = None
) -> UserFinance:
    return UserFinance(accounts=tuple(accounts), transactions=tuple(transactions or []), streams=tuple(streams or []))


def policy(
    sum_insured: str = "300000",
    *,
    cap_type: str = "none",
    cap_value: str | None = None,
    copay: str = "0",
    owner: str = "Your",
    renewal: date | None = date(2027, 3, 15),
    waiting: dict[str, Any] | None = None,
    clauses: tuple[tuple[str, str], ...] = (),
    insurer: str = "Test Insurer",
) -> PolicyView:
    return PolicyView(
        id=uuid.uuid4(),
        owner_user_id=uuid.uuid4(),
        owner_label=owner,
        insurer=insurer,
        sum_insured=Decimal(sum_insured),
        room_rent_cap_type=cap_type,
        room_rent_cap_value=Decimal(cap_value) if cap_value else None,
        copay_pct=Decimal(copay),
        waiting_periods=waiting or {},
        renewal_date=renewal,
        clauses=clauses,
        evidence=evidence("policy"),
    )


def household(*, circle: bool = True, nominee: bool = False, vault: int = 1, consent: bool = True) -> Household:
    return Household(
        in_family_circle=circle, has_nominee_details=nominee, vault_documents=vault, active_alert_consent=consent
    )
