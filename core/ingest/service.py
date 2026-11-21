"""Statement uploads (docs/COACH_BUILD_PLAN.md C1-C3): consent, encrypted file, parse, duplicates, normalise.

An upload (a CSV or PDF file, or a batch of transaction SMS):
1. is checked: at most `max_bytes` (413); a file's type is sniffed from the bytes, not the name (CSV and PDF;
   Excel, images and anything else get 415, and so does a file that starts like a PDF but isn't one);
2. is read by its parser into RawTxn rows (422 when no transactions can be found; 422 with code
   `pdf_password_required` for a protected PDF without its password, which is used once and never stored);
3. gets its own `statement_import` consent record (db UserConsent, the words in config/ingest/imports.yaml), so the
   user knowingly uploads and the data is used only for the consent's `used_by`;
4. is stored encrypted in the object store under imports/<user>/<import>.<csv|pdf|json> (an SMS batch as JSON);
5. goes to an account per (user, bank, masked account number), source "statement", created on first upload (an SMS
   batch can fill several);
6. loses rows already held (core/ingest/dedupe.py: the same format by fingerprint; an SMS against a statement or
   AA row of the same account ending by amount, date and reference or merchant), and the rest are categorised by
   the normaliser (the user's learned rules first) with evidence: source `statement_csv`, `statement_pdf` or `sms`,
   source_ref `imports/<id>#row=<n>`, `#page=<p>&line=<l>` or `#sms=<n>`, observed_at the upload time;
7. has recurring payments recomputed over each account it touched, and a summary recorded: status `completed`,
   `needs_review` (a PDF whose transactions don't add up to its printed closing balance, with the gap; a scan
   with no text), or `failed`. Every step is audited.

Deleting an upload deletes its transactions and the stored file and marks its consent revoked (the record of what
was agreed stays). Rows other uploads skipped as its duplicates are added back from their own stored files (a
password-protected PDF can't be re-read, since its password was never kept).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core.clock import IST
from core.gateway.audit import append_audit
from core.ingest.csv_parser import INGEST_DIR, parse_csv
from core.ingest.dedupe import (
    DAY_TOLERANCE,
    SMS_SOURCE,
    HeldTxn,
    cross_source_duplicates,
    remove_duplicates,
    same_account,
)
from core.ingest.models import ImportFileError, ParseResult, RawTxn
from core.ingest.pdf_parser import BALANCE_MISMATCH, RowLocator, parse_pdf
from core.ingest.sms_parser import SmsMessage, parse_sms
from core.rules import load_rule_file
from core.signals.normalise import active_user_rules, assign_recurring, build_transactions
from core.storage.objects import ObjectStore
from db.models import AAConsent, Account, StatementImport, Transaction, User, UserCategoryRule, UserConsent
from integrations.llm.scope import llm_scope

PURPOSE: Final = "statement_import"
ACCOUNT_SOURCE: Final = "statement"
SOURCES: Final = {"csv": "statement_csv", "pdf": "statement_pdf", "sms": "sms"}
UNKNOWN_BANK: Final = "Uploaded statement"
UNKNOWN_ACCOUNT: Final = "XXXX"
_EXTENSIONS: Final = {"csv": "csv", "pdf": "pdf", "sms": "json"}
_CONTENT_TYPES: Final = {"sms": "application/json"}
# Where a PDF's %%EOF marker is looked for (writers may append a little after it).
_PDF_TAIL: Final = 2048


@dataclass(frozen=True)
class ImportSettings:
    max_bytes: int
    accepted_kinds: tuple[str, ...]
    title: str
    text: str
    used_by: tuple[str, ...]
    version: str
    sms_max_messages: int = 500
    sms_max_body_chars: int = 2000
    sms_max_sender_chars: int = 40


@lru_cache
def import_settings() -> ImportSettings:
    data = load_rule_file("imports", INGEST_DIR)
    consent = data["consent"]
    if consent["purpose"] != PURPOSE:
        raise ValueError(f"imports.yaml consent.purpose must be {PURPOSE!r}")
    sms = data.get("sms") or {}
    return ImportSettings(
        max_bytes=int(data["max_bytes"]),
        accepted_kinds=tuple(data["accepted_kinds"]),
        title=str(consent["title"]),
        text=" ".join(str(consent["text"]).split()),
        used_by=tuple(consent["used_by"]),
        version=str(data["last_verified"]),
        sms_max_messages=int(sms.get("max_messages", 500)),
        sms_max_body_chars=int(sms.get("max_body_chars", 2000)),
        sms_max_sender_chars=int(sms.get("max_sender_chars", 40)),
    )


class ImportNotFound(LookupError):
    pass


def consent_terms() -> dict[str, Any]:
    settings = import_settings()
    return {"purpose": PURPOSE, "title": settings.title, "text": settings.text, "used_by": list(settings.used_by)}


# --- checks ---------------------------------------------------------------------------------------------------


def sniff_kind(data: bytes) -> str:
    """What the file is, from its bytes: "pdf" or "csv". Raises ImportFileError (415) for anything else, including
    bytes that start like a PDF without the end-of-file marker every complete PDF has."""
    if data.startswith(b"%PDF-"):
        if b"%%EOF" not in data[-_PDF_TAIL:]:
            raise ImportFileError("This file starts like a PDF but isn't a complete one.", 415)
        return "pdf"
    if data.startswith((b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise ImportFileError("Excel files aren't supported. Save the statement as CSV and upload that.", 415)
    if data.startswith((b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"RIFF")):
        raise ImportFileError("Images aren't supported. Upload the statement as a PDF or CSV file.", 415)
    utf16 = data.startswith((b"\xff\xfe", b"\xfe\xff"))
    if b"\x00" in data[:4096] and not utf16:
        raise ImportFileError("This doesn't look like a CSV or PDF file.", 415)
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


def parse_upload(
    kind: str,
    data: bytes,
    *,
    profile: str | None = None,
    password: str | None = None,
    llm: RowLocator | None = None,
) -> ParseResult:
    if kind == "pdf":
        return parse_pdf(data, password=password, profile=profile, llm=llm)
    if kind == "sms":
        return parse_sms(messages_from_json(data))
    return parse_csv(data, profile=profile)


def messages_to_json(messages: Sequence[SmsMessage]) -> bytes:
    body = [{"sender": m.sender, "body": m.body, "received_at": m.received_at.isoformat()} for m in messages]
    return json.dumps({"messages": body}, ensure_ascii=False, sort_keys=True).encode("utf-8")


def messages_from_json(data: bytes) -> list[SmsMessage]:
    items = json.loads(data.decode("utf-8"))["messages"]
    return [SmsMessage(m["sender"], m["body"], datetime.fromisoformat(m["received_at"])) for m in items]


def check_sms(messages: Sequence[SmsMessage]) -> None:
    settings = import_settings()
    if not messages:
        raise ImportFileError("Paste at least one SMS.", 422)
    if len(messages) > settings.sms_max_messages:
        raise ImportFileError(f"Send at most {settings.sms_max_messages} SMS at a time.", 422)
    for number, message in enumerate(messages, 1):
        if not message.sender.strip() or len(message.sender) > settings.sms_max_sender_chars:
            raise ImportFileError(f"SMS {number} needs its sender (up to {settings.sms_max_sender_chars} characters).")
        if not message.body.strip() or len(message.body) > settings.sms_max_body_chars:
            raise ImportFileError(f"SMS {number} needs its text (up to {settings.sms_max_body_chars} characters).")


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


def _find_account(session: Session, user_id: uuid.UUID, bank: str, masked: str) -> Account | None:
    return session.execute(
        select(Account).where(
            Account.user_id == user_id,
            Account.source == ACCOUNT_SOURCE,
            Account.fip_name == bank,
            Account.masked_number == masked,
        )
    ).scalar_one_or_none()


def _account_for(
    session: Session, user_id: uuid.UUID, bank: str, masked: str, import_id: uuid.UUID, now: datetime
) -> Account:
    account = _find_account(session, user_id, bank, masked)
    if account is not None:
        return account
    account = Account(
        id=uuid.uuid4(),
        user_id=user_id,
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


def account_groups(parsed: ParseResult) -> dict[tuple[str, str], list[RawTxn]]:
    """The parsed rows per (bank, masked account): one group for a statement, one per account for an SMS batch.
    The biggest group comes first (ties: the first seen); it is the upload's account."""
    groups: dict[tuple[str, str], list[RawTxn]] = {}
    for raw in parsed.rows:
        key = (raw.bank or parsed.bank or UNKNOWN_BANK, raw.account_hint or parsed.account_hint or UNKNOWN_ACCOUNT)
        groups.setdefault(key, []).append(raw)
    if not groups:
        groups[(parsed.bank or UNKNOWN_BANK, parsed.account_hint or UNKNOWN_ACCOUNT)] = []
    order = sorted(groups, key=lambda key: -len(groups[key]))
    return {key: groups[key] for key in order}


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


