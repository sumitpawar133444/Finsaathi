"""PDF bank statements -> RawTxn rows (docs/COACH_BUILD_PLAN.md C2), using the layouts in
config/ingest/pdf_profiles.yaml.

Each page is read in up to three ways; the first that finds the transaction table wins:
1. tables: a ruled table (pdfplumber) whose header row has a date and amount columns is read cell by cell;
2. positions: the page's words are grouped into lines; on the header line, words close together form the column
   labels, and every word below is put in the column it sits under (an amount only in an amount column). A page
   without a header line continues the previous page's columns;
3. the LLM row locator (optional, `llm_fallback`): for a page with text but no transaction table, the LLM may only
   say where each row's date, narration, amount and balance are, as spans of the page text. A row is kept only when
   every amount it returns appears verbatim in the page text at that span (AGENTS rule 2); its numbers are read by
   the same deterministic code as the other rows, never taken from the model.

Rows then follow the CSV rules (config/ingest/csv_profiles.yaml): amounts with ₹/Rs./INR, Indian digit grouping and
Dr/Cr markers, opening/closing balance lines, totals and footers skipped, narrations that run on to the next line
joined. Where the statement prints an opening and a closing balance, the parsed credits minus debits must account for
the difference; otherwise the result carries a `balance_mismatch` review item with the gap. A PDF with no text layer
(a scan) carries `scanned_pdf_ocr_unavailable`: OCR is TODO(verify) behind the LLM provider, with the same
number check.

The password of a protected PDF is used to open it and then forgotten: it is never stored, logged or put in an error.
"""

from __future__ import annotations

import io
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final, Protocol

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException

from core.ingest.csv_parser import (
    FIELDS,
    INGEST_DIR,
    AmountError,
    CsvProfile,
    CsvRules,
    _amount_and_type,
    _balance,
    _has_amount,
    _mode,
    csv_rules,
    mask_account,
    normalise_header,
    parse_amount,
    parse_date,
)
from core.ingest.models import ImportFileError, ParseResult, RawTxn, UnreadableRow
from core.rules import load_rule_file
from integrations.llm.provider import LLMError

PROFILES_SOURCE: Final = "config/ingest/pdf_profiles.yaml"
LOCATE_TASK: Final = "statement_rows"
PASSWORD_REQUIRED: Final = "pdf_password_required"
SCANNED: Final = "scanned_pdf_ocr_unavailable"
BALANCE_MISMATCH: Final = "balance_mismatch"
LLM_ROWS_DROPPED: Final = "llm_rows_dropped"
# A word that can be (part of) an amount cell: "1,10,000.00", "(450.00)", "500.00Cr", "Cr", "Rs.".
_AMOUNT_WORD: Final = re.compile(
    r"^\(?[-+]?(?:₹|Rs\.?|INR)?\d[\d,]*(?:\.\d{1,2})?\)?(?:Dr|Cr)?\.?$|^(?:Dr|Cr)\.?$|^(?:₹|Rs\.?|INR)$", re.IGNORECASE
)
# An amount written in running text ("Opening Balance : Rs. 45,000.00 Cr").
_AMOUNT_IN_TEXT: Final = re.compile(
    r"(?<![\d,.])\(?-?(?:(?:₹|Rs\.?|INR)\s?)?\d[\d,]*\.\d{2}\)?(?:\s?(?:Dr|Cr)\b)?", re.IGNORECASE
)
_AMOUNT_FIELDS: Final = frozenset({"debit", "credit", "amount", "balance"})
_HEADING_LINES: Final = 8


class RowLocator(Protocol):
    """What the parser needs from an LLM provider (integrations/llm/router.py `locate`)."""

    def locate(self, task: str, text: str) -> dict[str, Any]: ...


@dataclass(frozen=True)
class PdfProfile:
    id: str
    bank: str | None
    signature: tuple[str, ...]
    # The header labels and date formats, in the CSV parser's shape (its `signature` is unused here).
    layout: CsvProfile


