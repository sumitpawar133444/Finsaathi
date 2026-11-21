"""Statement uploads (docs/COACH_BUILD_PLAN.md C1): consent, encrypted file, parse, duplicates, normalise.

An upload:
1. is checked: at most `max_bytes` (413); its type is sniffed from the bytes, not the name (CSV now; PDF, Excel and
   anything else get 415);
2. is read by the parser into RawTxn rows (422 when no transactions can be found);
3. gets its own `statement_import` consent record (db UserConsent, the words in config/ingest/imports.yaml), so the
   user knowingly uploads and the data is used only for the consent's `used_by`;
4. is stored encrypted in the object store under imports/<user>/<import>.csv;
5. goes to an account per (user, bank, masked account number), source "statement", created on first upload;
6. loses rows already held for that account (core/ingest/dedupe.py), and the rest are categorised by the
   normaliser (the user's learned rules first) with evidence: source `statement_csv`, source_ref
   `imports/<id>#row=<n>`, observed_at the upload time;
7. has recurring payments recomputed over the whole account, and a summary recorded. Every step is audited.

Deleting an upload deletes its transactions and the stored file and marks its consent revoked (the record of what
was agreed stays).
"""

from __future__ import annotations

import hashlib
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core.clock import IST
from core.gateway.audit import append_audit
from core.ingest.csv_parser import INGEST_DIR, parse_csv
from core.ingest.dedupe import remove_duplicates
from core.ingest.models import ImportFileError, ParseResult
from core.rules import load_rule_file
from core.signals.normalise import active_user_rules, assign_recurring, build_transactions
from core.storage.objects import ObjectStore
from db.models import Account, StatementImport, Transaction, User, UserCategoryRule, UserConsent

PURPOSE: Final = "statement_import"
ACCOUNT_SOURCE: Final = "statement"
SOURCES: Final = {"csv": "statement_csv", "pdf": "statement_pdf", "sms": "sms"}
UNKNOWN_BANK: Final = "Uploaded statement"
UNKNOWN_ACCOUNT: Final = "XXXX"
_EXTENSIONS: Final = {"csv": "csv", "pdf": "pdf", "sms": "json"}


@dataclass(frozen=True)
class ImportSettings:
    max_bytes: int
    accepted_kinds: tuple[str, ...]
    title: str
    text: str
    used_by: tuple[str, ...]
    version: str


@lru_cache
def import_settings() -> ImportSettings:
    data = load_rule_file("imports", INGEST_DIR)
    consent = data["consent"]
    if consent["purpose"] != PURPOSE:
        raise ValueError(f"imports.yaml consent.purpose must be {PURPOSE!r}")
    return ImportSettings(
        max_bytes=int(data["max_bytes"]),
        accepted_kinds=tuple(data["accepted_kinds"]),
        title=str(consent["title"]),
        text=" ".join(str(consent["text"]).split()),
        used_by=tuple(consent["used_by"]),
        version=str(data["last_verified"]),
    )


class ImportNotFound(LookupError):
    pass


def consent_terms() -> dict[str, Any]:
    settings = import_settings()
    return {"purpose": PURPOSE, "title": settings.title, "text": settings.text, "used_by": list(settings.used_by)}


# --- checks ---------------------------------------------------------------------------------------------------