def _set_balance_from(account: Account, record: StatementImport, rows: Sequence[RawTxn]) -> None:
    """An account an SMS batch filled besides its main one: the balance in its latest SMS that states one."""
    with_balance = [row for row in rows if row.balance is not None]
    if not with_balance:
        return
    latest = max(with_balance, key=lambda row: (row.txn_date, row.row))
    assert latest.balance is not None
    account.current_balance = latest.balance
    account.as_of = datetime.combine(latest.txn_date, time(23, 59, 59), tzinfo=IST)
    account.source_ref = f"imports/{record.id}#{latest.locator or f'row={latest.row}'}"
    account.observed_at = record.imported_at


def recompute_recurring(session: Session, account: Account) -> int:
    rows = list(
        session.execute(
            select(Transaction)
            .where(Transaction.account_id == account.id)
            .order_by(Transaction.txn_date, Transaction.source_ref, Transaction.id)
        ).scalars()
    )
    return assign_recurring(rows, f"{account.user_id}:{ACCOUNT_SOURCE}:{account.id}")


# --- duplicates -----------------------------------------------------------------------------------------------


def _held_peers(session: Session, account: Account, rows: Sequence[RawTxn], kind: str) -> list[HeldTxn]:
    """The user's stored rows from the other kind of source (SMS versus statement/AA) on accounts with the same
    ending, around the new rows' dates. AA rows count only while their consent is active."""
    if not rows:
        return []
    peers = [
        other
        for other in session.execute(select(Account).where(Account.user_id == account.user_id)).scalars()
        if other.id == account.id or same_account(account.masked_number, other.masked_number)
    ]
    live_consents = {
        consent_id
        for consent_id in session.execute(
            select(AAConsent.id).where(AAConsent.user_id == account.user_id, AAConsent.status == "ACTIVE")
        ).scalars()
    }
    peers = [other for other in peers if other.consent_id is None or other.consent_id in live_consents]
    if not peers:
        return []
    masked = {other.id: other.masked_number for other in peers}
    start = min(row.txn_date for row in rows) - timedelta(days=DAY_TOLERANCE)
    end = max(row.txn_date for row in rows) + timedelta(days=DAY_TOLERANCE)
    query = select(Transaction).where(
        Transaction.account_id.in_(list(masked)), Transaction.txn_date >= start, Transaction.txn_date <= end
    )
    query = (
        query.where(Transaction.source != SMS_SOURCE)
        if kind == "sms"
        else query.where(Transaction.source == SMS_SOURCE)
    )
    return [
        HeldTxn(
            id=txn.id,
            account_masked=masked[txn.account_id],
            txn_date=txn.txn_date,
            type=txn.type,
            amount=txn.amount,
            narration=txn.narration or "",
            counterparty=txn.counterparty,
            source=txn.source,
        )
        for txn in session.execute(query).scalars()
    ]