@dataclass(frozen=True)
class PdfRules:
    profiles: tuple[PdfProfile, ...]
    line_tolerance: float
    cell_gap: float
    min_text_chars: int
    llm_fallback: bool
    opening: tuple[re.Pattern[str], ...]
    closing: tuple[re.Pattern[str], ...]
    tolerance: Decimal

    def profile(self, profile_id: str) -> PdfProfile:
        found = next((p for p in self.profiles if p.id == profile_id), None)
        if found is None:
            raise ImportFileError(f"Unknown statement layout {profile_id!r}.", 422)
        return found


def parse_rules(data: dict[str, Any]) -> PdfRules:
    profiles = []
    for entry in data["profiles"]:
        columns = {
            str(name): tuple(normalise_header(str(alias)) for alias in aliases or [])
            for name, aliases in entry["columns"].items()
        }
        unknown = set(columns) - set(FIELDS)
        if unknown:
            raise ValueError(f"pdf_profiles.yaml: {entry['id']} has unknown columns {sorted(unknown)}")
        profiles.append(
            PdfProfile(
                id=str(entry["id"]),
                bank=entry.get("bank"),
                signature=tuple(normalise_header(str(s)) for s in entry.get("signature") or []),
                layout=CsvProfile(
                    id=str(entry["id"]),
                    bank=entry.get("bank"),
                    signature=frozenset(),
                    columns=columns,
                    date_formats=tuple(str(f) for f in entry["date_formats"]),
                ),
            )
        )
    if not profiles or profiles[-1].signature:
        raise ValueError("pdf_profiles.yaml: the last profile must be the generic one, with no signature")

    def regexes(key: str) -> tuple[re.Pattern[str], ...]:
        return tuple(re.compile(str(pattern), re.IGNORECASE) for pattern in data[key])

    return PdfRules(
        profiles=tuple(profiles),
        line_tolerance=float(data["line_tolerance"]),
        cell_gap=float(data["cell_gap"]),
        min_text_chars=int(data["min_text_chars"]),
        llm_fallback=bool(data["llm_fallback"]),
        opening=regexes("opening_balance"),
        closing=regexes("closing_balance"),
        tolerance=Decimal(str(data["reconcile_tolerance"])),
    )


@lru_cache
def pdf_rules() -> PdfRules:
    return parse_rules(load_rule_file("pdf_profiles", INGEST_DIR))


# --- opening the file -----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Word:
    text: str
    x0: float
    x1: float
    top: float

    @property
    def centre(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class _Line:
    number: int
    top: float
    words: list[_Word]

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)


@dataclass
class _Page:
    number: int
    text: str
    lines: list[_Line]
    # Each ruled table as rows of (cell texts, top edge of the row).
    tables: list[list[tuple[list[str], float]]] = field(default_factory=list)


def _group_lines(words: Sequence[dict[str, Any]], tolerance: float) -> list[_Line]:
    lines: list[_Line] = []
    for raw in sorted(words, key=lambda w: (float(w["top"]), float(w["x0"]))):
        word = _Word(str(raw["text"]), float(raw["x0"]), float(raw["x1"]), float(raw["top"]))
        if lines and abs(lines[-1].top - word.top) <= tolerance:
            lines[-1].words.append(word)
        else:
            lines.append(_Line(len(lines) + 1, word.top, [word]))
    for line in lines:
        line.words.sort(key=lambda w: w.x0)
    return lines


def _cell_text(page: Any, bbox: Any) -> str:
    if bbox is None:
        return ""
    return " ".join((page.within_bbox(bbox).extract_text() or "").split())


def _open(data: bytes, password: str | None, rules: PdfRules) -> list[_Page]:
    try:
        with pdfplumber.open(io.BytesIO(data), password=password or "") as document:
            pages = []
            for number, page in enumerate(document.pages, 1):
                words = page.extract_words(x_tolerance=1.5, y_tolerance=rules.line_tolerance)
                tables = [
                    [([_cell_text(page, cell) for cell in row.cells], float(row.bbox[1])) for row in table.rows]
                    for table in page.find_tables()
                ]
                lines = _group_lines(words, rules.line_tolerance)
                pages.append(_Page(number, page.extract_text() or "", lines, tables))
            return pages
    except PdfminerException as error:
        cause = error.args[0] if error.args else None
        if isinstance(cause, PDFPasswordIncorrect):
            message = "This PDF is password protected. Enter its password to read it (it is not stored)."
            if password:
                message = "That password didn't open the PDF. Check it and try again (it is not stored)."
            raise ImportFileError(message, 422, PASSWORD_REQUIRED) from None
        raise ImportFileError("This file starts like a PDF but can't be opened as one.", 415) from None


