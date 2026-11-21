"""Bank transaction SMS -> RawTxn rows (docs/COACH_BUILD_PLAN.md C3), using config/ingest/sms_patterns.yaml.

Each message is one of:
- ignored: OTPs, offers, declined or failed payments, reminders and mandate notices move no money (`ignore`);
- a transaction, from its bank's templates (picked by the DLT sender header) or the generic ones: the amount, debit
  or credit, the account or card ending, the merchant or UPI ID, the reference and the balance where the SMS has
  them. The date is the one in the SMS, else the day it was received (IST). Without a known sender (a pasted SMS)
  the body alone decides: every bank's templates are tried and the most specific match wins (`best_bank_match`);
  a generic match takes the bank the body names, else the bank of a batch SMS with the same account ending;
- unreadable: it looks like money moved (an amount and a debit/credit word) but no template fits. Listed with the
  reason, never guessed.

Rows carry the locator `sms=<n>` (the message's place in the batch) and the bank and account ending, so one batch
can hold several accounts. Nothing here is guessed by a model.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final, Literal

from core.clock import IST
from core.ingest.csv_parser import INGEST_DIR, AmountError, csv_rules, parse_amount, parse_date
from core.ingest.models import ParseResult, RawTxn, TxnType, UnreadableRow
from core.rules import load_rule_file

PATTERNS_SOURCE: Final = "config/ingest/sms_patterns.yaml"
GENERIC: Final = "generic"
_HEADER: Final = re.compile(r"^(?:[A-Z]{2}-)?(?P<id>[A-Z0-9]{5,8})(?:-[A-Z])?$")
_MONEY_WORDS: Final = re.compile(r"\b(debited|credited|spent|paid|sent|received|withdrawn|deposited)\b", re.I)
_MONEY: Final = re.compile(r"(?:Rs\.?|INR|₹)\s?\d", re.IGNORECASE)
_SPACES: Final = re.compile(r"\s+")


@dataclass(frozen=True)
class SmsMessage:
    sender: str
    body: str
    received_at: datetime


@dataclass(frozen=True)
class Template:
    type: TxnType
    pattern: re.Pattern[str]
    date_formats: tuple[str, ...]
    mode: str | None
    account_kind: Literal["account", "card"]


@dataclass(frozen=True)
class BankPatterns:
    id: str
    bank: str
    senders: frozenset[str]
    templates: tuple[Template, ...]
    cues: tuple[re.Pattern[str], ...] = ()

    def named_in(self, body: str) -> bool:
        return any(cue.search(body) for cue in self.cues)


@dataclass(frozen=True)
class SmsRules:
    ignore: tuple[re.Pattern[str], ...]
    banks: tuple[BankPatterns, ...]
    generic: tuple[Template, ...]
    fields: dict[str, re.Pattern[str]]

    def bank_for(self, sender: str) -> BankPatterns | None:
        header = sender_header(sender)
        return next((bank for bank in self.banks if header and header in bank.senders), None)

    def bank_named_in(self, body: str) -> BankPatterns | None:
        """The one bank whose name the body carries; None when it names none or several."""
        named = [bank for bank in self.banks if bank.named_in(body)]
        return named[0] if len(named) == 1 else None


def sender_header(sender: str) -> str:
    """The DLT header of a sender ID: "VM-HDFCBK" and "VM-HDFCBK-S" -> "HDFCBK"."""
    clean = sender.strip().upper()
    match = _HEADER.match(clean)
    return match.group("id") if match else clean


def _templates(entries: Sequence[dict[str, Any]], amount: str) -> tuple[Template, ...]:
    found = []
    for entry in entries:
        kind = str(entry.get("account_kind", "account"))
        if entry["type"] not in ("DEBIT", "CREDIT") or kind not in ("account", "card"):
            raise ValueError(f"sms_patterns.yaml: bad template {entry}")
        pattern = re.compile(str(entry["pattern"]).replace("{AMOUNT}", amount), re.IGNORECASE | re.DOTALL)
        if "amount" not in pattern.groupindex:
            raise ValueError(f"sms_patterns.yaml: template without an amount group: {entry['pattern']}")
        found.append(
            Template(
                type="DEBIT" if entry["type"] == "DEBIT" else "CREDIT",
                pattern=pattern,
                date_formats=tuple(str(f) for f in entry.get("date_formats") or []),
                mode=entry.get("mode"),
                account_kind="card" if kind == "card" else "account",
            )
        )
    return tuple(found)


def parse_rules(data: dict[str, Any]) -> SmsRules:
    amount = str(data["amount"])
    banks = tuple(
        BankPatterns(
            id=str(entry["id"]),
            bank=str(entry["bank"]),
            senders=frozenset(str(s).upper() for s in entry["senders"]),
            templates=_templates(entry["templates"], amount),
            cues=tuple(re.compile(str(cue), re.IGNORECASE) for cue in entry.get("cues") or []),
        )
        for entry in data["banks"]
    )
    return SmsRules(
        ignore=tuple(re.compile(str(p), re.IGNORECASE) for p in data["ignore"]),
        banks=banks,
        generic=_templates(data["generic"], amount),
        fields={
            str(name): re.compile(str(pattern).replace("{AMOUNT}", amount), re.IGNORECASE)
            for name, pattern in data["generic_fields"].items()
        },
    )


@lru_cache
def sms_rules() -> SmsRules:
    return parse_rules(load_rule_file("sms_patterns", INGEST_DIR))


def message_hash(message: SmsMessage) -> str:
    """Identifies one SMS (its sender, text and time) without keeping the text: the dedupe key within a batch."""
    key = f"{sender_header(message.sender)}|{message.received_at.isoformat()}|{_SPACES.sub(' ', message.body.strip())}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


# --- one message ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SmsOutcome:
    """What one message was: a transaction, ignored (not money moving), or unreadable (with the reason)."""

    kind: Literal["transaction", "ignored", "unreadable"]
    txn: RawTxn | None = None
    reason: str | None = None


def _group(match: re.Match[str], name: str) -> str | None:
    if name not in match.re.groupindex:
        return None
    value = match.group(name)
    return _SPACES.sub(" ", value).strip(" .;,") if value else None


def _field(rules: SmsRules, name: str, body: str) -> str | None:
    pattern = rules.fields.get(name)
    found = pattern.search(body) if pattern else None
    return _SPACES.sub(" ", found.group(name)).strip(" .;,") if found else None


def _amount(text: str | None) -> Decimal | None:
    if not text:
        return None
    try:
        value, _ = parse_amount(text, keep_zero=True)
    except AmountError:
        return None
    return value


def _narration(mode: str, txn_type: TxnType, party: str | None, ref: str | None) -> str:
    parts = [mode, "DR" if txn_type == "DEBIT" else "CR", party or "", f"REF {ref}" if ref else ""]
    return " ".join(part for part in parts if part)


def _read(
    number: int, message: SmsMessage, template: Template, match: re.Match[str], bank: str | None, rules: SmsRules
) -> SmsOutcome:
    generic = template in rules.generic
    amount = _amount(_group(match, "amount"))
    if amount is None or amount <= 0:
        return SmsOutcome("unreadable", reason="no readable amount")
    received = message.received_at.astimezone(IST).date()
    date_text = _group(match, "date") or (_field(rules, "date", message.body) if generic else None)
    txn_date: date = received
    if date_text:
        found = parse_date(date_text, template.date_formats)
        if found is None:
            return SmsOutcome("unreadable", reason=f"unreadable date {date_text!r}")
        txn_date = found
    merchant = _group(match, "merchant") or (_field(rules, "merchant", message.body) if generic else None)
    vpa = _group(match, "vpa")
    ref = _group(match, "ref") or (_field(rules, "ref", message.body) if generic else None)
    balance_text = _group(match, "balance") or (_field(rules, "balance", message.body) if generic else None)
    account = _group(match, "account")
    channel = _group(match, "channel")
    config = csv_rules()
    party = merchant or vpa
    mode = (
        template.mode
        or channel
        or next(
            (name for name, pattern in config.modes if pattern.search(f"{party or ''} {message.body}")),
            config.default_mode,
        )
    )
    hint = f"XXXX{account}" if account else None
    if hint and template.account_kind == "card":
        hint = f"CARD{account}"
    return SmsOutcome(
        "transaction",
        RawTxn(
            row=number,
            txn_date=txn_date,
            amount=amount,
            type=template.type,
            narration=_narration(mode.upper(), template.type, party, ref or None),
            mode=mode.upper(),
            balance=_amount(balance_text),
            reference=ref or None,
            account_hint=hint,
            counterparty=party,
            locator=f"sms={number}",
            bank=bank,
        ),
    )


def best_bank_match(body: str, rules: SmsRules) -> tuple[BankPatterns, Template, re.Match[str]] | None:
    """For an SMS without a known sender: the bank template that fits the body. Each bank offers its first matching
    template; one bank only wins outright, else the bank the body names, then the match reading more fields, then
    the longer match, then the file order (deterministic)."""
    found: list[tuple[tuple[int, int, int, int], BankPatterns, Template, re.Match[str]]] = []
    for order, bank in enumerate(rules.banks):
        for template in bank.templates:
            if match := template.pattern.search(body):
                fields = sum(1 for value in match.groupdict().values() if value)
                rank = (int(bank.named_in(body)), fields, match.end() - match.start(), -order)
                found.append((rank, bank, template, match))
                break
    if not found:
        return None
    _, bank, template, match = max(found, key=lambda item: item[0])
    return bank, template, match


def read_message(number: int, message: SmsMessage, rules: SmsRules | None = None) -> SmsOutcome:
    config = rules or sms_rules()
    body = message.body.strip()
    if not body or any(pattern.search(body) for pattern in config.ignore):
        return SmsOutcome("ignored")
    bank = config.bank_for(message.sender)
    if bank is None and (best := best_bank_match(body, config)):
        return _read(number, message, best[1], best[2], best[0].bank, config)
    named = bank or config.bank_named_in(body)
    for template in (*(bank.templates if bank else ()), *config.generic):
        if match := template.pattern.search(body):
            return _read(number, message, template, match, named.bank if named else None, config)
    if _MONEY_WORDS.search(body) and _MONEY.search(body):
        return SmsOutcome("unreadable", reason="looks like a transaction, but no template matches")
    return SmsOutcome("ignored")


def _banks_by_account(rows: list[RawTxn]) -> list[RawTxn]:
    """A row with no bank takes the bank of the batch's other rows with the same account ending, if they agree."""
    banks: dict[str, set[str]] = {}
    for row in rows:
        if row.bank and row.account_hint:
            banks.setdefault(row.account_hint, set()).add(row.bank)
    return [
        replace(row, bank=next(iter(banks[row.account_hint])))
        if row.bank is None and row.account_hint and len(banks.get(row.account_hint, ())) == 1
        else row
        for row in rows
    ]


def parse_sms(messages: Sequence[SmsMessage], rules: SmsRules | None = None) -> ParseResult:
    """Every message read; the same SMS twice in a batch (same sender, time and text) counts once."""
    config = rules or sms_rules()
    result = ParseResult(kind="sms", profile="sms", bank=None, account_hint=None)
    seen: set[str] = set()
    for number, message in enumerate(messages, 1):
        key = message_hash(message)
        if key in seen:
            result.ignored += 1
            continue
        seen.add(key)
        outcome = read_message(number, message, config)
        if outcome.kind == "transaction" and outcome.txn is not None:
            result.rows.append(outcome.txn)
        elif outcome.kind == "unreadable":
            text = _SPACES.sub(" ", message.body.strip())[:200]
            result.unreadable.append(UnreadableRow(number, outcome.reason or "unreadable", text, f"sms={number}"))
        else:
            result.ignored += 1
    result.rows = _banks_by_account(result.rows)
    banks = {row.bank for row in result.rows if row.bank}
    if len(banks) == 1:
        result.bank = banks.pop()
    hints = {row.account_hint for row in result.rows if row.account_hint}
    if len(hints) == 1:
        result.account_hint = hints.pop()
    return result
