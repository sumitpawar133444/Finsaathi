"""Normalisation (spec §5.5): FI data -> accounts, transactions and policies, with categories and recurring flags.

Deterministic and rules-first. Categories come from config/rules/categories.yaml; an optional `fallback`
callable (an LLM, later) is consulted only for narrations no rule matches, and `category_source` records which.
Recurring detection follows config/rules/recurring.yaml.
"""

from __future__ import annotations

import re
import statistics
import uuid
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any, Literal

from sqlalchemy.orm import Session

from core.rules import load_rule_file
from db.models import Account, FISnapshot, Holding, Policy, PolicyClause, Transaction
from integrations.aa.provider import FIData, FITransaction

CategorySource = Literal["rules", "llm", "fallback"]
CategoryFallback = Callable[[str, str], str | None]

_RECURRING_NAMESPACE = uuid.UUID("6f1e5a52-6a7f-4b0e-9a55-3f2f6c1d0b11")


# --- Categories -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CategoryRule:
    category: str
    pattern: re.Pattern[str]
    type: str | None = None


@dataclass(frozen=True)
class CategoryRules:
    rules: tuple[CategoryRule, ...]
    fallback_category: str


@lru_cache
def category_rules() -> CategoryRules:
    data = load_rule_file("categories")
    rules = tuple(
        CategoryRule(
            category=item["category"], pattern=re.compile(item["pattern"], re.IGNORECASE), type=item.get("type")
        )
        for item in data["rules"]
    )
    return CategoryRules(rules=rules, fallback_category=str(data["fallback_category"]))


def categorise(
    narration: str, txn_type: str, *, rules: CategoryRules | None = None, fallback: CategoryFallback | None = None
) -> tuple[str, CategorySource]:
    config = rules or category_rules()
    for rule in config.rules:
        if (rule.type is None or rule.type == txn_type) and rule.pattern.search(narration):
            return rule.category, "rules"
    if fallback is not None:
        guess = fallback(narration, txn_type)
        if guess:
            return guess, "llm"
    return config.fallback_category, "fallback"


# --- Counterparties -------------------------------------------------------------------------------------------

_UPI_SLASHED = re.compile(r"^UPI/(?:CR|DR)/[^/]*/(?P<name>[^/]+)", re.IGNORECASE)
_NOISE = re.compile(r"[^A-Z ]+")


def counterparty_key(narration: str, counterparty: str | None = None) -> str:
    """A stable grouping key: the stated counterparty, the payee in a UPI narration, or the narration minus digits.

    TODO(verify): narration formats differ by bank; extend with patterns from real sandbox data.
    """
    if counterparty:
        return _squash(counterparty)
    match = _UPI_SLASHED.match(narration.strip())
    if match:
        return _squash(match.group("name"))
    return _squash(narration)


def _squash(text: str) -> str:
    return " ".join(_NOISE.sub(" ", text.upper()).split())


# --- Recurring detection --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RecurringRules:
    amount_tolerance: Decimal
    day_tolerance: int
    min_occurrences: int
    min_gap_days: int
    max_gap_days: int
    max_counterparty_txns_per_month: Decimal
    emi_candidate_modes: frozenset[str]
    not_emi_categories: frozenset[str]


@lru_cache
def recurring_rules() -> RecurringRules:
    data = load_rule_file("recurring")
    return RecurringRules(
        amount_tolerance=Decimal(str(data["amount_tolerance_pct"])) / 100,
        day_tolerance=int(data["day_of_month_tolerance"]),
        min_occurrences=int(data["min_occurrences"]),
        min_gap_days=int(data["min_gap_days"]),
        max_gap_days=int(data["max_gap_days"]),
        max_counterparty_txns_per_month=Decimal(str(data["max_counterparty_txns_per_month"])),
        emi_candidate_modes=frozenset(data["emi_candidate_modes"]),
        not_emi_categories=frozenset(data["not_emi_categories"]),
    )


@dataclass(frozen=True)
class RecurringCandidate:
    index: int
    txn_date: date
    amount: Decimal
    type: str
    key: str