# --- the header and the columns -------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Column:
    field: str
    x0: float
    x1: float

    @property
    def centre(self) -> float:
        return (self.x0 + self.x1) / 2


def _header_cells(line: _Line, gap: float) -> list[tuple[str, float, float]]:
    cells: list[tuple[str, float, float]] = []
    for word in line.words:
        if cells and word.x0 - cells[-1][2] <= gap:
            text, x0, _ = cells[-1]
            cells[-1] = (f"{text} {word.text}", x0, word.x1)
        else:
            cells.append((word.text, word.x0, word.x1))
    return cells


def _columns(line: _Line, profile: PdfProfile, rules: PdfRules) -> list[_Column] | None:
    cells = _header_cells(line, rules.cell_gap)
    mapping = profile.layout.map_columns([normalise_header(text) for text, _, _ in cells])
    if mapping is None:
        return None
    columns = [_Column(name, cells[i][1], cells[i][2]) for name, indexes in mapping.items() for i in indexes]
    return sorted(columns, key=lambda column: column.x0)


def _amount_region(columns: Sequence[_Column]) -> float:
    """Where the amount columns start: halfway between the last text label before the first amount column and that
    amount column's label. Amounts are usually right-aligned, text left-aligned."""
    first = next((i for i, column in enumerate(columns) if column.field in _AMOUNT_FIELDS), len(columns))
    if first == len(columns):
        return float("inf")
    before = columns[first - 1].x1 if first else columns[first].x0
    return (before + columns[first].x0) / 2


def _column_for(word: _Word, columns: Sequence[_Column], region: float) -> _Column:
    """Left of the amount region, text is left-aligned: the last column whose label starts at or before the word
    (a long narration stays in the narration). In the region, the column the word sits under (or nearest by right
    edge, where right-aligned amounts line up)."""
    if word.centre < region:
        text = [column for column in columns if column.centre < region]
        return next((c for c in reversed(text) if c.x0 <= word.x0 + 2), text[0] if text else columns[0])
    right = [column for column in columns if column.centre >= region]

    def overlap(column: _Column) -> float:
        return min(word.x1, column.x1) - max(word.x0, column.x0)

    best = max(right, key=overlap)
    if overlap(best) > 0:
        return best
    return min(right, key=lambda column: min(abs(column.x1 - word.x1), abs(column.centre - word.centre)))


def _fields_from_words(line: _Line, columns: Sequence[_Column]) -> dict[str, str]:
    """The line's text per column. A word under an amount column that isn't an amount belongs to the narration."""
    region = _amount_region(columns)
    found: dict[str, list[str]] = {}
    for word in line.words:
        name = _column_for(word, columns, region).field
        if name in _AMOUNT_FIELDS and not _AMOUNT_WORD.match(word.text):
            name = "narration"
        found.setdefault(name, []).append(word.text)
    return {name: " ".join(parts) for name, parts in found.items()}


def _fields_from_cells(cells: list[str], mapping: dict[str, list[int]]) -> dict[str, str]:
    return {
        name: " ".join(cells[i] for i in indexes if i < len(cells) and cells[i]).strip()
        for name, indexes in mapping.items()
    }


# --- one line to one transaction ------------------------------------------------------------------------------


def _as_row(fields: dict[str, str]) -> tuple[list[str], dict[str, list[int]]]:
    """The fields as a CSV row and mapping, so amounts follow exactly the CSV rules."""
    names = [name for name in FIELDS if name in fields]
    return [fields[name] for name in names], {name: [i] for i, name in enumerate(names)}


