"""Bill-shock alerts (spec §6.7), deterministic, rules in config/rules/bill_shock.yaml.

Shock: the latest bill from a payee (debits in bill categories, grouped by account and payee) is at least `ratio`
times the median of the `history_occurrences` bills before it, and at least `min_increase` more, and was paid in
the last `recent_days`.
New subscription: a payee in a subscription category first paid within `new_subscription.within_days`.
"""

from __future__ import annotations

import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any

from core.money import format_day, format_inr
from core.rules import load_rule_file
from core.signals.context import TxnView, UserFinance


@dataclass(frozen=True)
class BillShockRules:
    ratio: Decimal
    history_occurrences: int
    min_increase: Decimal
    recent_days: int
    bill_categories: tuple[str, ...]
    labels: dict[str, str]
    new_subscription_categories: tuple[str, ...]
    new_subscription_days: int
    suggestions: dict[str, tuple[str, ...]]


@lru_cache
def bill_shock_rules() -> BillShockRules:
    data = load_rule_file("bill_shock")
    return BillShockRules(
        ratio=Decimal(str(data["ratio"])),
        history_occurrences=int(data["history_occurrences"]),
        min_increase=Decimal(str(data["min_increase"])),
        recent_days=int(data["recent_days"]),
        bill_categories=tuple(data["bill_categories"]),
        labels=dict(data["labels"]),
        new_subscription_categories=tuple(data["new_subscription"]["categories"]),
        new_subscription_days=int(data["new_subscription"]["within_days"]),
        suggestions={key: tuple(texts) for key, texts in data["suggestions"].items()},
    )


@dataclass(frozen=True)
class BillShock:
    account_id: uuid.UUID
    payee: str
    category: str
    latest: TxnView
    earlier: tuple[TxnView, ...]
    usual: Decimal
    extra: Decimal
    # latest / usual, to two decimals
    ratio: Decimal


@dataclass(frozen=True)
class NewSubscription:
    account_id: uuid.UUID
    payee: str
    category: str
    first: TxnView
    latest: TxnView
    payments: int


def _bills_by_payee(finance: UserFinance, categories: tuple[str, ...], today: date) -> dict[Any, list[TxnView]]:
    groups: dict[Any, list[TxnView]] = defaultdict(list)
    for txn in finance.transactions:
        if txn.type == "DEBIT" and txn.category in categories and txn.txn_date <= today:
            groups[(txn.account_id, txn.counterparty or txn.category)].append(txn)
    for rows in groups.values():
        rows.sort(key=lambda txn: txn.txn_date)
    return groups


def find_bill_shocks(finance: UserFinance, today: date, rules: BillShockRules | None = None) -> list[BillShock]:
    rules = rules or bill_shock_rules()
    shocks = []
    for (account_id, payee), rows in _bills_by_payee(finance, rules.bill_categories, today).items():
        latest = rows[-1]
        earlier = tuple(rows[-1 - rules.history_occurrences : -1])
        if len(earlier) < rules.history_occurrences or (today - latest.txn_date).days > rules.recent_days:
            continue
        usual = Decimal(statistics.median(txn.amount for txn in earlier)).quantize(Decimal("0.01"))
        if usual <= 0:
            continue
        extra = latest.amount - usual
        if latest.amount >= rules.ratio * usual and extra >= rules.min_increase:
            shocks.append(
                BillShock(
                    account_id=account_id,
                    payee=str(payee),
                    category=str(latest.category),
                    latest=latest,
                    earlier=earlier,
                    usual=usual,
                    extra=extra.quantize(Decimal("0.01")),
                    ratio=(latest.amount / usual).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                )
            )
    return sorted(shocks, key=lambda shock: (shock.latest.txn_date, shock.payee))


def find_new_subscriptions(
    finance: UserFinance, today: date, rules: BillShockRules | None = None
) -> list[NewSubscription]:
    rules = rules or bill_shock_rules()
    found = []
    since = today - timedelta(days=rules.new_subscription_days)
    for (account_id, payee), rows in _bills_by_payee(finance, rules.new_subscription_categories, today).items():
        if rows[0].txn_date >= since:
            found.append(
                NewSubscription(
                    account_id=account_id,
                    payee=str(payee),
                    category=str(rows[0].category),
                    first=rows[0],
                    latest=rows[-1],
                    payments=len(rows),
                )
            )
    return sorted(found, key=lambda sub: (sub.first.txn_date, sub.payee))


def _ratio_text(ratio: Decimal) -> str:
    return f"{ratio.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}\u00d7"


def shock_label(shock: BillShock, rules: BillShockRules | None = None) -> str:
    rules = rules or bill_shock_rules()
    return rules.labels.get(shock.category, "Bill")


def shock_title(shock: BillShock) -> str:
    return (
        f"{shock_label(shock)} of {format_inr(shock.latest.amount)} is {_ratio_text(shock.ratio)} your usual "
        f"{format_inr(shock.usual)}"
    )


def shock_body(shock: BillShock) -> str:
    return (
        f"You paid {format_inr(shock.latest.amount)} to {shock.payee} on {format_day(shock.latest.txn_date)}, "
        f"{format_inr(shock.extra)} more than the usual {format_inr(shock.usual)} (the median of your last "
        f"{len(shock.earlier)} bills)."
    )


def shock_suggestions(shock: BillShock, rules: BillShockRules | None = None) -> list[dict[str, Any]]:
    rules = rules or bill_shock_rules()
    texts = rules.suggestions.get(shock.category) or rules.suggestions["default"]
    return [
        {"kind": "suggestion", "text": text.format(extra=format_inr(shock.extra), usual=format_inr(shock.usual))}
        for text in texts
    ]


def subscription_title(sub: NewSubscription) -> str:
    return f"New subscription: {sub.payee}, {format_inr(sub.latest.amount)} since {format_day(sub.first.txn_date)}"


def _fact(key: str, label: str, txn: TxnView) -> dict[str, Any]:
    evidence = txn.evidence.as_dict() if txn.evidence else {}
    return {"key": key, "label": label, "value": str(txn.amount), "date": txn.txn_date.isoformat(), **evidence}


def shock_facts(shock: BillShock) -> list[dict[str, Any]]:
    facts = [_fact("latest_bill", f"Paid on {format_day(shock.latest.txn_date)}", shock.latest)]
    facts += [
        _fact(f"earlier_bill_{i}", f"Paid on {format_day(t.txn_date)}", t) for i, t in enumerate(shock.earlier, 1)
    ]
    method = {"source": "core.signals.bill_shock", "observed_at": facts[0].get("observed_at")}
    facts.append(
        {
            "key": "usual",
            "label": "Usual bill",
            "value": str(shock.usual),
            "source_ref": "median of earlier bills",
            **method,
        }
    )
    facts.append(
        {"key": "extra", "label": "Above usual", "value": str(shock.extra), "source_ref": "latest - usual", **method}
    )
    return facts


def subscription_facts(sub: NewSubscription) -> list[dict[str, Any]]:
    facts = [_fact("first_payment", f"First paid on {format_day(sub.first.txn_date)}", sub.first)]
    if sub.latest is not sub.first:
        facts.append(_fact("latest_payment", f"Last paid on {format_day(sub.latest.txn_date)}", sub.latest))
    return facts
