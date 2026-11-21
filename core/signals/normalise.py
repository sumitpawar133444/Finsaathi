"""Normalisation (spec §5.5): FI data -> accounts, transactions and policies, with categories and recurring flags.

Deterministic and rules-first. Categories come from the user's own learned rules first (C4, category_source
"learned"), then config/rules/categories.yaml; an optional `fallback` callable (an LLM, later) is consulted only for
narrations no rule matches, and `category_source` records which. Recurring detection follows
config/rules/recurring.yaml.

`normalise_transactions` turns any source's rows (AA transactions, statement uploads in core/ingest) into
Transaction rows with categories and recurring groups, so every source is categorised the same way.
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
from typing import Any, Literal, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.rules import load_rule_file
from db.models import Account, FISnapshot, Holding, Policy, PolicyClause, Transaction, UserCategoryRule
from integrations.aa.provider import FIData

CategorySource = Literal["rules", "llm", "fallback", "user", "learned"]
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


@lru_cache
def category_names() -> tuple[str, ...]:
    """Every category the global rules can give, the fallback included, in rule order."""
    config = category_rules()
    names = dict.fromkeys(rule.category for rule in config.rules)
    names[config.fallback_category] = None
    return tuple(names)


@dataclass(frozen=True)
class UserRule:
    """One of the user's learned category rules (db UserCategoryRule), as categorise() needs it."""

    id: uuid.UUID
    match_kind: str
    match_value: str
    category: str
    txn_type: str | None = None
    amount_min: Decimal | None = None
    amount_max: Decimal | None = None

    def matches(self, narration: str, txn_type: str, amount: Decimal | None, counterparty: str | None) -> bool:
        if self.txn_type is not None and self.txn_type != txn_type:
            return False
        if self.amount_min is not None or self.amount_max is not None:
            if amount is None:
                return False
            if self.amount_min is not None and amount < self.amount_min:
                return False
            if self.amount_max is not None and amount > self.amount_max:
                return False
        if self.match_kind == "counterparty":
            return counterparty_key(narration, counterparty) == _squash(self.match_value)
        if self.match_kind == "narration_contains":
            wanted = _squash(self.match_value)
            return bool(wanted) and f" {wanted} " in f" {_squash(narration)} "
        if self.match_kind == "upi_handle":
            return self.match_value.lower() in upi_handles(narration)
        return False


@dataclass(frozen=True)
class Categorised:
    category: str
    source: CategorySource
    # The learned rule that gave the category (source "learned").
    rule_id: uuid.UUID | None = None


def categorise_detailed(
    narration: str,
    txn_type: str,
    *,
    amount: Decimal | None = None,
    counterparty: str | None = None,
    user_rules: Sequence[UserRule] = (),
    rules: CategoryRules | None = None,
    fallback: CategoryFallback | None = None,
) -> Categorised:
    """The user's rules first (in the order given), then the global rules, then the fallback."""
    for user_rule in user_rules:
        if user_rule.matches(narration, txn_type, amount, counterparty):
            return Categorised(user_rule.category, "learned", user_rule.id)
    config = rules or category_rules()
    for rule in config.rules:
        if (rule.type is None or rule.type == txn_type) and rule.pattern.search(narration):
            return Categorised(rule.category, "rules")
    if fallback is not None:
        guess = fallback(narration, txn_type)
        if guess:
            return Categorised(guess, "llm")
    return Categorised(config.fallback_category, "fallback")


def categorise(
    narration: str,
    txn_type: str,
    *,
    rules: CategoryRules | None = None,
    fallback: CategoryFallback | None = None,
    user_rules: Sequence[UserRule] = (),
    amount: Decimal | None = None,
    counterparty: str | None = None,
) -> tuple[str, CategorySource]:
    found = categorise_detailed(
        narration,
        txn_type,
        amount=amount,
        counterparty=counterparty,
        user_rules=user_rules,
        rules=rules,
        fallback=fallback,
    )
    return found.category, found.source


def user_rule_of(row: UserCategoryRule) -> UserRule:
    return UserRule(
        id=row.id,
        match_kind=row.match_kind,
        match_value=row.match_value,
        category=row.category,
        txn_type=row.txn_type,
        amount_min=row.amount_min,
        amount_max=row.amount_max,
    )


def active_user_rules(session: Session, user_id: uuid.UUID, *, exclude: uuid.UUID | None = None) -> list[UserRule]:
    """The user's live rules, newest first: a later correction wins over an older one."""
    query = select(UserCategoryRule).where(UserCategoryRule.user_id == user_id, UserCategoryRule.disabled_at.is_(None))
    if exclude is not None:
        query = query.where(UserCategoryRule.id != exclude)
    rows = session.execute(query.order_by(UserCategoryRule.created_at.desc(), UserCategoryRule.id)).scalars()
    return [user_rule_of(row) for row in rows]