def _first_amount(text: str) -> Decimal | None:
    for match in _AMOUNT_IN_TEXT.finditer(text):
        try:
            value, suffix = parse_amount(match.group(0), keep_zero=True)
        except AmountError:
            continue
        if value is not None:
            return -abs(value) if suffix == "dr" else value
    return None


def _balance_after(text: str, patterns: Sequence[re.Pattern[str]]) -> Decimal | None:
    for pattern in patterns:
        if match := pattern.search(text):
            return _first_amount(text[match.end() :])
    return None


@dataclass
class _State:
    result: ParseResult
    profile: PdfProfile
    csv: CsvRules
    rules: PdfRules
    rows_read: int = 0
    # The last ruled table's column count and header mapping.
    table: tuple[int, dict[str, list[int]]] | None = None

    def next_row(self) -> int:
        self.rows_read += 1
        return self.rows_read


def _note_balances(state: _State, text: str) -> bool:
    """Keeps an opening/closing balance printed on this line (the first opening, the last closing: a multi-page
    statement may print a running closing balance per page). True if the line had one."""
    opening = _balance_after(text, state.rules.opening)
    closing = _balance_after(text, state.rules.closing)
    if opening is not None and state.result.opening_balance is None:
        state.result.opening_balance = opening
    if closing is not None:
        state.result.stated_closing_balance = closing
    return opening is not None or closing is not None


def _read_line(state: _State, fields: dict[str, str], whole: str, page: int, line: int) -> bool:
    """Adds the line's transaction (or why it couldn't be read). False at a row after which the page has no more
    transactions (a statement summary, a legend)."""
    config, layout, result = state.csv, state.profile.layout, state.result
    locator = f"page={page}&line={line}"
    narration = " ".join(fields.get("narration", "").split())
    if any(p.search(narration) or p.search(whole) for p in config.balance_rows):
        _note_balances(state, whole)
        result.ignored += 1
        return True
    date_text = fields.get("date", "")
    txn_date = parse_date(date_text, layout.date_formats)
    row, mapping = _as_row(fields)
    if txn_date is None:
        if any(p.search(whole) for p in config.stop_rows):
            result.ignored += 1
            return False
        if any(p.search(whole) for p in config.footer_rows) or _note_balances(state, whole):
            result.ignored += 1
        elif date_text and re.search(r"\d", date_text):
            reason = f"unreadable date {date_text!r}"
            result.unreadable.append(UnreadableRow(state.next_row(), reason, whole[:200], locator))
        elif _has_amount(row, mapping, config):
            result.unreadable.append(UnreadableRow(state.next_row(), "no date", whole[:200], locator))
        elif narration and result.rows and (result.rows[-1].locator or "").startswith(f"page={page}&"):
            # A narration that runs on to the next line.
            last = result.rows[-1]
            result.rows[-1] = replace(last, narration=f"{last.narration} {narration}")
        else:
            result.ignored += 1
        return True
    try:
        amount, txn_type = _amount_and_type(row, mapping, config)
    except AmountError as error:
        result.unreadable.append(UnreadableRow(state.next_row(), str(error), whole[:200], locator))
        return True
    result.rows.append(
        RawTxn(
            row=state.next_row(),
            txn_date=txn_date,
            amount=amount,
            type=txn_type,
            narration=narration or "(no description)",
            mode=_mode(narration, config),
            balance=_balance(row, mapping),
            reference=fields.get("reference") or None,
            value_date=parse_date(fields.get("value_date", ""), layout.date_formats),
            account_hint=result.account_hint,
            locator=locator,
        )
    )
    return True


# --- pages ----------------------------------------------------------------------------------------------------


def _table_mapping(cells: list[str], profile: PdfProfile) -> dict[str, list[int]] | None:
    return profile.layout.map_columns([normalise_header(cell) for cell in cells])


def _line_at(page: _Page, top: float) -> int:
    """The 1-based line of the page at a table row's top edge."""
    above = [line.number for line in page.lines if line.top <= top + 3]
    return above[-1] if above else 1