def _add_rows(
    session: Session, account: Account, record: StatementImport, rows: Sequence[RawTxn]
) -> tuple[int, int, Counter[uuid.UUID]]:
    """Add the rows the user doesn't hold yet, categorised (learned rules first). Returns how many were added, how
    many were duplicates, and how many each learned rule categorised."""
    stored = session.execute(select(Transaction.fingerprint).where(Transaction.account_id == account.id)).scalars()
    split = remove_duplicates(account.id, rows, stored)
    fresh = [raw for raw, _ in split.new]
    held = _held_peers(session, account, fresh, record.kind)
    crossed = cross_source_duplicates(
        [(raw, account.masked_number) for raw in fresh], held, rows_are_sms=record.kind == "sms"
    )
    kept = [pair for pair, duplicate in zip(split.new, crossed, strict=True) if not duplicate]
    built = build_transactions(
        account,
        [raw for raw, _ in kept],
        source=SOURCES[record.kind],
        source_refs=[f"imports/{record.id}#{raw.locator or f'row={raw.row}'}" for raw, _ in kept],
        observed_at=record.imported_at,
        user_rules=active_user_rules(session, record.user_id),
    )
    for row, (_, fingerprint) in zip(built, kept, strict=True):
        row.import_id = record.id
        row.fingerprint = fingerprint
    session.add_all(built)
    session.flush()
    hits = Counter(row.category_rule_id for row in built if row.category_rule_id is not None)
    for rule_id, count in hits.items():
        rule = session.get(UserCategoryRule, rule_id)
        if rule is not None:
            rule.hits += count
    return len(built), len(split.duplicates) + sum(crossed), hits