@dataclass
class RecurringGroup:
    key: str
    type: str
    members: list[RecurringCandidate] = field(default_factory=list)

    @property
    def typical_amount(self) -> Decimal:
        return Decimal(statistics.median(member.amount for member in self.members))

    @property
    def typical_day(self) -> int:
        return int(statistics.median_low(member.txn_date.day for member in self.members))


def _day_distance(a: int, b: int) -> int:
    gap = abs(a - b)
    return min(gap, 31 - gap)  # the 30th and the 2nd are 3 days apart across a month end


def _fits(group: RecurringGroup, item: RecurringCandidate, rules: RecurringRules) -> bool:
    typical = group.typical_amount
    gap = (item.txn_date - group.members[-1].txn_date).days
    return (
        abs(item.amount - typical) <= typical * rules.amount_tolerance
        and _day_distance(item.txn_date.day, group.typical_day) <= rules.day_tolerance
        and rules.min_gap_days <= gap <= rules.max_gap_days
    )


def detect_recurring(
    candidates: Iterable[RecurringCandidate], rules: RecurringRules | None = None
) -> list[RecurringGroup]:
    """Monthly streams: same key and type, amount within tolerance, day within tolerance, monthly gaps."""
    config = rules or recurring_rules()
    by_key: dict[tuple[str, str], list[RecurringCandidate]] = defaultdict(list)
    for candidate in candidates:
        by_key[(candidate.type, candidate.key)].append(candidate)
    found: list[RecurringGroup] = []
    for (txn_type, key), items in sorted(by_key.items()):
        open_groups: list[RecurringGroup] = []
        for item in sorted(items, key=lambda candidate: (candidate.txn_date, candidate.index)):
            target = next((group for group in open_groups if _fits(group, item, config)), None)
            if target is None:
                open_groups.append(RecurringGroup(key=key, type=txn_type, members=[item]))
            else:
                target.members.append(item)
        found.extend(
            group
            for group in open_groups
            if len(group.members) >= config.min_occurrences and _density_ok(group, items, config)
        )
    return found


_DAYS_PER_MONTH = Decimal("30.44")


def _density_ok(group: RecurringGroup, items: Sequence[RecurringCandidate], rules: RecurringRules) -> bool:
    first, last = group.members[0].txn_date, group.members[-1].txn_date
    in_span = sum(1 for item in items if first <= item.txn_date <= last)
    months = max(Decimal((last - first).days) / _DAYS_PER_MONTH, Decimal(1))
    return in_span / months <= rules.max_counterparty_txns_per_month


def is_emi_candidate(txn: Transaction, rules: RecurringRules | None = None) -> bool:
    """A recurring NACH/ACH debit not already known to be something else (spec §5.5)."""
    config = rules or recurring_rules()
    return (
        txn.type == "DEBIT"
        and txn.is_recurring
        and txn.mode.upper() in config.emi_candidate_modes
        and (txn.category or "") not in config.not_emi_categories
    )


# --- Ingest ---------------------------------------------------------------------------------------------------


@dataclass
class IngestResult:
    snapshots: int = 0
    accounts: int = 0
    transactions: int = 0
    recurring_groups: int = 0
    policies: int = 0
    holdings: int = 0
    skipped: list[str] = field(default_factory=list)

    def as_counts(self) -> dict[str, Any]:
        counts: dict[str, Any] = {
            "snapshots": self.snapshots,
            "accounts": self.accounts,
            "transactions": self.transactions,
            "recurring_groups": self.recurring_groups,
            "policies": self.policies,
        }
        if self.holdings:
            counts["holdings"] = self.holdings
        counts["skipped"] = list(self.skipped)
        return counts