def _read_tables(state: _State, page: _Page) -> bool:
    """Reads the page's transaction tables. True if one had a matching header row (or continues the previous
    table's columns: a table split across pages often prints its header only once)."""
    found = False
    for table in page.tables:
        mapping = _table_mapping(table[0][0], state.profile) if table else None
        rows = table[1:]
        if mapping is None and state.table and table and len(table[0][0]) == state.table[0]:
            mapping, rows = state.table[1], table
        if mapping is None:
            continue
        state.table, found = (len(table[0][0]), mapping), True
        for cells, top in rows:
            whole = " ".join(cell for cell in cells if cell)
            at = _line_at(page, top)
            if whole and not _read_line(state, _fields_from_cells(cells, mapping), whole, page.number, at):
                break
    if found:
        # Balances printed outside the table ("Opening Balance: ...").
        table_text = {" ".join(c for c in cells if c) for table in page.tables for cells, _ in table}
        for line in page.lines:
            if line.text not in table_text:
                _note_balances(state, line.text)
    return found


def _read_positions(state: _State, page: _Page, carried: list[_Column] | None) -> list[_Column] | None:
    """Reads the page by word positions under its header line (or the previous page's columns). Returns the
    columns used, None if the page has no transaction table."""
    columns, header_at = carried, 0
    for line in page.lines:
        if (found := _columns(line, state.profile, state.rules)) is not None:
            columns, header_at = found, line.number
            break
    if columns is None:
        return None
    stopped = False
    for line in page.lines:
        if line.number <= header_at or stopped:
            # Above the table (bank, account, "Opening Balance: ...") or below its end (the summary).
            _note_balances(state, line.text)
            continue
        stopped = not _read_line(state, _fields_from_words(line, columns), line.text, page.number, line.number)
    return columns


def _has_header(pages: Sequence[_Page], profile: PdfProfile, rules: PdfRules) -> bool:
    return any(_columns(line, profile, rules) is not None for page in pages for line in page.lines) or any(
        _table_mapping(table[0][0], profile) is not None for page in pages for table in page.tables if table
    )


def _choose_profile(pages: Sequence[_Page], rules: PdfRules, forced: str | None) -> PdfProfile:
    if forced:
        return rules.profile(forced)
    # The bank's name is printed at the top; a narration further down can name another bank.
    heading = " ".join(line.text for line in pages[0].lines[:_HEADING_LINES]) if pages else ""
    first = f" {normalise_header(heading)} "
    for profile in rules.profiles:
        if profile.signature and not any(f" {phrase} " in first for phrase in profile.signature):
            continue
        if _has_header(pages, profile, rules):
            return profile
    return rules.profiles[-1]


def _account_hint(pages: Sequence[_Page], config: CsvRules) -> str | None:
    for line in pages[0].lines if pages else []:
        for pattern in config.account_patterns:
            if (match := pattern.search(line.text)) and (masked := mask_account(match.group(1))):
                return masked
    return None


# --- the LLM row locator --------------------------------------------------------------------------------------


def _span(text: str, item: Any) -> str | None:
    """The span's value if it really is at that place in `text`, else None."""
    if not isinstance(item, dict):
        return None
    value, start, end = item.get("value"), item.get("start"), item.get("end")
    if not isinstance(value, str) or not isinstance(start, int) or not isinstance(end, int):
        return None
    return value if 0 <= start < end <= len(text) and text[start:end] == value else None