def _stored_rows(store: ObjectStore, row: StatementImport) -> ParseResult | None:
    """The upload re-read from its stored file, or None when it can't be (a PDF that needs its password)."""
    try:
        return parse_upload(row.kind, store.get(row.storage_key), profile=row.profile if row.kind != "sms" else None)
    except ImportFileError:
        return None


def _restore_duplicates(session: Session, store: ObjectStore, user_id: uuid.UUID, now: datetime) -> int:
    """After an upload is deleted, rows other uploads skipped as its duplicates are added back from their files."""
    restored = 0
    others = session.execute(
        select(StatementImport)
        .where(StatementImport.user_id == user_id, StatementImport.rows_duplicate > 0)
        .order_by(StatementImport.imported_at, StatementImport.id)
    ).scalars()
    for other in list(others):
        parsed = _stored_rows(store, other)
        if parsed is None:
            continue
        added_here = 0
        for (bank, masked), rows in account_groups(parsed).items():
            account = _account_for(session, user_id, bank, masked, other.id, now)
            added, _, _ = _add_rows(session, account, other, rows)
            added_here += added
        other.rows_added += added_here
        other.rows_duplicate = max(0, other.rows_duplicate - added_here)
        restored += added_here
    return restored


# --- import ---------------------------------------------------------------------------------------------------


def _status(parsed: ParseResult) -> str:
    if parsed.review:
        return "needs_review"
    return "completed" if parsed.rows else "failed"


def _create(
    session: Session,
    store: ObjectStore,
    user: User,
    *,
    kind: str,
    data: bytes,
    parsed: ParseResult,
    filename: str | None,
    content_type: str | None,
    now: datetime,
) -> StatementImport:
    consent = grant_consent(session, user, now)
    import_id = uuid.uuid4()
    storage_key = f"imports/{user.id}/{import_id}.{_EXTENSIONS[kind]}"
    store.put(storage_key, data)
    groups = account_groups(parsed)
    (bank, masked), main_rows = next(iter(groups.items()))
    account = _account_for(session, user.id, bank, masked, import_id, now)
    dates = [row.txn_date for row in parsed.rows]
    closing = (
        parsed.closing_balance if kind != "sms" else ParseResult(kind, kind, None, None, main_rows).closing_balance
    )
    record = StatementImport(
        id=import_id,
        user_id=user.id,
        consent_id=consent.id,
        account_id=account.id,
        kind=kind,
        file_sha256=hashlib.sha256(data).hexdigest(),
        original_name=(filename or "").strip()[:200] or None,
        storage_key=storage_key,
        content_type=(content_type or _CONTENT_TYPES.get(kind) or "")[:60] or None,
        size_bytes=len(data),
        status=_status(parsed),
        profile=parsed.profile,
        bank=parsed.bank,
        masked_account=parsed.account_hint or (masked if masked != UNKNOWN_ACCOUNT else None),
        rows_parsed=len(parsed.rows),
        rows_unreadable=len(parsed.unreadable),
        debit_total=parsed.debit_total,
        credit_total=parsed.credit_total,
        date_from=min(dates) if dates else None,
        date_to=max(dates) if dates else None,
        closing_balance=closing,
        errors=[row.as_dict() for row in parsed.unreadable],
        review=list(parsed.review),
        imported_at=now,
    )
    session.add(record)
    session.flush()
    added = duplicates = 0
    hits: Counter[uuid.UUID] = Counter()
    recurring = 0
    touched: list[Account] = []
    for (group_bank, group_masked), rows in groups.items():
        target = account if (group_bank, group_masked) == (bank, masked) else None
        target = target or _account_for(session, user.id, group_bank, group_masked, import_id, now)
        group_added, group_duplicates, group_hits = _add_rows(session, target, record, rows)
        added, duplicates = added + group_added, duplicates + group_duplicates
        hits.update(group_hits)
        recurring += recompute_recurring(session, target)
        if target is not account:
            _set_balance_from(target, record, rows)
        touched.append(target)
    record.rows_added = added
    record.rows_duplicate = duplicates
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
            "status": record.status,
            "review": [str(item.get("code")) for item in parsed.review],
            "accounts": len(touched),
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
    password: str | None = None,
    llm: RowLocator | None = None,
    parsed: ParseResult | None = None,
) -> StatementImport:
    """A CSV or PDF statement. `password` opens a protected PDF and is then forgotten (never stored or logged).
    `parsed` is `data` already parsed by `parse_upload`, so a caller can parse before it starts writing."""
    kind = check_upload(data)
    if parsed is None:
        # The row locator never sees the user's name or phone number (integrations/llm/guard.py).
        with llm_scope(f"import:{user.id}", [user.name, user.phone]):
            parsed = parse_upload(kind, data, profile=profile, password=password, llm=llm)
    return _create(
        session,
        store,
        user,
        kind=kind,
        data=data,
        parsed=parsed,
        filename=filename,
        content_type=content_type,
        now=now,
    )


