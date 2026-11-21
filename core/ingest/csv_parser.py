"""CSV bank statements -> RawTxn rows (docs/COACH_BUILD_PLAN.md C1), using the layouts in
config/ingest/csv_profiles.yaml.

Works out the encoding (UTF-8 with or without a BOM, UTF-16, else Windows-1252), the delimiter and the header row,
then picks the bank profile whose signature headers are on that row (or `generic`). Every data row becomes a RawTxn,
an UnreadableRow with the reason, or is skipped as an opening/closing balance line, total or footer. Amounts accept
₹, Rs., INR, Indian digit grouping, a minus sign, brackets and Dr/Cr suffixes. Nothing here is guessed by a model.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any, Final

from core.config import REPO_ROOT
from core.ingest.models import ImportFileError, ParseResult, RawTxn, TxnType, UnreadableRow
from core.rules import load_rule_file

INGEST_DIR: Final = REPO_ROOT / "config" / "ingest"
PROFILES_SOURCE: Final = "config/ingest/csv_profiles.yaml"
FIELDS: Final = ("date", "value_date", "narration", "reference", "debit", "credit", "amount", "type", "balance")
_NON_WORD: Final = re.compile(r"[^0-9a-z]+")
_CURRENCY: Final = re.compile(r"₹|\bINR\b|\bRs\.?", re.IGNORECASE)
_DR_CR: Final = re.compile(r"^(?:(?P<pre>dr|cr)\.?\s*)?(?P<body>.*?)(?:\s*(?P<post>dr|cr)\.?)?$", re.IGNORECASE)
_SPACES: Final = re.compile(r"\s+")


class AmountError(ValueError):
    pass


def normalise_header(text: str) -> str:
    return " ".join(_NON_WORD.sub(" ", text.strip().lower()).split())


@dataclass(frozen=True)
class CsvProfile:
    id: str
    bank: str | None
    signature: frozenset[str]
    columns: dict[str, tuple[str, ...]]
    date_formats: tuple[str, ...]

    def map_columns(self, headers: list[str]) -> dict[str, list[int]] | None:
        """Column indexes per field (narration may span several), or None when the row isn't this layout."""
        if not self.signature <= set(headers):
            return None
        used: set[int] = set()
        mapping: dict[str, list[int]] = {}
        for name in FIELDS:
            found: list[int] = []
            for alias in self.columns.get(name, ()):
                for index, header in enumerate(headers):
                    if header == alias and index not in used:
                        found.append(index)
                        used.add(index)
                        break
                if found and name != "narration":
                    break
            if found:
                mapping[name] = found
        has_amount = "debit" in mapping or "credit" in mapping or "amount" in mapping
        return mapping if "date" in mapping and has_amount else None


@dataclass(frozen=True)
class CsvRules:
    profiles: tuple[CsvProfile, ...]
    header_scan_lines: int
    delimiters: tuple[str, ...]
    debit_words: frozenset[str]
    credit_words: frozenset[str]
    balance_rows: tuple[re.Pattern[str], ...]
    footer_rows: tuple[re.Pattern[str], ...]
    stop_rows: tuple[re.Pattern[str], ...]
    account_patterns: tuple[re.Pattern[str], ...]
    modes: tuple[tuple[str, re.Pattern[str]], ...]
    default_mode: str

    def profile(self, profile_id: str) -> CsvProfile:
        found = next((p for p in self.profiles if p.id == profile_id), None)
        if found is None:
            raise ImportFileError(f"Unknown statement layout {profile_id!r}.", 422)
        return found


def parse_rules(data: dict[str, Any]) -> CsvRules:
    def regexes(key: str) -> tuple[re.Pattern[str], ...]:
        return tuple(re.compile(str(pattern), re.IGNORECASE) for pattern in data[key])

    profiles = []
    for entry in data["profiles"]:
        columns = {
            str(name): tuple(normalise_header(str(alias)) for alias in aliases or [])
            for name, aliases in entry["columns"].items()
        }
        unknown = set(columns) - set(FIELDS)
        if unknown:
            raise ValueError(f"csv_profiles.yaml: {entry['id']} has unknown columns {sorted(unknown)}")
        profiles.append(
            CsvProfile(
                id=str(entry["id"]),
                bank=entry.get("bank"),
                signature=frozenset(normalise_header(str(h)) for h in entry.get("signature") or []),
                columns=columns,
                date_formats=tuple(str(f) for f in entry["date_formats"]),
            )
        )
    if not profiles or profiles[-1].signature:
        raise ValueError("csv_profiles.yaml: the last profile must be the generic one, with no signature")
    return CsvRules(
        profiles=tuple(profiles),
        header_scan_lines=int(data["header_scan_lines"]),
        delimiters=tuple(str(d) for d in data["delimiters"]),
        debit_words=frozenset(str(w).lower() for w in data["type_values"]["debit"]),
        credit_words=frozenset(str(w).lower() for w in data["type_values"]["credit"]),
        balance_rows=regexes("balance_rows"),
        footer_rows=regexes("footer_rows"),
        stop_rows=regexes("stop_rows"),
        account_patterns=regexes("account_patterns"),
        modes=tuple((str(m["mode"]), re.compile(str(m["pattern"]), re.IGNORECASE)) for m in data["modes"]),
        default_mode=str(data["default_mode"]),
    )