def _located_row(state: _State, page: _Page, item: Any) -> RawTxn | None:
    """One row the LLM located, or None when any of its numbers isn't verbatim in the page text."""
    if not isinstance(item, dict) or item.get("type") not in ("DEBIT", "CREDIT"):
        return None
    amount_text = _span(page.text, item.get("amount"))
    date_text = _span(page.text, item.get("date"))
    balance_text = _span(page.text, item["balance"]) if item.get("balance") else None
    if amount_text is None or date_text is None or amount_text not in page.text:
        return None
    if item.get("balance") and balance_text is None:
        return None
    try:
        amount, _ = parse_amount(amount_text)
        balance = parse_amount(balance_text, keep_zero=True)[0] if balance_text else None
    except AmountError:
        return None
    txn_date = parse_date(date_text, state.profile.layout.date_formats)
    if txn_date is None or amount is None:
        return None
    narration = " ".join((_span(page.text, item.get("narration")) or "").split())
    line = page.text[: item["amount"]["start"]].count("\n") + 1
    return RawTxn(
        row=state.next_row(),
        txn_date=txn_date,
        amount=abs(amount),
        type="DEBIT" if item["type"] == "DEBIT" else "CREDIT",
        narration=narration or "(no description)",
        mode=_mode(narration, state.csv),
        balance=balance,
        account_hint=state.result.account_hint,
        locator=f"page={page.number}&line={line}",
    )


def _locate_rows(state: _State, page: _Page, llm: RowLocator) -> int:
    """Adds the rows the LLM located on the page. Returns how many it suggested that were dropped."""
    try:
        found = llm.locate(LOCATE_TASK, page.text)
    except LLMError:
        return 0
    items = found.get("rows") if isinstance(found, dict) else None
    dropped = 0
    for item in items if isinstance(items, list) else []:
        row = _located_row(state, page, item)
        if row is None:
            dropped += 1
        else:
            state.result.rows.append(row)
    return dropped


# --- the parser -----------------------------------------------------------------------------------------------


def reconcile(result: ParseResult, tolerance: Decimal = Decimal("0")) -> None:
    """Opening + credits - debits must equal the printed closing balance; if not, a `balance_mismatch` review item
    with the gap (stated - computed)."""
    opening, closing = result.opening_balance, result.stated_closing_balance
    if opening is None or closing is None or not result.rows:
        return
    computed = opening + result.credit_total - result.debit_total
    gap = closing - computed
    if abs(gap) > tolerance:
        result.review.append(
            {
                "code": BALANCE_MISMATCH,
                "detail": "The transactions read don't add up to the closing balance printed on the statement.",
                "opening_balance": str(opening),
                "credits": str(result.credit_total),
                "debits": str(result.debit_total),
                "computed_closing": str(computed),
                "stated_closing": str(closing),
                "gap": str(gap),
            }
        )


def parse_pdf(
    data: bytes,
    *,
    password: str | None = None,
    profile: str | None = None,
    rules: PdfRules | None = None,
    csv: CsvRules | None = None,
    llm: RowLocator | None = None,
) -> ParseResult:
    config = rules or pdf_rules()
    csv_config = csv or csv_rules()
    pages = _open(data, password, config)
    result = ParseResult(kind="pdf", profile="generic", bank=None, account_hint=None, pages=len(pages))
    if sum(len(page.text.strip()) for page in pages) < config.min_text_chars:
        result.review.append(
            {
                "code": SCANNED,
                "detail": "This PDF has no text layer (it looks scanned). Reading scans needs OCR, which isn't "
                "available yet: upload the bank's downloaded PDF or CSV instead.",
                "pages": len(pages),
            }
        )
        return result
    chosen = _choose_profile(pages, config, profile)
    result.profile, result.bank = chosen.id, chosen.bank
    result.account_hint = _account_hint(pages, csv_config)
    state = _State(result, chosen, csv_config, config)
    carried: list[_Column] | None = None
    dropped = 0
    for page in pages:
        if _read_tables(state, page):
            continue
        carried = _read_positions(state, page, carried)
        if carried is not None:
            continue
        for line in page.lines:
            _note_balances(state, line.text)
        if llm is not None and config.llm_fallback and len(page.text.strip()) >= config.min_text_chars:
            dropped += _locate_rows(state, page, llm)
    if dropped:
        result.review.append(
            {
                "code": LLM_ROWS_DROPPED,
                "detail": "Rows the reader suggested whose amounts aren't in the page text were left out.",
                "dropped": dropped,
            }
        )
    if not result.rows and not result.unreadable:
        raise ImportFileError("Couldn't find the transactions in this PDF: no table with dates and amounts.", 422)
    reconcile(result, config.tolerance)
    return result