def import_sms(
    session: Session, store: ObjectStore, user: User, *, messages: Sequence[SmsMessage], now: datetime
) -> StatementImport:
    """A batch of pasted or shared transaction SMS, as one upload of kind "sms"."""
    check_sms(messages)
    data = messages_to_json(messages)
    if len(data) > import_settings().max_bytes:
        raise ImportFileError("The messages are larger than 10 MB together.", 413)
    parsed = parse_sms(messages)
    if not parsed.rows and not parsed.unreadable:
        raise ImportFileError("None of these messages is a bank transaction (OTPs and offers are left out).", 422)
    return _create(
        session,
        store,
        user,
        kind="sms",
        data=data,
        parsed=parsed,
        filename=None,
        content_type=None,
        now=now,
    )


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


def _in_use(session: Session, account: Account) -> bool:
    held = session.execute(
        select(func.count()).select_from(Transaction).where(Transaction.account_id == account.id)
    ).scalar_one()
    uploads = session.execute(
        select(func.count()).select_from(StatementImport).where(StatementImport.account_id == account.id)
    ).scalar_one()
    return bool(held or uploads)


def delete_import(
    session: Session, store: ObjectStore, user: User, import_id: uuid.UUID, now: datetime
) -> dict[str, Any]:
    """Delete the upload, its transactions and its file; the consent is marked revoked."""
    row = get_import(session, user, import_id)
    deleted: dict[str, Any] = {"transactions": transactions_held(session, row.id), "file": True}
    account_ids = {row.account_id} | set(
        session.execute(select(Transaction.account_id).where(Transaction.import_id == row.id).distinct()).scalars()
    )
    consent = session.get(UserConsent, row.consent_id)
    session.execute(delete(Transaction).where(Transaction.import_id == row.id))
    store.delete(row.storage_key)
    if consent is not None and consent.revoked_at is None:
        consent.revoked_at = now
    main_id = row.account_id
    session.delete(row)
    session.flush()
    restored = _restore_duplicates(session, store, user.id, now)
    removed = 0
    for account_id in sorted((a for a in account_ids if a is not None), key=lambda a: (a != main_id, str(a))):
        account = session.get(Account, account_id)
        if account is None:
            continue
        if _in_use(session, account):
            recompute_recurring(session, account)
            refresh_account(session, account)
        else:
            session.delete(account)
            removed += 1
            if account_id == main_id:
                deleted["account"] = True
    if removed > 1:
        deleted["accounts"] = removed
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


_REVIEW_FACTS: Final = (
    ("opening_balance", "Opening balance printed on the statement"),
    ("stated_closing", "Closing balance printed on the statement"),
    ("computed_closing", "Closing balance from the transactions read (opening + money in - money out)"),
    ("gap", "Difference to explain (printed - computed)"),
)


def _review_facts(row: StatementImport) -> list[dict[str, Any]]:
    facts = []
    for item in row.review or []:
        if item.get("code") != BALANCE_MISMATCH:
            continue
        for key, label in _REVIEW_FACTS:
            if item.get(key) is not None:
                facts.append(_fact(f"balance_check_{key}", label, item[key], row, "#balance_check"))
    return facts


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
    if row.kind != "csv" or row.review:
        view["review"] = list(row.review or [])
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
        facts += _review_facts(row)
        view["unreadable_rows"] = list(row.errors or [])
        view["consent_text"] = consent.text if consent is not None else None
        view["facts"] = facts
    return view
