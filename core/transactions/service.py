"""The user's transaction list, category fixes and learned rules (docs/COACH_BUILD_PLAN.md C4).

Which transactions the list shows (purpose limitation):
- Account Aggregator data only under an active consent whose template lists `spending_insights` (the `insights`
  template): categories are part of the spending view, so no other AA consent is widened;
- statement uploads whose own `statement_import` consent lists `transactions_view` (config/ingest/imports.yaml).

Fixing a category:
- `this`: the one transaction gets the category, `category_source` "user". Learned rules never override it.
- `similar`: also creates a rule from the transaction (its UPI handle, else its counterparty key; the transaction's
  type; an optional amount band) and re-categorises every matching transaction of the user, past and future
  (statement uploads and AA fetches run the user's rules first), with `category_source` "learned" and
  `category_rule_id` set. A newer rule for the same merchant replaces the older one.
- Deleting a rule disables it and recomputes only the transactions it set (the next rule, the global rules or the
  fallback). Every change is audited; `GET /transactions/{id}/similar` previews the count first.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final, Literal

from sqlalchemy import ColumnElement, Select, false, func, or_, select
from sqlalchemy.orm import Session

from core.gateway.audit import append_audit
from core.rules import load_rule_file
from core.signals.context import consents_for, import_ids_for
from core.signals.normalise import (
    UserRule,
    active_user_rules,
    categorise_detailed,
    category_names,
    counterparty_key,
    upi_handles,
    user_rule_of,
)
from db.models import Account, Transaction, User, UserCategoryRule

AA_PURPOSE: Final = "spending_insights"
IMPORT_USE: Final = "transactions_view"
MAX_PAGE_SIZE: Final = 200
SAMPLE_SIZE: Final = 5
_CATEGORY: Final = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
ApplyTo = Literal["this", "similar"]


class TransactionError(Exception):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class AmountBand:
    minimum: Decimal | None = None
    maximum: Decimal | None = None

    def check(self) -> None:
        for value in (self.minimum, self.maximum):
            if value is not None and value <= 0:
                raise TransactionError("Amount band limits must be more than zero.")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise TransactionError("The amount band's minimum is above its maximum.")


# --- categories -----------------------------------------------------------------------------------------------


@lru_cache
def category_labels() -> dict[str, dict[str, str]]:
    labels = load_rule_file("categories").get("labels") or {}
    return {str(key): {lang: str(text) for lang, text in value.items()} for key, value in labels.items()}


def category_label(category: str) -> dict[str, str]:
    known = category_labels().get(category)
    if known:
        return known
    text = category.replace("_", " ").capitalize()
    return {"en": text, "hi": text, "mr": text}


def check_category(category: str) -> str:
    clean = category.strip().lower()
    if not _CATEGORY.match(clean):
        raise TransactionError("A category is 2-40 lower-case letters, digits or underscores, starting with a letter.")
    return clean


def categories(session: Session, user: User) -> list[dict[str, Any]]:
    """The global categories (config/rules/categories.yaml) and any the user made up in fixes or rules."""
    system = list(category_names())
    used: set[str | None] = set(
        session.execute(
            select(UserCategoryRule.category).where(
                UserCategoryRule.user_id == user.id, UserCategoryRule.disabled_at.is_(None)
            )
        ).scalars()
    )
    used |= set(
        session.execute(
            select(Transaction.category)
            .join(Account, Transaction.account_id == Account.id)
            .where(Account.user_id == user.id, Transaction.category_source == "user")
        ).scalars()
    )
    own = sorted(c for c in used if c and c not in system)
    return [{"id": c, "label": category_label(c), "source": "system"} for c in system] + [
        {"id": c, "label": category_label(c), "source": "user"} for c in own
    ]


# --- the visible list -----------------------------------------------------------------------------------------


def _visible(session: Session, user_id: uuid.UUID) -> ColumnElement[bool]:
    conditions: list[ColumnElement[bool]] = []
    if aa := consents_for(session, user_id, AA_PURPOSE):
        conditions.append(Account.consent_id.in_(aa))
    if uploads := import_ids_for(session, user_id, [IMPORT_USE]):
        conditions.append(Transaction.import_id.in_(uploads))
    return or_(*conditions) if conditions else false()


def _base(session: Session, user: User) -> Select[Transaction, Account]:
    return (
        select(Transaction, Account)
        .join(Account, Transaction.account_id == Account.id)
        .where(Account.user_id == user.id, _visible(session, user.id))
    )


def txn_view(txn: Transaction, account: Account) -> dict[str, Any]:
    return {
        "id": str(txn.id),
        "date": txn.txn_date.isoformat(),
        "amount": str(txn.amount),
        "type": txn.type,
        "mode": txn.mode,
        "narration": txn.narration,
        "counterparty": txn.counterparty,
        "category": txn.category,
        "category_label": category_label(txn.category) if txn.category else None,
        "category_source": txn.category_source,
        "category_rule_id": str(txn.category_rule_id) if txn.category_rule_id else None,
        "is_recurring": txn.is_recurring,
        "account": {
            "id": str(account.id),
            "bank": account.fip_name,
            "masked_number": account.masked_number,
            "source": "statement" if account.consent_id is None else "aa",
        },
        "import_id": str(txn.import_id) if txn.import_id else None,
        "source": txn.source,
        "source_ref": txn.source_ref,
        "observed_at": txn.observed_at.isoformat(),
    }


def _matches_text(txn: Transaction, needle: str) -> bool:
    return needle in (txn.narration or "").lower() or needle in (txn.counterparty or "").lower()


def list_transactions(
    session: Session,
    user: User,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    category: str | None = None,
    q: str | None = None,
    import_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, Any]:
    if date_from and date_to and date_from > date_to:
        raise TransactionError("`from` is after `to`.")
    query = _base(session, user)
    if date_from:
        query = query.where(Transaction.txn_date >= date_from)
    if date_to:
        query = query.where(Transaction.txn_date <= date_to)
    if category:
        query = query.where(Transaction.category == category)
    if import_id:
        query = query.where(Transaction.import_id == import_id)
    query = query.order_by(Transaction.txn_date.desc(), Transaction.id)
    offset = (page - 1) * page_size
    needle = (q or "").strip().lower()
    if needle:
        # Narrations are encrypted at rest, so the text search runs here, over the user's own rows.
        rows = [(t, a) for t, a in session.execute(query).all() if _matches_text(t, needle)]
        total, items = len(rows), rows[offset : offset + page_size]
    else:
        total = int(session.execute(select(func.count()).select_from(query.subquery())).scalar_one())
        items = [(t, a) for t, a in session.execute(query.offset(offset).limit(page_size)).all()]
    return {
        "items": [txn_view(t, a) for t, a in items],
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_more": offset + len(items) < total,
    }


def get_visible(session: Session, user: User, txn_id: uuid.UUID) -> tuple[Transaction, Account]:
    found = session.execute(_base(session, user).where(Transaction.id == txn_id)).first()
    if found is None:
        raise TransactionError("Transaction not found.", 404)
    return found[0], found[1]


# --- rules ----------------------------------------------------------------------------------------------------


def proposed_match(txn: Transaction) -> tuple[str, str]:
    """How a rule taught from `txn` recognises similar ones: its UPI handle, else its counterparty key."""
    handles = upi_handles(txn.narration or "")
    if handles:
        return "upi_handle", handles[0]
    key = counterparty_key(txn.narration or "", txn.counterparty)
    if key:
        return "counterparty", key
    raise TransactionError("This transaction has no merchant or payee to learn from. Fix just this one.")


def _matches(rule: UserRule, txn: Transaction) -> bool:
    return rule.matches(txn.narration or "", txn.type, txn.amount, txn.counterparty)


def _draft_rule(txn: Transaction, category: str, band: AmountBand) -> UserRule:
    kind, value = proposed_match(txn)
    return UserRule(
        id=uuid.UUID(int=0),
        match_kind=kind,
        match_value=value,
        category=category,
        txn_type=txn.type,
        amount_min=band.minimum,
        amount_max=band.maximum,
    )


def _rule_spec(rule: UserRule) -> dict[str, Any]:
    return {
        "match_kind": rule.match_kind,
        "match_value": rule.match_value,
        "txn_type": rule.txn_type,
        "amount_min": None if rule.amount_min is None else str(rule.amount_min),
        "amount_max": None if rule.amount_max is None else str(rule.amount_max),
    }


def similar(
    session: Session, user: User, txn_id: uuid.UUID, *, category: str | None = None, band: AmountBand | None = None
) -> dict[str, Any]:
    """What `apply_to: similar` would do: the rule, how many of the user's other transactions match, a sample."""
    band = band or AmountBand()
    band.check()
    txn, _ = get_visible(session, user, txn_id)
    wanted = check_category(category) if category else None
    rule = _draft_rule(txn, wanted or "", band)
    matches = [(t, a) for t, a in session.execute(_base(session, user)).all() if t.id != txn.id and _matches(rule, t)]
    matches.sort(key=lambda pair: (pair[0].txn_date, str(pair[0].id)), reverse=True)
    changeable = [(t, a) for t, a in matches if t.category_source != "user"]
    would_change = [(t, a) for t, a in changeable if wanted is None or t.category != wanted]
    return {
        "transaction_id": str(txn.id),
        "category": wanted,
        "rule": _rule_spec(rule),
        "count": len(matches),
        "would_change": len(would_change),
        "kept_user_fixes": len(matches) - len(changeable),
        "sample": [txn_view(t, a) for t, a in would_change[:SAMPLE_SIZE]],
    }


