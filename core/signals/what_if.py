"""Cash-flow what-ifs (M12): "what if my salary is late by N days, or I skip a bill?", ported from v1's forecast.ts.

1. The projection is the EMI predictor's (core/signals/cashflow_forecast.py) for the account the salary lands in,
   over `horizon_days` (30): its latest balance, minus the usual daily spend, plus recurring credits and minus
   recurring debits and EMIs on their usual days. The scenario moves the next salary by `salary_delay_days`
   (0-20) and leaves out the recurring debits the user skips.
2. A shortfall is the balance falling below `min_balance`; its size is the deepest point.
3. Fixes, each priced deterministically (config/rules/forecast.yaml):
   - shift_emi: ask the lender to move an EMI due before payday to just after it; the lender's fee if Saathi knows
     it, else the cost is unknown ("ask your lender");
   - card_minimum: pay the card's minimum due now and the rest after payday; cost = one month's card interest on
     what is carried;
   - defer_bill: move a flexible bill (SIP, utilities, subscriptions, insurance, a transfer to yourself) to after
     payday; free;
   - use_savings: move money from your other accounts, keeping `savings_buffer` there; free;
   - bridge_loan: the cheapest eligible loan for the shortfall from the lender catalogue (core/decision/loans.py),
     priced at its highest published rate and fee, over a short tenure.
4. The cheapest plan is the cheapest set of fixes that keeps the balance at or above `min_balance` every day, found
   by re-running the projection for every subset (a bridge loan is a plan on its own). Plans with a fix of unknown
   cost come after every fully priced plan. The cheapest plan without a new loan is found the same way.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from functools import lru_cache
from itertools import combinations
from typing import Any, Final

from core.decision.loans import LenderQuote
from core.money import format_day, format_inr
from core.rules import load_rule_file
from core.signals.cashflow_forecast import expected_dates, is_emi_stream, median_daily_spend
from core.signals.context import AccountView, Stream, UserFinance

ENGINE: Final = "core.signals.what_if"
RULES_SOURCE: Final = "config/rules/forecast.yaml"
LOAN_FIX: Final = "bridge_loan"
RUPEE: Final = Decimal(1)


class WhatIfError(ValueError):
    pass


@dataclass(frozen=True)
class DueDateFee:
    pattern: re.Pattern[str]
    fee: Decimal
    url: str
    last_verified: str


@dataclass(frozen=True)
class ForecastRules:
    horizon_days: int
    max_salary_delay_days: int
    min_balance: Decimal
    discretionary_window_days: int
    flexible_categories: frozenset[str]
    days_after_salary: int
    card_minimum_share: Decimal
    card_monthly_interest: Decimal
    savings_buffer: Decimal
    due_date_fees: tuple[DueDateFee, ...]
    bridge_category: str
    bridge_tenure_months: int
    max_fixes_searched: int
    last_verified: str


@lru_cache
def forecast_rules() -> ForecastRules:
    data = load_rule_file("forecast")
    fees = tuple(
        DueDateFee(
            re.compile(str(item["counterparty_pattern"]), re.IGNORECASE),
            Decimal(str(item["fee"])),
            str(item["url"]),
            str(item["last_verified"]),
        )
        for item in data.get("due_date_change_fees") or []
    )
    return ForecastRules(
        horizon_days=int(data["horizon_days"]),
        max_salary_delay_days=int(data["max_salary_delay_days"]),
        min_balance=Decimal(str(data["min_balance"])),
        discretionary_window_days=int(data["discretionary_window_days"]),
        flexible_categories=frozenset(data["flexible_categories"]),
        days_after_salary=int(data["days_after_salary"]),
        card_minimum_share=Decimal(str(data["card"]["minimum_due_share"])),
        card_monthly_interest=Decimal(str(data["card"]["monthly_interest"])),
        savings_buffer=Decimal(str(data["savings_buffer"])),
        due_date_fees=fees,
        bridge_category=str(data["bridge_loan"]["category"]),
        bridge_tenure_months=int(data["bridge_loan"]["tenure_months"]),
        max_fixes_searched=int(data["max_fixes_searched"]),
        last_verified=str(data["last_verified"]),
    )


def stream_id(stream: Stream) -> str:
    return str(stream.group_id)


def stream_label(stream: Stream) -> str:
    return stream.counterparty or stream.category or stream.mode


def stream_kind(stream: Stream) -> str:
    if stream.type == "CREDIT":
        return "salary" if stream.category == "salary" else "credit"
    if is_emi_stream(stream):
        return "emi"
    return "card" if stream.category == "credit_card" else "bill"


@dataclass(frozen=True)
class Item:
    """One expected money movement in the projection (signed: credits positive)."""

    id: str
    day: date
    amount: Decimal
    label: str
    kind: str
    stream: Stream | None = None


@dataclass(frozen=True)
class Day:
    day: date
    balance: Decimal  # at the end of the day
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Shortfall:
    first_day: date | None
    first_amount: Decimal
    lowest_day: date
    lowest_balance: Decimal
    amount: Decimal  # min_balance minus the lowest balance, or 0


@dataclass(frozen=True)
class Fix:
    id: str
    kind: str
    title: str
    detail: str
    cost: Decimal | None  # None: unknown (ask the lender)
    relief: Decimal
    removes: frozenset[str] = frozenset()
    adds: tuple[Item, ...] = ()
    stream: Stream | None = None
    quote: LenderQuote | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Plan:
    fixes: tuple[Fix, ...]
    cost: Decimal  # of the fixes whose cost is known
    cost_known: bool
    lowest_balance: Decimal

    @property
    def fix_ids(self) -> tuple[str, ...]:
        return tuple(fix.id for fix in self.fixes)

    @property
    def uses_loan(self) -> bool:
        return any(fix.kind == LOAN_FIX for fix in self.fixes)


@dataclass(frozen=True)
class Unavailable:
    kind: str
    reason: str


@dataclass(frozen=True)
class WhatIfResult:
    account: AccountView
    account_label: str
    start: date
    end: date
    salary_delay_days: int
    skipped: tuple[Stream, ...]
    recurring: tuple[Stream, ...]
    salary: Stream | None
    usual_payday: date | None
    payday: date | None
    daily_spend: Decimal
    opening_balance: Decimal
    days: tuple[Day, ...]
    shortfall: Shortfall
    baseline: Shortfall
    fixes: tuple[Fix, ...]
    unavailable: tuple[Unavailable, ...]
    cheapest: Plan | None
    cheapest_without_loan: Plan | None
    other_accounts: tuple[AccountView, ...]
    spare_savings: Decimal


BridgeQuote = Callable[[Decimal], tuple[LenderQuote | None, str | None]]


def _ceil_rupee(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, rounding=ROUND_CEILING)


def _round_rupee(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, rounding=ROUND_HALF_UP)


def projection_account(finance: UserFinance) -> AccountView | None:
    """The account the salary lands in; else the one with the most recurring debits."""
    salary = next((s for s in finance.streams if s.type == "CREDIT" and s.category == "salary"), None)
    if salary is not None:
        return finance.account(salary.account_id)
    counts = {
        a.id: sum(1 for s in finance.streams if s.account_id == a.id and s.type == "DEBIT") for a in finance.accounts
    }
    busiest = max(finance.accounts, key=lambda a: (counts[a.id], a.balance), default=None)
    return busiest if busiest is not None and counts[busiest.id] > 0 else None


def simulate(opening: Decimal, start: date, horizon: int, items: Iterable[Item], daily: Decimal) -> tuple[Day, ...]:
    by_day: dict[date, list[Item]] = {}
    for item in items:
        by_day.setdefault(item.day, []).append(item)
    balance, days = opening, []
    for offset in range(horizon):
        day = start + timedelta(days=offset)
        todays = sorted(by_day.get(day, []), key=lambda i: (i.amount < 0, i.id))
        balance += sum((item.amount for item in todays), Decimal(0)) - daily
        days.append(Day(day, balance, tuple(todays)))
    return tuple(days)


def shortfall_of(days: Sequence[Day], min_balance: Decimal) -> Shortfall:
    lowest = min(days, key=lambda d: (d.balance, d.day))
    first = next((d for d in days if d.balance < min_balance), None)
    return Shortfall(
        first_day=first.day if first else None,
        first_amount=min_balance - first.balance if first else Decimal(0),
        lowest_day=lowest.day,
        lowest_balance=lowest.balance,
        amount=max(min_balance - lowest.balance, Decimal(0)),
    )


def _salary_dates(salary: Stream, start: date, end: date) -> list[date]:
    return expected_dates(salary, start, end, delay_days=0)


def schedule(
    finance: UserFinance,
    account: AccountView,
    start: date,
    end: date,
    *,
    salary_delay_days: int,
    skip: frozenset[str],
    lookahead_days: int,
) -> tuple[list[Item], Stream | None, date | None, date | None]:
    """The scenario's recurring items, the salary stream and its usual and (delayed) next date."""
    streams = [s for s in finance.streams if s.account_id == account.id]
    salary = next((s for s in streams if s.type == "CREDIT" and s.category == "salary"), None)
    items: list[Item] = []
    usual = payday = None
    if salary is not None:
        dates = _salary_dates(salary, start, end + timedelta(days=lookahead_days))
        if dates:
            usual = dates[0]
            payday = usual + timedelta(days=salary_delay_days)
            dates = [payday, *dates[1:]]
        for when in dates:
            if start <= when <= end:
                items.append(
                    Item(
                        f"{stream_id(salary)}:{when.isoformat()}",
                        when,
                        salary.amount,
                        stream_label(salary),
                        "salary",
                        salary,
                    )
                )
    for stream in streams:
        if stream is salary or stream_id(stream) in skip:
            continue
        sign = Decimal(1) if stream.type == "CREDIT" else Decimal(-1)
        for when in expected_dates(stream, start, end, delay_days=0):
            items.append(
                Item(
                    f"{stream_id(stream)}:{when.isoformat()}",
                    when,
                    sign * stream.amount,
                    stream_label(stream),
                    stream_kind(stream),
                    stream,
                )
            )
    return items, salary, usual, payday