# --- Counterparties -------------------------------------------------------------------------------------------

_UPI_SLASHED = re.compile(r"^UPI/(?:CR|DR)/[^/]*/(?P<name>[^/]+)", re.IGNORECASE)
_NOISE = re.compile(r"[^A-Z ]+")
# No "-" in the name part: bank narrations use it as a separator ("UPI-ZOMATO-zomato@hdfcbank-...").
_UPI_HANDLE = re.compile(r"(?<![\w.])[a-z0-9][a-z0-9._]{1,63}@[a-z][a-z0-9]{1,31}(?![\w@])", re.IGNORECASE)


def upi_handles(narration: str) -> list[str]:
    """UPI IDs (VPAs) written in a narration, lower case: "UPI/DR/123/SWIGGY/swiggy@icici" -> ["swiggy@icici"]."""
    return [handle.lower() for handle in _UPI_HANDLE.findall(narration)]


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


class TxnLike(Protocol):
    """What normalisation needs from a source's row: an AA FITransaction or a statement RawTxn."""

    @property
    def txn_date(self) -> date: ...
    @property
    def amount(self) -> Decimal: ...
    @property
    def type(self) -> str: ...
    @property
    def mode(self) -> str: ...
    @property
    def narration(self) -> str: ...
    @property
    def counterparty(self) -> str | None: ...


def build_transactions(
    account: Account,
    txns: Sequence[TxnLike],
    *,
    source: str,
    source_refs: Sequence[str],
    observed_at: datetime,
    fallback: CategoryFallback | None = None,
    user_rules: Sequence[UserRule] = (),
) -> list[Transaction]:
    """Categorised Transaction rows for `account` (not yet recurring-flagged), one per txn with its source_ref."""
    if len(source_refs) != len(txns):
        raise ValueError("one source_ref per transaction")
    rows: list[Transaction] = []
    for txn, ref in zip(txns, source_refs, strict=True):
        found = categorise_detailed(
            txn.narration,
            txn.type,
            amount=txn.amount,
            counterparty=txn.counterparty,
            user_rules=user_rules,
            fallback=fallback,
        )
        rows.append(
            Transaction(
                account_id=account.id,
                txn_date=txn.txn_date,
                amount=txn.amount,
                type=txn.type,
                mode=txn.mode,
                narration=txn.narration,
                counterparty=txn.counterparty,
                category=found.category,
                category_source=found.source,
                category_rule_id=found.rule_id,
                is_recurring=False,
                source=source,
                source_ref=ref,
                observed_at=observed_at,
            )
        )
    return rows


def assign_recurring(rows: Sequence[Transaction], scope: str) -> int:
    """Flag monthly streams among `rows` (all of one account), replacing earlier flags. Group ids are stable for
    the same scope, type and counterparty key. Returns the number of streams."""
    for row in rows:
        row.is_recurring = False
        row.recurring_group_id = None
    groups = detect_recurring(
        RecurringCandidate(
            index=i,
            txn_date=row.txn_date,
            amount=row.amount,
            type=row.type,
            key=counterparty_key(row.narration or "", row.counterparty),
        )
        for i, row in enumerate(rows)
    )
    for group in groups:
        group_id = uuid.uuid5(_RECURRING_NAMESPACE, f"{scope}:{group.type}:{group.key}")
        for member in group.members:
            rows[member.index].is_recurring = True
            rows[member.index].recurring_group_id = group_id
    return len(groups)


def normalise_transactions(
    account: Account,
    txns: Sequence[TxnLike],
    *,
    source: str,
    source_refs: Sequence[str],
    observed_at: datetime,
    recurring_scope: str,
    fallback: CategoryFallback | None = None,
    user_rules: Sequence[UserRule] = (),
) -> tuple[list[Transaction], int]:
    """Categorised rows with recurring flags, and the number of recurring streams among them."""
    rows = build_transactions(
        account,
        txns,
        source=source,
        source_refs=source_refs,
        observed_at=observed_at,
        fallback=fallback,
        user_rules=user_rules,
    )
    return rows, assign_recurring(rows, recurring_scope)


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
        txns = fi.account.transactions
        rows, groups = normalise_transactions(
            account,
            txns,
            source=source,
            source_refs=[f"fi_snapshot:{snapshot.id}#{txn.txn_id}" for txn in txns],
            observed_at=observed_at,
            recurring_scope=f"{user_id}:{fi.fip_id}:{fi.account.masked_number}",
            fallback=fallback,
            user_rules=active_user_rules(session, user_id),
        )
        session.add_all(rows)
        result.transactions += len(rows)
        result.recurring_groups += groups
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