def _same_rule(row: UserCategoryRule, draft: UserRule) -> bool:
    return (
        row.match_kind == draft.match_kind
        and row.match_value == draft.match_value
        and row.txn_type == draft.txn_type
        and row.amount_min == draft.amount_min
        and row.amount_max == draft.amount_max
    )


def _teach(session: Session, user: User, txn: Transaction, draft: UserRule, now: datetime) -> UserCategoryRule:
    """The live rule for this match, created (or replacing an older one with another category)."""
    live = session.execute(
        select(UserCategoryRule).where(UserCategoryRule.user_id == user.id, UserCategoryRule.disabled_at.is_(None))
    ).scalars()
    for row in live:
        if _same_rule(row, draft):
            if row.category == draft.category:
                return row
            row.disabled_at = now
            append_audit(
                session,
                action="category_rule.replaced",
                actor_user_id=user.id,
                payload={"rule": row.id, "category": row.category, "new_category": draft.category},
            )
    rule = UserCategoryRule(
        id=uuid.uuid4(),
        user_id=user.id,
        match_kind=draft.match_kind,
        match_value=draft.match_value,
        txn_type=draft.txn_type,
        amount_min=draft.amount_min,
        amount_max=draft.amount_max,
        category=draft.category,
        created_from_txn=txn.id,
        hits=0,
        created_at=now,
        updated_at=now,
    )
    session.add(rule)
    session.flush()
    append_audit(
        session,
        action="category_rule.created",
        actor_user_id=user.id,
        payload={"rule": rule.id, "from_transaction": txn.id, "category": rule.category, "match_kind": rule.match_kind},
    )
    return rule