def _due_date_fee(stream: Stream, rules: ForecastRules) -> DueDateFee | None:
    label = stream.counterparty or ""
    return next((fee for fee in rules.due_date_fees if fee.pattern.search(label)), None)


def candidate_fixes(
    items: Sequence[Item],
    shortfall: Shortfall,
    days: Sequence[Day],
    payday: date | None,
    start: date,
    spare_savings: Decimal,
    rules: ForecastRules,
    bridge: BridgeQuote | None,
) -> tuple[list[Fix], list[Unavailable]]:
    fixes: list[Fix] = []
    unavailable: list[Unavailable] = []
    if shortfall.amount <= 0:
        return fixes, unavailable
    last_short = max(d.day for d in days if d.balance < rules.min_balance)
    after = payday + timedelta(days=rules.days_after_salary) if payday else None
    for item in items:
        stream = item.stream
        if stream is None or item.amount >= 0 or item.day > last_short:
            continue
        if payday is None or after is None or item.day >= payday:
            continue
        amount = -item.amount
        moved_to = format_day(after)
        if item.kind == "emi":
            fee = _due_date_fee(stream, rules)
            fixes.append(
                Fix(
                    id=f"shift_emi:{item.id}",
                    kind="shift_emi",
                    title=f"Move the {format_inr(amount)} EMI to after payday",
                    detail=(
                        f"Ask {item.label} to move the EMI due on {format_day(item.day)} to {moved_to}."
                        + (f" Their fee is {format_inr(fee.fee)}." if fee else " Ask them about any fee first.")
                    ),
                    cost=fee.fee if fee else None,
                    relief=amount,
                    removes=frozenset({item.id}),
                    adds=(replace(item, id=f"{item.id}:moved", day=after),),
                    stream=stream,
                    data={
                        "due_date": item.day.isoformat(),
                        "moved_to": after.isoformat(),
                        "lender": item.label,
                        "fee_known": fee is not None,
                        "fee_url": fee.url if fee else None,
                    },
                )
            )
        elif item.kind == "card":
            minimum = _ceil_rupee(amount * rules.card_minimum_share)
            carried = amount - minimum
            fixes.append(
                Fix(
                    id=f"card_minimum:{item.id}",
                    kind="card_minimum",
                    title=f"Pay the card's minimum due ({format_inr(minimum)}) now and the rest after payday",
                    detail=(
                        f"Carries {format_inr(carried)} for about a month at about "
                        f"{(rules.card_monthly_interest * 100).normalize()}% a month. It avoids a late fee, but it is "
                        "expensive credit."
                    ),
                    cost=_round_rupee(carried * rules.card_monthly_interest),
                    relief=carried,
                    removes=frozenset({item.id}),
                    adds=(
                        replace(item, id=f"{item.id}:minimum", amount=-minimum),
                        replace(item, id=f"{item.id}:rest", day=after, amount=-carried),
                    ),
                    stream=stream,
                    data={
                        "due_date": item.day.isoformat(),
                        "bill": str(amount),
                        "minimum_due": str(minimum),
                        "carried": str(carried),
                        "pay_rest_on": after.isoformat(),
                    },
                )
            )
        elif (stream.category or "") in rules.flexible_categories:
            fixes.append(
                Fix(
                    id=f"defer_bill:{item.id}",
                    kind="defer_bill",
                    title=f"Move {item.label} ({format_inr(amount)}) to after payday",
                    detail=f"Pay the {format_inr(amount)} due on {format_day(item.day)} on {moved_to} instead.",
                    cost=Decimal(0),
                    relief=amount,
                    removes=frozenset({item.id}),
                    adds=(replace(item, id=f"{item.id}:moved", day=after),),
                    stream=stream,
                    data={"due_date": item.day.isoformat(), "moved_to": after.isoformat(), "category": stream.category},
                )
            )
    if payday is None:
        unavailable.append(
            Unavailable("shift_emi", "No salary is seen in this account, so there is no payday to move to.")
        )
    if spare_savings > 0:
        use = min(spare_savings, shortfall.amount)
        fixes.append(
            Fix(
                id="use_savings",
                kind="use_savings",
                title=f"Move {format_inr(use)} from your other accounts",
                detail=f"Keeps {format_inr(rules.savings_buffer)} in them for emergencies.",
                cost=Decimal(0),
                relief=use,
                adds=(Item("use_savings", start, use, "Moved from your other accounts", "fix"),),
                data={"amount": str(use), "spare_savings": str(spare_savings), "buffer": str(rules.savings_buffer)},
            )
        )
    else:
        unavailable.append(
            Unavailable(
                "use_savings",
                f"Your other accounts hold no more than the {format_inr(rules.savings_buffer)} kept aside.",
            )
        )
    if bridge is not None:
        amount = _ceil_rupee(shortfall.amount).quantize(Decimal("0.01"))
        quote, reason = bridge(amount)
        if quote is None:
            unavailable.append(Unavailable(LOAN_FIX, reason or "No lender in the catalogue lends this amount."))
        else:
            cost = quote.total_cost_max
            fixes.append(
                Fix(
                    id=LOAN_FIX,
                    kind=LOAN_FIX,
                    title=f"Borrow the {format_inr(amount)} shortfall from {quote.lender_name}",
                    detail=(
                        f"{quote.product}, {quote.tenure_months} months. At its highest published rate the EMI is "
                        f"{format_inr(quote.emi_max or quote.emi_min)}. Borrowing is the last resort."
                    ),
                    cost=cost,
                    relief=amount,
                    adds=(Item(LOAN_FIX, start, amount, f"Loan from {quote.lender_name}", "fix"),),
                    quote=quote,
                    data={"amount": str(amount), "lender_id": quote.lender_id, "url": quote.url},
                )
            )
    fixes.sort(key=lambda f: (f.cost is None, f.cost or Decimal(0), -f.relief, f.id))
    return fixes, unavailable