def normalise_fi_data(
    session: Session,
    *,
    user_id: uuid.UUID,
    consent_id: uuid.UUID,
    snapshot: FISnapshot,
    fi: FIData,
    source: str,
    fallback: CategoryFallback | None = None,
) -> IngestResult:
    result = IngestResult()
    observed_at = snapshot.fetched_at
    if fi.account is not None:
        account = Account(
            id=uuid.uuid4(),
            user_id=user_id,
            consent_id=consent_id,
            fi_type=fi.fi_type,
            masked_number=fi.account.masked_number,
            fip_name=fi.fip_name,
            current_balance=fi.account.current_balance,
            as_of=fi.account.balance_as_of,
            source=source,
            source_ref=f"fi_snapshot:{snapshot.id}",
            observed_at=observed_at,
        )
        session.add(account)
        session.flush()
        result.accounts += 1
        rows = _transaction_rows(account, fi.account.transactions, snapshot, source, observed_at, fallback)
        groups = detect_recurring(
            RecurringCandidate(
                index=i,
                txn_date=txn.txn_date,
                amount=txn.amount,
                type=txn.type,
                key=counterparty_key(txn.narration, txn.counterparty),
            )
            for i, txn in enumerate(fi.account.transactions)
        )
        for group in groups:
            group_id = uuid.uuid5(
                _RECURRING_NAMESPACE, f"{user_id}:{fi.fip_id}:{fi.account.masked_number}:{group.type}:{group.key}"
            )
            for member in group.members:
                rows[member.index].is_recurring = True
                rows[member.index].recurring_group_id = group_id
        session.add_all(rows)
        result.transactions += len(rows)
        result.recurring_groups += len(groups)
    if fi.policy is not None:
        policy = Policy(
            id=uuid.uuid4(),
            user_id=user_id,
            consent_id=consent_id,
            insurer=fi.policy.insurer,
            policy_number_masked=fi.policy.policy_number_masked,
            type=fi.policy.policy_type,
            sum_insured=fi.policy.sum_insured,
            room_rent_cap_type=fi.policy.room_rent_cap_type,
            room_rent_cap_value=fi.policy.room_rent_cap_value,
            copay_pct=fi.policy.copay_pct,
            waiting_periods=dict(fi.policy.waiting_periods),
            renewal_date=fi.policy.renewal_date,
            source=source,
            source_ref=f"fi_snapshot:{snapshot.id}",
            observed_at=observed_at,
        )
        session.add(policy)
        session.flush()
        session.add_all(PolicyClause(policy_id=policy.id, clause_ref=ref, text=text) for ref, text in fi.policy.clauses)
        result.policies += 1
    if fi.holding is not None:
        session.add(
            Holding(
                id=uuid.uuid4(),
                user_id=user_id,
                consent_id=consent_id,
                fi_type=fi.fi_type,
                asset_class=fi.holding.asset_class,
                name=fi.holding.name,
                institution=fi.holding.institution,
                masked_ref=fi.holding.masked_ref,
                units=fi.holding.units,
                current_value=fi.holding.current_value,
                cost_value=fi.holding.cost_value,
                valued_on=fi.holding.valued_on,
                details=dict(fi.holding.details),
                source=source,
                source_ref=f"fi_snapshot:{snapshot.id}",
                observed_at=observed_at,
            )
        )
        result.holdings += 1
    if fi.account is None and fi.policy is None and fi.holding is None:
        result.skipped.append(f"{fi.fip_id}:{fi.fi_type}")
    session.flush()
    return result


def _transaction_rows(
    account: Account,
    transactions: Sequence[FITransaction],
    snapshot: FISnapshot,
    source: str,
    observed_at: datetime,
    fallback: CategoryFallback | None,
) -> list[Transaction]:
    rows: list[Transaction] = []
    for txn in transactions:
        category, category_source = categorise(txn.narration, txn.type, fallback=fallback)
        rows.append(
            Transaction(
                account_id=account.id,
                txn_date=txn.txn_date,
                amount=txn.amount,
                type=txn.type,
                mode=txn.mode,
                narration=txn.narration,
                counterparty=txn.counterparty,
                category=category,
                category_source=category_source,
                is_recurring=False,
                source=source,
                source_ref=f"fi_snapshot:{snapshot.id}#{txn.txn_id}",
                observed_at=observed_at,
            )
        )
    return rows