def _apply(session: Session, user: User, rule: UserCategoryRule, skip: uuid.UUID) -> tuple[int, int]:
    """Re-categorise every matching transaction of the user (hand fixes kept). Returns (changed, of them visible)."""
    learned = user_rule_of(rule)
    visible = {t.id for t, _ in session.execute(_base(session, user)).all()}
    rows = session.execute(
        select(Transaction).join(Account, Transaction.account_id == Account.id).where(Account.user_id == user.id)
    ).scalars()
    changed = shown = 0
    for txn in rows:
        if txn.id == skip or txn.category_source == "user" or not _matches(learned, txn):
            continue
        if txn.category == rule.category and txn.category_rule_id == rule.id:
            continue
        txn.category, txn.category_source, txn.category_rule_id = rule.category, "learned", rule.id
        changed += 1
        shown += txn.id in visible
    rule.hits += changed
    session.flush()
    return changed, shown


def recategorise(
    session: Session,
    user: User,
    txn_id: uuid.UUID,
    *,
    category: str,
    apply_to: ApplyTo,
    band: AmountBand | None = None,
    now: datetime,
) -> dict[str, Any]:
    band = band or AmountBand()
    band.check()
    txn, account = get_visible(session, user, txn_id)
    wanted = check_category(category)
    draft = _draft_rule(txn, wanted, band) if apply_to == "similar" else None
    before = (txn.category, txn.category_source)
    txn.category, txn.category_source, txn.category_rule_id = wanted, "user", None
    session.flush()
    append_audit(
        session,
        action="transaction.category_changed",
        actor_user_id=user.id,
        payload={
            "transaction": txn.id,
            "from": before[0],
            "from_source": before[1],
            "to": wanted,
            "apply_to": apply_to,
        },
    )
    result: dict[str, Any] = {"rule": None, "updated": 0, "updated_all_copies": 0}
    if draft is not None:
        rule = _teach(session, user, txn, draft, now)
        changed, shown = _apply(session, user, rule, txn.id)
        append_audit(
            session,
            action="category_rule.applied",
            actor_user_id=user.id,
            payload={"rule": rule.id, "changed": changed, "visible_changed": shown},
        )
        result.update(rule=rule_view(rule), updated=shown, updated_all_copies=changed)
    result["transaction"] = txn_view(txn, account)
    return result