def apply(items: Sequence[Item], fixes: Iterable[Fix]) -> list[Item]:
    chosen = list(fixes)
    removed = frozenset().union(*(fix.removes for fix in chosen)) if chosen else frozenset()
    return [item for item in items if item.id not in removed] + [added for fix in chosen for added in fix.adds]


def cheapest_plan(
    items: Sequence[Item],
    fixes: Sequence[Fix],
    *,
    opening: Decimal,
    start: date,
    horizon: int,
    daily: Decimal,
    rules: ForecastRules,
    allow_loan: bool,
) -> Plan | None:
    candidates = [f for f in fixes if allow_loan or f.kind != LOAN_FIX][: rules.max_fixes_searched]
    best: tuple[tuple[Any, ...], Plan] | None = None
    for size in range(1, len(candidates) + 1):
        for chosen in combinations(candidates, size):
            if size > 1 and any(f.kind == LOAN_FIX for f in chosen):
                continue
            days = simulate(opening, start, horizon, apply(items, chosen), daily)
            lowest = min(d.balance for d in days)
            if lowest < rules.min_balance:
                continue
            known = all(f.cost is not None for f in chosen)
            cost = sum((f.cost or Decimal(0) for f in chosen), Decimal(0))
            key = (not known, cost, size, tuple(f.id for f in chosen))
            if best is None or key < best[0]:
                best = (key, Plan(tuple(chosen), cost, known, lowest))
    return best[1] if best else None