@lru_cache
def csv_rules() -> CsvRules:
    return parse_rules(load_rule_file("csv_profiles", INGEST_DIR))


# --- bytes to rows --------------------------------------------------------------------------------------------


def decode(data: bytes) -> tuple[str, str]:
    """The text and the encoding it was read with."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "utf-16"
    try:
        return data.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), "cp1252"


def detect_delimiter(text: str, candidates: tuple[str, ...]) -> str:
    """The candidate that splits the most lines into the same number of columns (ties: listed first)."""
    lines = [line for line in text.splitlines() if line.strip()][:40]
    best, best_score = candidates[0], -1
    for delimiter in candidates:
        counts = [len(next(csv.reader([line], delimiter=delimiter))) for line in lines]
        multi = [count for count in counts if count > 1]
        if not multi:
            continue
        typical = max(set(multi), key=multi.count)
        score = multi.count(typical) * typical
        if score > best_score:
            best, best_score = delimiter, score
    return best


def parse_amount(text: str, *, keep_zero: bool = False) -> tuple[Decimal | None, str | None]:
    """("1,23,456.50 Dr") -> (Decimal("123456.50"), "dr"). Blank and "-" read as None, and so does zero unless
    `keep_zero` (a balance can be zero; a debit column's "0.00" means no debit). Signs are kept."""
    raw = _SPACES.sub(" ", _CURRENCY.sub("", text.replace("\u00a0", " "))).strip()
    if raw in ("", "-", "--", "—"):
        return None, None
    match = _DR_CR.match(raw)
    suffix = None
    if match:
        suffix = (match.group("pre") or match.group("post") or "").lower() or None
        raw = match.group("body").strip()
    negative = raw.startswith("(") and raw.endswith(")")
    raw = raw.strip("()").replace(",", "").replace(" ", "")
    if raw.startswith("+"):
        raw = raw[1:]
    if raw.startswith("-"):
        negative, raw = True, raw[1:]
    if not raw:
        return None, suffix
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise AmountError(f"unreadable amount {text.strip()!r}") from None
    if value == 0 and not keep_zero:
        return None, suffix
    return (-value if negative else value), suffix


def parse_date(text: str, formats: tuple[str, ...]) -> date | None:
    clean = _SPACES.sub(" ", text.strip())
    if not clean:
        return None
    # Some exports add a time ("01/11/2026 10:32:00"); only the day counts.
    candidates = [clean, clean.split(" ")[0]] if re.search(r"\d{1,2}:\d{2}", clean) else [clean]
    for candidate in candidates:
        for fmt in formats:
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    return None


def mask_account(raw: str) -> str | None:
    digits = re.sub(r"\D", "", raw)
    return f"XXXX{digits[-4:]}" if len(digits) >= 4 else None


# --- the parser -----------------------------------------------------------------------------------------------


def _cell(row: list[str], indexes: list[int] | None) -> str:
    if not indexes:
        return ""
    return " ".join(row[i].strip() for i in indexes if i < len(row) and row[i].strip())


def _find_header(
    rows: list[list[str]], rules: CsvRules, forced: CsvProfile | None
) -> tuple[int, CsvProfile, dict[str, list[int]]]:
    profiles = (forced,) if forced else rules.profiles
    for index, row in enumerate(rows[: rules.header_scan_lines]):
        headers = [normalise_header(cell) for cell in row]
        if sum(1 for h in headers if h) < 2:
            continue
        for profile in profiles:
            mapping = profile.map_columns(headers)
            if mapping is not None:
                return index, profile, mapping
    raise ImportFileError(
        "Couldn't find the transactions in this file: no header row with a date and amount columns.", 422
    )


def _account_hint(rows: list[list[str]], until: int, rules: CsvRules) -> str | None:
    for row in rows[:until]:
        line = " ".join(cell for cell in row if cell.strip())
        for pattern in rules.account_patterns:
            if (match := pattern.search(line)) and (masked := mask_account(match.group(1))):
                return masked
    return None


def _mode(narration: str, rules: CsvRules) -> str:
    return next((mode for mode, pattern in rules.modes if pattern.search(narration)), rules.default_mode)


def _txn_type_word(text: str, rules: CsvRules) -> TxnType | None:
    word = normalise_header(text)
    if word in rules.debit_words:
        return "DEBIT"
    if word in rules.credit_words:
        return "CREDIT"
    return None


def _amount_and_type(row: list[str], mapping: dict[str, list[int]], rules: CsvRules) -> tuple[Decimal, TxnType]:
    """Raises AmountError with the reason when the row has no single readable amount."""
    if "debit" in mapping or "credit" in mapping:
        debit, _ = parse_amount(_cell(row, mapping.get("debit")))
        credit, _ = parse_amount(_cell(row, mapping.get("credit")))
        if debit is not None and credit is not None:
            raise AmountError("both a debit and a credit amount")
        if debit is not None:
            return abs(debit), "DEBIT"
        if credit is not None:
            return abs(credit), "CREDIT"
        if "amount" not in mapping:
            raise AmountError("no amount")
    value, suffix = parse_amount(_cell(row, mapping.get("amount")))
    if value is None:
        raise AmountError("no amount")
    stated = _txn_type_word(_cell(row, mapping.get("type")), rules) if "type" in mapping else None
    if stated is None and suffix:
        stated = "DEBIT" if suffix == "dr" else "CREDIT"
    if stated is None:
        if "type" in mapping and _cell(row, mapping.get("type")) and value > 0:
            raise AmountError(f"unknown debit/credit marker {_cell(row, mapping.get('type'))!r}")
        stated = "DEBIT" if value < 0 else "CREDIT"
    return abs(value), stated


def _balance(row: list[str], mapping: dict[str, list[int]]) -> Decimal | None:
    try:
        value, suffix = parse_amount(_cell(row, mapping.get("balance")), keep_zero=True)
    except AmountError:
        return None
    if value is None:
        return None
    return -abs(value) if suffix == "dr" else value


def _has_amount(row: list[str], mapping: dict[str, list[int]], rules: CsvRules) -> bool:
    try:
        _amount_and_type(row, mapping, rules)
    except AmountError as error:
        return str(error) != "no amount"
    return True


def parse_csv(data: bytes, *, profile: str | None = None, rules: CsvRules | None = None) -> ParseResult:
    config = rules or csv_rules()
    text, encoding = decode(data)
    if "\x00" in text:
        raise ImportFileError("This doesn't look like a CSV file.", 415)
    delimiter = detect_delimiter(text, config.delimiters)
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    forced = config.profile(profile) if profile else None
    header_index, chosen, mapping = _find_header(rows, config, forced)
    result = ParseResult(
        kind="csv",
        profile=chosen.id,
        bank=chosen.bank,
        account_hint=_account_hint(rows, header_index, config),
        header_row=header_index + 1,
        delimiter=delimiter,
        encoding=encoding,
    )
    for index in range(header_index + 1, len(rows)):
        row = rows[index]
        line_number = index + 1
        if not any(cell.strip() for cell in row):
            continue
        whole = " ".join(cell.strip() for cell in row if cell.strip())
        narration = _SPACES.sub(" ", _cell(row, mapping.get("narration"))).strip()
        if any(p.search(narration) or p.search(whole) for p in config.balance_rows):
            result.ignored += 1
            continue
        date_text = _cell(row, mapping.get("date"))
        txn_date = parse_date(date_text, chosen.date_formats)
        if txn_date is None:
            if any(p.search(whole) for p in config.stop_rows):
                result.ignored += 1
                break
            if any(p.search(whole) for p in config.footer_rows):
                result.ignored += 1
            elif date_text:
                result.unreadable.append(UnreadableRow(line_number, f"unreadable date {date_text!r}", whole[:200]))
            elif _has_amount(row, mapping, config):
                result.unreadable.append(UnreadableRow(line_number, "no date", whole[:200]))
            elif narration and result.rows:
                # A narration that runs on to the next line in some exports.
                last = result.rows[-1]
                result.rows[-1] = replace(last, narration=f"{last.narration} {narration}")
            else:
                result.ignored += 1
            continue
        try:
            amount, txn_type = _amount_and_type(row, mapping, config)
        except AmountError as error:
            result.unreadable.append(UnreadableRow(line_number, str(error), whole[:200]))
            continue
        result.rows.append(
            RawTxn(
                row=line_number,
                txn_date=txn_date,
                amount=amount,
                type=txn_type,
                narration=narration or "(no description)",
                mode=_mode(narration, config),
                balance=_balance(row, mapping),
                reference=_cell(row, mapping.get("reference")) or None,
                value_date=parse_date(_cell(row, mapping.get("value_date")), chosen.date_formats),
                account_hint=result.account_hint,
            )
        )
    if not result.rows and not result.unreadable:
        raise ImportFileError("The file has a header but no transactions.", 422)
    return result