def list_rules(session: Session, user: User) -> list[UserCategoryRule]:
    return list(
        session.execute(
            select(UserCategoryRule)
            .where(UserCategoryRule.user_id == user.id, UserCategoryRule.disabled_at.is_(None))
            .order_by(UserCategoryRule.created_at.desc(), UserCategoryRule.id)
        ).scalars()
    )


def rules_changed_counts(session: Session, rule_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not rule_ids:
        return {}
    rows = session.execute(
        select(Transaction.category_rule_id, func.count())
        .where(Transaction.category_rule_id.in_(rule_ids))
        .group_by(Transaction.category_rule_id)
    ).all()
    return {rule_id: int(count) for rule_id, count in rows if rule_id is not None}


def rule_view(rule: UserCategoryRule, applied_now: int | None = None) -> dict[str, Any]:
    return {
        "id": str(rule.id),
        "match_kind": rule.match_kind,
        "match_value": rule.match_value,
        "txn_type": rule.txn_type,
        "amount_min": None if rule.amount_min is None else str(rule.amount_min),
        "amount_max": None if rule.amount_max is None else str(rule.amount_max),
        "category": rule.category,
        "category_label": category_label(rule.category),
        "created_from_txn": str(rule.created_from_txn) if rule.created_from_txn else None,
        "hits": rule.hits,
        "transactions_now": applied_now,
        "created_at": rule.created_at.isoformat(),
        "disabled_at": rule.disabled_at.isoformat() if rule.disabled_at else None,
    }


def delete_rule(session: Session, user: User, rule_id: uuid.UUID, now: datetime) -> dict[str, Any]:
    """Disable the rule and recompute only the transactions it categorised."""
    rule = session.get(UserCategoryRule, rule_id)
    if rule is None or rule.user_id != user.id or rule.disabled_at is not None:
        raise TransactionError("Rule not found.", 404)
    rule.disabled_at = now
    session.flush()
    remaining = active_user_rules(session, user.id)
    reverted = 0
    for txn in session.execute(select(Transaction).where(Transaction.category_rule_id == rule.id)).scalars():
        found = categorise_detailed(
            txn.narration or "", txn.type, amount=txn.amount, counterparty=txn.counterparty, user_rules=remaining
        )
        txn.category, txn.category_source, txn.category_rule_id = found.category, found.source, found.rule_id
        reverted += 1
    session.flush()
    append_audit(
        session,
        action="category_rule.deleted",
        actor_user_id=user.id,
        payload={"rule": rule.id, "category": rule.category, "reverted": reverted},
    )
    return {"deleted": True, "reverted": reverted, "rule": rule_view(rule)}
