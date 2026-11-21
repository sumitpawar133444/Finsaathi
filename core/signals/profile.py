"""The living financial profile's figures (FinSaathi Coach C6): deterministic, rules in config/rules/profile.yaml.

Pure functions over the account data a consent allows (core.signals.context.UserFinance). Window: the last
`average_months` whole calendar months before today's month (as "Can I afford it?", core/decision/afford.py).
- income: the salary streams (recurring credits in `salary`), and the average monthly credits that are not
  transfers, refunds or interest (config/rules/insights.yaml), in whole rupees;
- fixed costs: recurring debit streams still active in the window (last seen on or after its first day), at each
  stream's usual (median) amount, grouped by category; transfers, investments and card bills are not fixed costs;
- variable spending: every other debit in the window that is spending (not a transfer or investment), averaged per
  category over the window's months, in whole rupees;
- essential monthly spend: fixed costs and variable spending in `essential_categories`;
- emergency fund months: bank balances / essential monthly spend, to two decimals (as core/signals/health.py).
The user's own figures (income, rent, emergency-fund target months) replace the computed ones where given.

History (`changes`): snapshots compared figure by figure; a change of at least `min_amount_change` rupees (or
`min_months_change` months for the fund) is a line such as "Fixed costs up ₹2,400 since September 2026 (rent)",
naming the category that moved most.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final

from core.decision.afford import aa_window
from core.money import format_inr
from core.rules import RuleFileError, load_rule_file
from core.signals.cashflow_forecast import is_emi_stream
from core.signals.context import Stream, UserFinance
from core.signals.insights import insights_rules

ENGINE: Final = "core.signals.profile"
RULES_SOURCE: Final = "config/rules/profile.yaml"
LANGUAGES: Final = ("en", "hi", "mr")
FIGURES: Final = ("income", "fixed_costs", "variable_spending", "emergency_fund_months", "net_worth")
RUPEE: Final = Decimal(1)
CENT: Final = Decimal("0.01")


@dataclass(frozen=True)
class ProfileRules:
    average_months: int
    income_excluded: frozenset[str]
    spend_excluded: frozenset[str]
    fixed_excluded: frozenset[str]
    essential_categories: frozenset[str]
    target_months_default: Decimal
    target_months_min: Decimal
    target_months_max: Decimal
    override_max_amount: Decimal
    keep_months: int
    min_amount_change: Decimal
    min_months_change: Decimal
    figure_labels: dict[str, dict[str, str]]
    months_unit: dict[str, str]
    text: dict[str, dict[str, str]]
    last_verified: str


def _texts(where: str, value: Any) -> dict[str, str]:
    if not isinstance(value, dict) or any(not str(value.get(lang) or "").strip() for lang in LANGUAGES):
        raise RuleFileError(f"profile.yaml: {where} needs text in {list(LANGUAGES)}")
    return {lang: str(value[lang]) for lang in LANGUAGES}


def parse_rules(data: dict[str, Any]) -> ProfileRules:
    base = insights_rules()
    try:
        fund, history = data["emergency_fund"], data["history"]
        rules = ProfileRules(
            average_months=int(data["average_months"]),
            income_excluded=base.income_excluded,
            spend_excluded=base.spend_excluded,
            fixed_excluded=frozenset(str(c) for c in data["fixed_excluded_categories"]),
            essential_categories=frozenset(str(c) for c in data["essential_categories"]),
            target_months_default=Decimal(str(fund["target_months_default"])),
            target_months_min=Decimal(str(fund["target_months_min"])),
            target_months_max=Decimal(str(fund["target_months_max"])),
            override_max_amount=Decimal(str(data["overrides"]["max_amount"])),
            keep_months=int(data["snapshots"]["keep_months"]),
            min_amount_change=Decimal(str(history["min_amount_change"])),
            min_months_change=Decimal(str(history["min_months_change"])),
            figure_labels={key: _texts(f"history.figures.{key}", history["figures"][key]) for key in FIGURES},
            months_unit=_texts("history.months_unit", history["months_unit"]),
            text={kind: _texts(f"history.text.{kind}", history["text"][kind]) for kind in ("up", "down")},
            last_verified=str(data["last_verified"]),
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise RuleFileError(f"profile.yaml: {error!r}") from None
    if rules.average_months < 1 or rules.keep_months < 1:
        raise RuleFileError("profile.yaml: average_months and snapshots.keep_months must be at least 1")
    if not 0 < rules.target_months_min <= rules.target_months_default <= rules.target_months_max:
        raise RuleFileError("profile.yaml: need 0 < target_months_min <= target_months_default <= target_months_max")
    return rules


@lru_cache
def profile_rules() -> ProfileRules:
    return parse_rules(load_rule_file("profile"))


def _rupees(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, rounding=ROUND_HALF_UP).quantize(CENT)


@dataclass(frozen=True)
class FixedLine:
    stream: Stream

    @property
    def category(self) -> str:
        return self.stream.category or "other"

    @property
    def amount(self) -> Decimal:
        return self.stream.amount.quantize(CENT)

    @property
    def label(self) -> str:
        return self.stream.counterparty or self.category.replace("_", " ")


@dataclass(frozen=True)
class ProfileFigures:
    today: date
    window: tuple[date, date]
    months: int
    salary_streams: tuple[Stream, ...]
    average_income: Decimal
    income_transactions: int
    fixed: tuple[FixedLine, ...]
    variable_by_category: dict[str, Decimal]
    variable_counts: dict[str, int]
    liquid: Decimal
    emis: tuple[Stream, ...]
    has_data: bool
    sources: tuple[str, ...]

    @property
    def fixed_by_category(self) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = defaultdict(Decimal)
        for line in self.fixed:
            totals[line.category] += line.amount
        return dict(sorted(totals.items(), key=lambda item: (-item[1], item[0])))

    @property
    def salary_total(self) -> Decimal:
        return sum((s.amount for s in self.salary_streams), Decimal(0)).quantize(CENT)

    @property
    def monthly_emis(self) -> Decimal:
        return sum((s.amount for s in self.emis), Decimal(0)).quantize(CENT)


def compute_figures(finance: UserFinance, today: date, rules: ProfileRules | None = None) -> ProfileFigures:
    config = rules or profile_rules()
    start, end = aa_window(today, config.average_months)
    months = Decimal(config.average_months)
    rows = [t for t in finance.transactions if start <= t.txn_date <= end]
    active = [s for s in finance.streams if s.last_date >= start]
    fixed = tuple(
        FixedLine(s)
        for s in sorted(active, key=lambda s: (-s.amount, s.category or "", str(s.group_id)))
        if s.type == "DEBIT" and (s.category or "") not in config.fixed_excluded | config.spend_excluded
    )
    fixed_groups = {line.stream.group_id for line in fixed}
    credits = [t for t in rows if t.type == "CREDIT" and (t.category or "") not in config.income_excluded]
    variable: dict[str, Decimal] = defaultdict(Decimal)
    counts: dict[str, int] = defaultdict(int)
    for txn in rows:
        category = txn.category or "other"
        if txn.type != "DEBIT" or category in config.spend_excluded:
            continue
        if txn.group_id is not None and txn.group_id in fixed_groups:
            continue
        variable[category] += txn.amount
        counts[category] += 1
    averages = {name: _rupees(total / months) for name, total in variable.items()}
    ordered = dict(sorted(((k, v) for k, v in averages.items() if v > 0), key=lambda item: (-item[1], item[0])))
    sources = sorted(
        {t.evidence.source for t in rows if t.evidence is not None} | {a.evidence.source for a in finance.accounts}
    )
    return ProfileFigures(
        today=today,
        window=(start, end),
        months=config.average_months,
        salary_streams=tuple(
            s for s in active if s.type == "CREDIT" and s.category == "salary" and s.last_date >= start
        ),
        average_income=_rupees(sum((t.amount for t in credits), Decimal(0)) / months),
        income_transactions=len(credits),
        fixed=fixed,
        variable_by_category=ordered,
        variable_counts={name: counts[name] for name in ordered},
        liquid=sum((a.balance for a in finance.accounts), Decimal(0)).quantize(CENT),
        emis=tuple(s for s in active if is_emi_stream(s)),
        has_data=bool(finance.accounts) and bool(finance.transactions),
        sources=tuple(sources),
    )


def essential_spend(fixed: dict[str, Decimal], variable: dict[str, Decimal], essentials: frozenset[str]) -> Decimal:
    return sum(
        (amount for source in (fixed, variable) for name, amount in source.items() if name in essentials),
        Decimal(0),
    ).quantize(CENT)


def emergency_months(liquid: Decimal, essential: Decimal) -> Decimal | None:
    if essential <= 0:
        return None
    return (liquid / essential).quantize(CENT, rounding=ROUND_HALF_UP)


def fund_target(essential: Decimal, target_months: Decimal) -> Decimal:
    return (essential * target_months).quantize(CENT, rounding=ROUND_HALF_UP)


def fund_gap(liquid: Decimal, target: Decimal) -> Decimal:
    return max(target - liquid, Decimal(0)).quantize(CENT)


def free_cash(income: Decimal, fixed_total: Decimal, variable_total: Decimal) -> Decimal:
    return (income - fixed_total - variable_total).quantize(CENT)


# --- history --------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SnapshotFigures:
    """What a snapshot keeps (core/profile/service.py stores it as JSON)."""

    month: date
    taken_at: datetime
    income: Decimal | None
    fixed_by_category: dict[str, Decimal]
    variable_by_category: dict[str, Decimal]
    emergency_fund_months: Decimal | None
    net_worth: Decimal | None

    @property
    def fixed_costs(self) -> Decimal:
        return sum(self.fixed_by_category.values(), Decimal(0)).quantize(CENT)

    @property
    def variable_spending(self) -> Decimal:
        return sum(self.variable_by_category.values(), Decimal(0)).quantize(CENT)

    def figure(self, name: str) -> Decimal | None:
        value: Decimal | None = getattr(self, name)
        return value


@dataclass(frozen=True)
class Change:
    figure: str
    since: date
    until: date
    before: Decimal
    after: Decimal
    category: str | None
    texts: dict[str, str] = field(default_factory=dict)

    @property
    def delta(self) -> Decimal:
        return (self.after - self.before).quantize(CENT)

    @property
    def direction(self) -> str:
        return "up" if self.delta > 0 else "down"


def monthly(snapshots: Sequence[SnapshotFigures]) -> list[SnapshotFigures]:
    """The last snapshot of each month, oldest first."""
    latest: dict[date, SnapshotFigures] = {}
    for snap in sorted(snapshots, key=lambda s: s.taken_at):
        latest[snap.month] = snap
    return [latest[month] for month in sorted(latest)]


def _top_category(before: dict[str, Decimal], after: dict[str, Decimal], rising: bool) -> str | None:
    moves = [
        (after.get(name, Decimal(0)) - before.get(name, Decimal(0)), name) for name in sorted(set(before) | set(after))
    ]
    moves = [(delta, name) for delta, name in moves if delta != 0 and (delta > 0) == rising]
    if not moves:
        return None
    return max(moves, key=lambda item: (abs(item[0]), item[1]))[1]


MonthText = Callable[[date, str], str]
CategoryText = Callable[[str, str], str]


def compare(
    earlier: SnapshotFigures,
    later: SnapshotFigures,
    month_text: MonthText,
    category_text: CategoryText,
    rules: ProfileRules | None = None,
) -> list[Change]:
    """Lines for each figure that moved enough from `earlier` to `later`."""
    config = rules or profile_rules()
    changes = []
    for name in FIGURES:
        before, after = earlier.figure(name), later.figure(name)
        if before is None or after is None:
            continue
        delta = after - before
        threshold = config.min_months_change if name == "emergency_fund_months" else config.min_amount_change
        if delta == 0 or abs(delta) < threshold:
            continue
        category = None
        if name in ("fixed_costs", "variable_spending"):
            attr = "fixed_by_category" if name == "fixed_costs" else "variable_by_category"
            category = _top_category(getattr(earlier, attr), getattr(later, attr), delta > 0)
        change = Change(name, earlier.month, later.month, before, after, category)
        kind = change.direction
        texts = {}
        for language in LANGUAGES:
            amount = (
                f"{abs(delta).quantize(CENT)} {config.months_unit[language]}"
                if name == "emergency_fund_months"
                else format_inr(abs(delta))
            )
            why = f" ({category_text(category, language)})" if category else ""
            texts[language] = config.text[kind][language].format(
                figure=config.figure_labels[name][language],
                amount=amount,
                month=month_text(earlier.month, language),
                why=why,
            )
        changes.append(Change(name, earlier.month, later.month, before, after, category, texts))
    return changes


def history_changes(
    snapshots: Sequence[SnapshotFigures],
    month_text: MonthText,
    category_text: CategoryText,
    rules: ProfileRules | None = None,
) -> tuple[list[Change], list[Change]]:
    """(month by month, since the first month): month by month compares each month's last snapshot with the month
    before; `since` compares the latest with the earliest."""
    months = monthly(snapshots)
    steps = [
        change
        for earlier, later in itertools.pairwise(months)
        for change in compare(earlier, later, month_text, category_text, rules)
    ]
    since = compare(months[0], months[-1], month_text, category_text, rules) if len(months) >= 2 else []
    return steps, since