def sniff_kind(data: bytes) -> str:
    """What the file is, from its bytes. Raises ImportFileError (415) for anything but a text CSV."""
    if data.startswith(b"%PDF-"):
        raise ImportFileError("PDF statements aren't supported yet. Download the statement as CSV.", 415)
    if data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise ImportFileError("Excel files aren't supported. Save the statement as CSV and upload that.", 415)
    if data.startswith((b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF")):
        raise ImportFileError("Images aren't supported. Upload the statement as a CSV file.", 415)
    utf16 = data.startswith((b"\xff\xfe", b"\xfe\xff"))
    if b"\x00" in data[:4096] and not utf16:
        raise ImportFileError("This doesn't look like a CSV file.", 415)
    return "csv"


def check_upload(data: bytes) -> str:
    settings = import_settings()
    if not data:
        raise ImportFileError("The file is empty.", 422)
    if len(data) > settings.max_bytes:
        raise ImportFileError("The file is larger than 10 MB.", 413)
    kind = sniff_kind(data)
    if kind not in settings.accepted_kinds:
        raise ImportFileError(f"{kind.upper()} statements aren't supported yet.", 415)
    return kind


# --- consent and account --------------------------------------------------------------------------------------


def grant_consent(session: Session, user: User, now: datetime) -> UserConsent:
    """A fresh consent record for this upload: the words agreed to and what the data may be used for."""
    settings = import_settings()
    consent = UserConsent(
        id=uuid.uuid4(),
        user_id=user.id,
        purpose=PURPOSE,
        text=settings.text,
        used_by=list(settings.used_by),
        text_version=settings.version,
        granted_at=now,
    )
    session.add(consent)
    session.flush()
    append_audit(
        session,
        action="import.consent_granted",
        actor_user_id=user.id,
        payload={"consent": consent.id, "purpose": PURPOSE, "used_by": settings.used_by, "version": settings.version},
    )
    return consent


def _account_for(session: Session, user: User, parsed: ParseResult, import_id: uuid.UUID, now: datetime) -> Account:
    bank = parsed.bank or UNKNOWN_BANK
    masked = parsed.account_hint or UNKNOWN_ACCOUNT
    account = session.execute(
        select(Account).where(
            Account.user_id == user.id,
            Account.source == ACCOUNT_SOURCE,
            Account.fip_name == bank,
            Account.masked_number == masked,
        )
    ).scalar_one_or_none()
    if account is not None:
        return account
    account = Account(
        id=uuid.uuid4(),
        user_id=user.id,
        consent_id=None,
        fi_type="DEPOSIT",
        masked_number=masked,
        fip_name=bank,
        current_balance=Decimal("0"),
        as_of=now,
        source=ACCOUNT_SOURCE,
        source_ref=f"imports/{import_id}",
        observed_at=now,
    )
    session.add(account)
    session.flush()
    return account


def refresh_account(session: Session, account: Account) -> None:
    """The balance from the newest upload of the account that shows one (else zero, and its source_ref says the
    statements had no balance), as of the end of that statement's last day."""
    imports = list(
        session.execute(
            select(StatementImport)
            .where(StatementImport.account_id == account.id, StatementImport.date_to.is_not(None))
            .order_by(StatementImport.date_to.desc(), StatementImport.imported_at.desc())
        ).scalars()
    )
    if not imports:
        return
    with_balance = next((row for row in imports if row.closing_balance is not None), None)
    latest = with_balance or imports[0]
    assert latest.date_to is not None
    account.current_balance = (with_balance.closing_balance if with_balance else None) or Decimal("0")
    account.as_of = datetime.combine(latest.date_to, time(23, 59, 59), tzinfo=IST)
    account.source_ref = f"imports/{latest.id}#{'closing_balance' if with_balance else 'no_balance_column'}"
    account.observed_at = latest.imported_at


def recompute_recurring(session: Session, account: Account) -> int:
    rows = list(
        session.execute(
            select(Transaction)
            .where(Transaction.account_id == account.id)
            .order_by(Transaction.txn_date, Transaction.source_ref, Transaction.id)
        ).scalars()
    )
    return assign_recurring(rows, f"{account.user_id}:{ACCOUNT_SOURCE}:{account.id}")


def _add_rows(
    session: Session, account: Account, record: StatementImport, parsed: ParseResult
) -> tuple[int, int, Counter[uuid.UUID]]:
    """Add the parsed rows the account doesn't hold yet, categorised (learned rules first). Returns how many were
    added, how many were duplicates, and how many each learned rule categorised."""
    stored = session.execute(select(Transaction.fingerprint).where(Transaction.account_id == account.id)).scalars()
    split = remove_duplicates(account.id, parsed.rows, stored)
    rows = build_transactions(
        account,
        [raw for raw, _ in split.new],
        source=SOURCES[record.kind],
        source_refs=[f"imports/{record.id}#row={raw.row}" for raw, _ in split.new],
        observed_at=record.imported_at,
        user_rules=active_user_rules(session, record.user_id),
    )
    for row, (_, fingerprint) in zip(rows, split.new, strict=True):
        row.import_id = record.id
        row.fingerprint = fingerprint
    session.add_all(rows)
    session.flush()
    hits = Counter(row.category_rule_id for row in rows if row.category_rule_id is not None)
    for rule_id, count in hits.items():
        rule = session.get(UserCategoryRule, rule_id)
        if rule is not None:
            rule.hits += count
    return len(rows), len(split.duplicates), hits


def _restore_duplicates(session: Session, store: ObjectStore, account: Account) -> int:
    """After an upload is deleted, rows other uploads skipped as its duplicates are added back from their files."""
    restored = 0
    others = session.execute(
        select(StatementImport)
        .where(StatementImport.account_id == account.id, StatementImport.rows_duplicate > 0)
        .order_by(StatementImport.imported_at, StatementImport.id)
    ).scalars()
    for other in list(others):
        if other.kind != "csv":
            continue
        parsed = parse_csv(store.get(other.storage_key), profile=other.profile)
        added, duplicates, _ = _add_rows(session, account, other, parsed)
        other.rows_added += added
        other.rows_duplicate = duplicates
        restored += added
    return restored


# --- import ---------------------------------------------------------------------------------------------------


def import_statement(
    session: Session,
    store: ObjectStore,
    user: User,
    *,
    data: bytes,
    filename: str | None,
    content_type: str | None,
    now: datetime,
    profile: str | None = None,
) -> StatementImport:
    kind = check_upload(data)
    parsed = parse_csv(data, profile=profile)
    consent = grant_consent(session, user, now)
    import_id = uuid.uuid4()
    storage_key = f"imports/{user.id}/{import_id}.{_EXTENSIONS[kind]}"
    store.put(storage_key, data)
    account = _account_for(session, user, parsed, import_id, now)
    dates = [row.txn_date for row in parsed.rows]
    record = StatementImport(
        id=import_id,
        user_id=user.id,
        consent_id=consent.id,
        account_id=account.id,
        kind=kind,
        file_sha256=hashlib.sha256(data).hexdigest(),
        original_name=(filename or "").strip()[:200] or None,
        storage_key=storage_key,
        content_type=(content_type or "")[:60] or None,
        size_bytes=len(data),
        status="completed",
        profile=parsed.profile,
        bank=parsed.bank,
        masked_account=parsed.account_hint,
        rows_parsed=len(parsed.rows),
        rows_unreadable=len(parsed.unreadable),
        debit_total=parsed.debit_total,
        credit_total=parsed.credit_total,
        date_from=min(dates) if dates else None,
        date_to=max(dates) if dates else None,
        closing_balance=parsed.closing_balance,
        errors=[row.as_dict() for row in parsed.unreadable],
        imported_at=now,
    )
    session.add(record)
    session.flush()
    added, duplicates, hits = _add_rows(session, account, record, parsed)
    record.rows_added = added
    record.rows_duplicate = duplicates
    if not parsed.rows:
        record.status = "failed"
    recurring = recompute_recurring(session, account)
    refresh_account(session, account)
    session.flush()
    append_audit(
        session,
        action="import.created",
        actor_user_id=user.id,
        consent_id=consent.id,
        payload={
            "import": import_id,
            "kind": kind,
            "profile": parsed.profile,
            "sha256": record.file_sha256,
            "rows": {
                "parsed": record.rows_parsed,
                "added": record.rows_added,
                "duplicate": record.rows_duplicate,
                "unreadable": record.rows_unreadable,
            },
            "learned_rules_applied": {str(rule_id): count for rule_id, count in hits.items()},
            "recurring_groups": recurring,
        },
    )
    return record


# --- read and delete ------------------------------------------------------------------------------------------


def list_imports(session: Session, user: User) -> list[StatementImport]:
    return list(
        session.execute(
            select(StatementImport)
            .where(StatementImport.user_id == user.id)
            .order_by(StatementImport.imported_at.desc(), StatementImport.id)
        ).scalars()
    )


def get_import(session: Session, user: User, import_id: uuid.UUID) -> StatementImport:
    row = session.get(StatementImport, import_id)
    if row is None or row.user_id != user.id:
        raise ImportNotFound("Statement upload not found.")
    return row


def transactions_held(session: Session, import_id: uuid.UUID) -> int:
    return int(
        session.execute(
            select(func.count()).select_from(Transaction).where(Transaction.import_id == import_id)
        ).scalar_one()
    )


def delete_import(
    session: Session, store: ObjectStore, user: User, import_id: uuid.UUID, now: datetime
) -> dict[str, Any]:
    """Delete the upload, its transactions and its file; the consent is marked revoked."""
    row = get_import(session, user, import_id)
    deleted = {"transactions": transactions_held(session, row.id), "file": True}
    account_id = row.account_id
    consent = session.get(UserConsent, row.consent_id)
    session.execute(delete(Transaction).where(Transaction.import_id == row.id))
    store.delete(row.storage_key)
    if consent is not None and consent.revoked_at is None:
        consent.revoked_at = now
    session.delete(row)
    session.flush()
    account = session.get(Account, account_id) if account_id else None
    restored = 0
    if account is not None:
        restored = _restore_duplicates(session, store, account)
        uploads_left = session.execute(
            select(func.count()).select_from(StatementImport).where(StatementImport.account_id == account.id)
        ).scalar_one()
        if uploads_left:
            recompute_recurring(session, account)
            refresh_account(session, account)
        else:
            session.delete(account)
            deleted["account"] = True
    session.flush()
    if restored:
        deleted["restored_from_other_uploads"] = restored
    append_audit(
        session,
        action="import.deleted",
        actor_user_id=user.id,
        consent_id=row.consent_id,
        payload={"import": row.id, "deleted": deleted},
    )
    return deleted


# --- views ----------------------------------------------------------------------------------------------------


def _fact(key: str, label: str, value: Any, row: StatementImport, where: str) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": str(value) if isinstance(value, Decimal) else value,
        "source": SOURCES.get(row.kind, row.kind),
        "source_ref": f"imports/{row.id}{where}",
        "observed_at": row.imported_at.isoformat(),
    }


def import_view(session: Session, row: StatementImport, *, detail: bool = False) -> dict[str, Any]:
    consent = session.get(UserConsent, row.consent_id)
    view: dict[str, Any] = {
        "id": str(row.id),
        "kind": row.kind,
        "status": row.status,
        "original_name": row.original_name,
        "content_type": row.content_type,
        "size_bytes": row.size_bytes,
        "sha256": row.file_sha256,
        "profile": row.profile,
        "bank": row.bank,
        "masked_account": row.masked_account,
        "account_id": str(row.account_id) if row.account_id else None,
        "imported_at": row.imported_at.isoformat(),
        "period": {
            "from": row.date_from.isoformat() if row.date_from else None,
            "to": row.date_to.isoformat() if row.date_to else None,
        },
        "rows": {
            "parsed": row.rows_parsed,
            "added": row.rows_added,
            "duplicate": row.rows_duplicate,
            "unreadable": row.rows_unreadable,
        },
        "totals": {"debit": str(row.debit_total), "credit": str(row.credit_total)},
        "closing_balance": None if row.closing_balance is None else str(row.closing_balance),
        "consent": None
        if consent is None
        else {
            "id": str(consent.id),
            "purpose": consent.purpose,
            "used_by": list(consent.used_by),
            "text_version": consent.text_version,
            "granted_at": consent.granted_at.isoformat(),
            "revoked_at": consent.revoked_at.isoformat() if consent.revoked_at else None,
        },
    }
    if detail:
        facts = [
            _fact("rows_parsed", "Transactions read from the file", row.rows_parsed, row, ""),
            _fact("rows_added", "Transactions added", row.rows_added, row, ""),
            _fact("rows_duplicate", "Duplicates skipped (already held)", row.rows_duplicate, row, ""),
            _fact("rows_unreadable", "Rows that couldn't be read", row.rows_unreadable, row, ""),
            _fact("debit_total", "Money out in the file", row.debit_total, row, "#totals"),
            _fact("credit_total", "Money in, in the file", row.credit_total, row, "#totals"),
        ]
        if row.closing_balance is not None:
            facts.append(_fact("closing_balance", "Balance on the last row", row.closing_balance, row, "#balance"))
        view["unreadable_rows"] = list(row.errors or [])
        view["consent_text"] = consent.text if consent is not None else None
        view["facts"] = facts
    return view