def what_if(
    finance: UserFinance,
    today: date,
    *,
    salary_delay_days: int = 0,
    skip: Iterable[str] = (),
    bridge: BridgeQuote | None = None,
    rules: ForecastRules | None = None,
) -> WhatIfResult | None:
    """The scenario's projection, shortfall and fixes; None when no account has recurring flows to project or the
    balance is too old to project from."""
    config = rules or forecast_rules()
    if not 0 <= salary_delay_days <= config.max_salary_delay_days:
        raise WhatIfError(f"salary_delay_days must be between 0 and {config.max_salary_delay_days}.")
    skip_ids = frozenset(skip)
    debit_ids = {stream_id(s) for s in finance.streams if s.type == "DEBIT"}
    if unknown := sorted(skip_ids - debit_ids):
        raise WhatIfError(f"Unknown recurring payment id(s): {', '.join(unknown)}.")
    account = projection_account(finance)
    if account is None:
        return None
    start = account.as_of + timedelta(days=1)
    end = start + timedelta(days=config.horizon_days - 1)
    if today > end:
        return None
    daily = median_daily_spend(finance, account.id, account.as_of, config.discretionary_window_days)
    lookahead = config.max_salary_delay_days + 31

    def project(delay: int, skipped: frozenset[str]) -> tuple[list[Item], Stream | None, date | None, date | None]:
        return schedule(finance, account, start, end, salary_delay_days=delay, skip=skipped, lookahead_days=lookahead)

    base_items, _, _, _ = project(0, frozenset())
    baseline = shortfall_of(
        simulate(account.balance, start, config.horizon_days, base_items, daily), config.min_balance
    )
    items, salary, usual, payday = project(salary_delay_days, skip_ids)
    days = simulate(account.balance, start, config.horizon_days, items, daily)
    shortfall = shortfall_of(days, config.min_balance)
    others = tuple(sorted((a for a in finance.accounts if a.id != account.id), key=lambda a: -a.balance))
    spare = max(sum((a.balance for a in others), Decimal(0)) - config.savings_buffer, Decimal(0))
    fixes, unavailable = candidate_fixes(items, shortfall, days, payday, start, spare, config, bridge)
    plan_args: dict[str, Any] = {
        "opening": account.balance,
        "start": start,
        "horizon": config.horizon_days,
        "daily": daily,
        "rules": config,
    }
    cheapest = cheapest_plan(items, fixes, allow_loan=True, **plan_args) if fixes else None
    no_loan = cheapest_plan(items, fixes, allow_loan=False, **plan_args) if fixes else None
    return WhatIfResult(
        account=account,
        account_label=finance.account_label(account.id),
        start=start,
        end=end,
        salary_delay_days=salary_delay_days,
        skipped=tuple(s for s in finance.streams if stream_id(s) in skip_ids),
        recurring=tuple(s for s in finance.streams if s.account_id == account.id),
        salary=salary,
        usual_payday=usual,
        payday=payday,
        daily_spend=daily,
        opening_balance=account.balance,
        days=days,
        shortfall=shortfall,
        baseline=baseline,
        fixes=tuple(fixes),
        unavailable=tuple(unavailable),
        cheapest=cheapest,
        cheapest_without_loan=no_loan,
        other_accounts=others,
        spare_savings=spare,
    )
