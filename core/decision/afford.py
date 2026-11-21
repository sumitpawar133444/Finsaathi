"""'Can I afford it?' (M11): deterministic scenarios for a purchase, ported from v1's assessAffordability
(services/api/src/afford.ts) and checkAffordability (decision.ts). No LLM; thresholds in
config/rules/affordability.yaml.

Money in: monthly income, monthly spending (without EMIs), existing EMIs and liquid savings.
- free_cash = income - spending - existing EMIs
- buffer = safety_buffer_months x spending (kept untouched); spare = max(savings - buffer, 0)
- max_new_emi = max(floor(free_cash x max_new_emi_share_of_free_cash), 0)
- a loan EMI passes when EMI <= max_new_emi and (existing EMIs + EMI) / income <= max_total_emi_to_income
Scenarios:
- cash: comfortable if price <= spare; high stress if it needs the buffer; not possible beyond savings
- wait: save round(free_cash x savings_share_for_wait) a month for ceil((price - spare) / that) months; beyond
  wait_long_months it is not possible (wait_too_long) and the month count is left out, only the limit is reported
- loans (core/decision/loans.py compare, the best-ranked eligible lender): vehicles at 20%, 10% and 0% down, homes at
  the RBI minimum down payment (LTV bands), anything else a personal loan. Judged at the worst-case (highest
  published) rate: not possible if the down payment exceeds spare, high stress if it fails the check, comfortable at
  or under comfortable_emi_to_income, else manageable.
Recommendation (as v1): cash when comfortable; else a wait of up to wait_max_months; else the cheapest comfortable,
then manageable, loan; else a wait of up to wait_long_months; else nothing. Verdict: yes (cash), yes_with_plan (a
loan or a short wait), not_now.
Goal impact: when the plan's monthly commitment leaves less free cash than a goal's contribution, the goal gets what
is left during the commitment and full contributions after it; the delay is the difference in months to finish, so it
is never more than the commitment's months. Only a recommended plan (never a not-possible one) has a goal impact.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final, Literal

from core.decision.goals import add_months, remaining_of
from core.decision.loans import LenderQuote, best_eligible, compare
from core.loans.catalogue import CATEGORIES, Catalogue, Category, load_catalogue
from core.rules import RuleFileError, load_rule_file
from core.signals.cashflow_forecast import is_emi_stream
from core.signals.context import Evidence, UserFinance

ENGINE: Final = "core.decision.afford"
RULES_SOURCE: Final = "config/rules/affordability.yaml"
RATIO_STEP: Final = Decimal("0.001")
RUPEE: Final = Decimal(1)
TOP_QUOTES: Final = 3

Status = Literal["comfortable", "manageable", "high_stress", "not_possible"]
Verdict = Literal["yes", "yes_with_plan", "not_now"]
Kind = Literal["cash", "wait", "loan"]
_DEVANAGARI: Final = re.compile(r"[\u0900-\u097F]")


def _rupees(value: Decimal) -> Decimal:
    return value.quantize(RUPEE, rounding=ROUND_HALF_UP)


def _ceil(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


# --- rules ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class LtvBand:
    up_to_inr: Decimal | None
    max_ltv: Decimal


@dataclass(frozen=True)
class CategoryWords:
    latin: tuple[re.Pattern[str], ...]
    devanagari: tuple[str, ...]

    def hit(self, text: str) -> bool:
        return any(p.search(text) for p in self.latin) or any(term in text for term in self.devanagari)


@dataclass(frozen=True)
class AffordRules:
    max_total_emi_to_income: Decimal
    max_new_emi_share_of_free_cash: Decimal
    comfortable_emi_to_income: Decimal
    savings_share_for_wait: Decimal
    wait_max_months: int
    wait_long_months: int
    safety_buffer_months: int
    down_payment_shares: dict[str, tuple[Decimal, ...]]
    home_ltv_bands: tuple[LtvBand, ...]
    aa_window_months: int
    income_excluded_categories: frozenset[str]
    spend_excluded_categories: frozenset[str]
    category_words: dict[Category, CategoryWords]
    last_verified: date


def _normal(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _words(name: str, lists: Any) -> CategoryWords:
    if not isinstance(lists, dict) or not lists:
        raise RuleFileError(f"affordability.yaml: category_words.{name} must map languages to word lists")
    latin, devanagari = [], []
    for words in lists.values():
        for raw in words or []:
            word = _normal(str(raw)).strip()
            if _DEVANAGARI.search(word):
                devanagari.append(word)
            else:
                parts = [re.escape(part) for part in word.split()]
                latin.append(re.compile(r"(?<!\w)" + r"[\s-]+".join(parts) + r"(?!\w)", re.IGNORECASE))
    return CategoryWords(tuple(latin), tuple(devanagari))


def parse_rules(data: dict[str, Any]) -> AffordRules:
    try:
        bands = tuple(
            LtvBand(
                None if band.get("up_to_inr") is None else Decimal(str(band["up_to_inr"])),
                Decimal(str(band["max_ltv"])),
            )
            for band in data["home_ltv_bands"]
        )
        words = data["category_words"]
        rules = AffordRules(
            max_total_emi_to_income=Decimal(str(data["max_total_emi_to_income"])),
            max_new_emi_share_of_free_cash=Decimal(str(data["max_new_emi_share_of_free_cash"])),
            comfortable_emi_to_income=Decimal(str(data["comfortable_emi_to_income"])),
            savings_share_for_wait=Decimal(str(data["savings_share_for_wait"])),
            wait_max_months=int(data["wait_max_months"]),
            wait_long_months=int(data["wait_long_months"]),
            safety_buffer_months=int(data["safety_buffer_months"]),
            down_payment_shares={
                str(key): tuple(Decimal(str(share)) for share in shares)
                for key, shares in data["down_payment_shares"].items()
            },
            home_ltv_bands=bands,
            aa_window_months=int(data["aa_window_months"]),
            income_excluded_categories=frozenset(str(c) for c in data["income_excluded_categories"]),
            spend_excluded_categories=frozenset(str(c) for c in data["spend_excluded_categories"]),
            category_words={name: _words(name, words[name]) for name in CATEGORIES if name in words},
            last_verified=date.fromisoformat(str(data["last_verified"])),
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        raise RuleFileError(f"affordability.yaml: {error!r}") from None
    shares = [s for values in rules.down_payment_shares.values() for s in values]
    ratios = (rules.max_total_emi_to_income, rules.max_new_emi_share_of_free_cash, rules.comfortable_emi_to_income)
    if not all(0 < r <= 1 for r in (*ratios, rules.savings_share_for_wait)) or not all(0 <= s < 1 for s in shares):
        raise RuleFileError("affordability.yaml: ratios must be in (0, 1] and down-payment shares in [0, 1)")
    if not 0 < rules.wait_max_months <= rules.wait_long_months or rules.safety_buffer_months < 0:
        raise RuleFileError("affordability.yaml: need 0 < wait_max_months <= wait_long_months, buffer >= 0")
    if not bands or bands[-1].up_to_inr is not None or any(b.up_to_inr is None for b in bands[:-1]):
        raise RuleFileError("affordability.yaml: home_ltv_bands need bounded bands and one open-ended last band")
    if not all(0 < band.max_ltv <= 1 for band in bands) or rules.aa_window_months < 1:
        raise RuleFileError("affordability.yaml: max_ltv must be in (0, 1] and aa_window_months at least 1")
    if "personal" in rules.category_words:
        raise RuleFileError("affordability.yaml: personal is the fallback category and takes no words")
    return rules


@lru_cache
def afford_rules() -> AffordRules:
    return parse_rules(load_rule_file("affordability"))


def category_of(item: str, rules: AffordRules | None = None) -> Category:
    """The loan a purchase needs, from its words; personal when nothing matches."""
    text = _normal(item)
    for name, words in (rules or afford_rules()).category_words.items():
        if words.hit(text):
            return name
    return "personal"


# --- inputs ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Money:
    monthly_income: Decimal
    monthly_expenses: Decimal
    existing_emis: Decimal
    savings: Decimal


@dataclass(frozen=True)
class Figure:
    """One input read from Account Aggregator data, with the evidence of the rows it came from."""

    value: Decimal
    source: str
    source_ref: str
    observed_at: datetime


@dataclass(frozen=True)
class AccountFigures:
    monthly_income: Figure
    monthly_expenses: Figure
    existing_emis: Figure
    savings: Figure
    window: tuple[date, date]


def aa_window(today: date, months: int) -> tuple[date, date]:
    """The last `months` whole calendar months before today's month."""
    first = today.replace(day=1)
    return add_months(first, -months), first - timedelta(days=1)


def _evidence(found: Sequence[Evidence], fallback: datetime) -> tuple[str, datetime]:
    sources = sorted({e.source for e in found})
    return ", ".join(sources) or "account_aggregator", max((e.observed_at for e in found), default=fallback)


def figures_from_accounts(finance: UserFinance, today: date, rules: AffordRules | None = None) -> AccountFigures | None:
    """Income, spending, EMIs and savings from consented account data; None without accounts or transactions in the
    window. Averages divide by the whole months in the window."""
    config = rules or afford_rules()
    if not finance.accounts:
        return None
    start, end = aa_window(today, config.aa_window_months)
    rows = [t for t in finance.transactions if start <= t.txn_date <= end]
    if not rows:
        return None
    months = Decimal(config.aa_window_months)
    emi_streams = [s for s in finance.streams if is_emi_stream(s) and s.last_date >= start]
    emi_groups = {s.group_id for s in emi_streams}
    credits = [t for t in rows if t.type == "CREDIT" and (t.category or "") not in config.income_excluded_categories]
    debits = [
        t
        for t in rows
        if t.type == "DEBIT"
        and (t.category or "") not in config.spend_excluded_categories
        and (t.group_id is None or t.group_id not in emi_groups)
    ]
    masked = ", ".join(sorted(a.masked_number for a in finance.accounts))
    span = f"{start.isoformat()}..{end.isoformat()}"
    newest = max(a.evidence.observed_at for a in finance.accounts)

    def average(key: str, chosen: list[Any], what: str) -> Figure:
        source, observed = _evidence([t.evidence for t in chosen if t.evidence is not None], newest)
        total = sum((t.amount for t in chosen), Decimal(0))
        ref = f"{ENGINE}:{key}, {what}: {len(chosen)} transactions over {span} / {months} months, accounts {masked}"
        return Figure(_rupees(total / months), source, ref, observed)

    emi_source, emi_observed = _evidence([s.evidence for s in emi_streams], newest)
    balance_source, balance_observed = _evidence([a.evidence for a in finance.accounts], newest)
    return AccountFigures(
        monthly_income=average("monthly_income", credits, "average monthly credits (not transfers or refunds)"),
        monthly_expenses=average(
            "monthly_expenses", debits, "average monthly debits (not EMIs, investments, transfers)"
        ),
        existing_emis=Figure(
            sum((s.amount for s in emi_streams), Decimal(0)),
            emi_source,
            f"{ENGINE}:existing_emis, {len(emi_streams)} recurring EMI debits seen since {start.isoformat()}",
            emi_observed,
        ),
        savings=Figure(
            sum((a.balance for a in finance.accounts), Decimal(0)),
            balance_source,
            f"{ENGINE}:savings, latest balances of accounts {masked}",
            balance_observed,
        ),
        window=(start, end),
    )


# --- maths ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Context:
    free_cash: Decimal
    buffer: Decimal
    spare: Decimal
    max_new_emi: Decimal
    monthly_saving: Decimal


def context_of(money: Money, rules: AffordRules) -> Context:
    free_cash = money.monthly_income - money.monthly_expenses - money.existing_emis
    buffer = money.monthly_expenses * rules.safety_buffer_months
    max_new_emi = (free_cash * rules.max_new_emi_share_of_free_cash).to_integral_value(rounding=ROUND_FLOOR)
    return Context(
        free_cash=free_cash,
        buffer=buffer,
        spare=max(money.savings - buffer, Decimal(0)),
        max_new_emi=max(max_new_emi, Decimal(0)),
        monthly_saving=max(_rupees(free_cash * rules.savings_share_for_wait), Decimal(0)),
    )


def emi_to_income(money: Money, new_emi: Decimal) -> Decimal:
    if money.monthly_income <= 0:
        return Decimal(1)
    return ((money.existing_emis + new_emi) / money.monthly_income).quantize(RATIO_STEP, rounding=ROUND_HALF_UP)


def emi_fits(money: Money, context: Context, new_emi: Decimal, rules: AffordRules) -> bool:
    return new_emi <= context.max_new_emi and emi_to_income(money, new_emi) <= rules.max_total_emi_to_income


def min_home_down_payment(price: Decimal, bands: Sequence[LtvBand]) -> Decimal:
    """Price minus the largest loan whose own band allows it (LTV caps depend on the loan amount)."""
    largest, lower = Decimal(0), Decimal(0)
    for band in bands:
        loan = price * band.max_ltv
        if band.up_to_inr is not None:
            loan = min(loan, band.up_to_inr)
        if loan > lower or lower == 0:
            largest = max(largest, loan)
        lower = band.up_to_inr or lower
    return max(_rupees(price - largest), Decimal(0))


@dataclass(frozen=True)
class Scenario:
    id: str
    kind: Kind
    status: Status
    # Paid from savings: the price (cash), the down payment (loan), the spare savings used at the end (wait).
    upfront: Decimal
    savings_after: Decimal
    down_payment: Decimal | None = None
    principal: Decimal | None = None
    tenure_months: int | None = None
    emi_min: Decimal | None = None
    emi_max: Decimal | None = None
    total_cost_min: Decimal | None = None
    total_cost_max: Decimal | None = None
    emi_to_income: Decimal | None = None
    wait_months: int | None = None
    monthly_saving: Decimal | None = None
    # With wait_too_long: the longest wait planned for (wait_long_months); the actual months are left out.
    wait_limit_months: int | None = None
    quote: LenderQuote | None = None
    quotes: tuple[LenderQuote, ...] = ()
    # Why it is not comfortable: needs_buffer, short_of_savings, down_payment_above_spare, fails_emi_check,
    # no_lender, no_free_cash, long_wait, wait_too_long.
    reason: str | None = None

    @property
    def monthly_commitment(self) -> Decimal:
        """What the plan takes from free cash each month: the worst-case EMI, or the monthly saving."""
        if self.kind == "loan":
            return self.emi_max if self.emi_max is not None else (self.emi_min or Decimal(0))
        if self.kind == "wait":
            return self.monthly_saving or Decimal(0)
        return Decimal(0)

    @property
    def commitment_months(self) -> int:
        if self.kind == "loan":
            return self.tenure_months or 0
        if self.kind == "wait":
            return self.wait_months or 0
        return 0


def cash_scenario(price: Decimal, money: Money, context: Context) -> Scenario:
    status: Status
    reason: str | None
    if price <= context.spare:
        status, reason = "comfortable", None
    elif price <= money.savings:
        status, reason = "high_stress", "needs_buffer"
    else:
        status, reason = "not_possible", "short_of_savings"
    return Scenario("cash", "cash", status, price, money.savings - price, reason=reason)


def wait_scenario(price: Decimal, money: Money, context: Context, rules: AffordRules) -> Scenario | None:
    needed = price - context.spare
    if needed <= 0:
        return None
    saving = context.monthly_saving
    after = money.savings - context.spare
    if saving <= 0:
        return Scenario(
            "wait", "wait", "not_possible", context.spare, after, monthly_saving=saving, reason="no_free_cash"
        )
    months = _ceil(needed / saving)
    if months > rules.wait_long_months:
        return Scenario(
            "wait",
            "wait",
            "not_possible",
            context.spare,
            after,
            monthly_saving=saving,
            wait_limit_months=rules.wait_long_months,
            reason="wait_too_long",
        )
    status: Status = "comfortable" if months <= rules.wait_max_months else "manageable"
    reason = None if status == "comfortable" else "long_wait"
    return Scenario(
        "wait", "wait", status, context.spare, after, wait_months=months, monthly_saving=saving, reason=reason
    )


def loan_scenario(
    scenario_id: str,
    category: Category,
    price: Decimal,
    down: Decimal,
    money: Money,
    context: Context,
    rules: AffordRules,
    tenure_months: int,
    catalogue: Catalogue,
) -> Scenario | None:
    principal = price - down
    if principal <= 0:
        return None
    quotes = compare(category, principal, tenure_months, catalogue)
    eligible = tuple(q for q in quotes if q.eligible)[:TOP_QUOTES]
    best = best_eligible(quotes)
    after = money.savings - down
    if best is None:
        return Scenario(
            scenario_id,
            "loan",
            "not_possible",
            down,
            after,
            down_payment=down,
            principal=principal,
            tenure_months=tenure_months,
            quotes=eligible,
            reason="no_lender",
        )
    worst_emi = best.emi_max if best.emi_max is not None else best.emi_min
    ratio = emi_to_income(money, worst_emi)
    status: Status
    reason: str | None = None
    if down > context.spare:
        status, reason = "not_possible", "down_payment_above_spare"
    elif not emi_fits(money, context, worst_emi, rules):
        status, reason = "high_stress", "fails_emi_check"
    else:
        status = "comfortable" if ratio <= rules.comfortable_emi_to_income else "manageable"
    return Scenario(
        scenario_id,
        "loan",
        status,
        down,
        after,
        down_payment=down,
        principal=principal,
        tenure_months=tenure_months,
        emi_min=best.emi_min,
        emi_max=best.emi_max,
        total_cost_min=best.total_cost_min,
        total_cost_max=best.total_cost_max,
        emi_to_income=ratio,
        quote=best,
        quotes=eligible,
        reason=reason,
    )


def down_payments(
    category: Category, price: Decimal, given: Decimal | None, rules: AffordRules
) -> list[tuple[str, Decimal]]:
    """The loan scenarios to try: (id, down payment)."""
    if category == "home":
        least = min_home_down_payment(price, rules.home_ltv_bands)
        if given is not None and given > least:
            return [("loan_your_down_payment", given)]
        return [("loan_min_down_payment", least)]
    if given is not None:
        return [("loan_your_down_payment", given)]
    shares = rules.down_payment_shares.get(category)
    if not shares:
        return [("loan", Decimal(0))]
    return [(f"loan_{int(share * 100)}_down", _rupees(price * share)) for share in shares]


def recommend(scenarios: Sequence[Scenario], rules: AffordRules) -> tuple[Scenario | None, Verdict]:
    cash = next((s for s in scenarios if s.kind == "cash" and s.status == "comfortable"), None)
    if cash is not None:
        return cash, "yes"
    wait = next((s for s in scenarios if s.kind == "wait" and s.wait_months is not None), None)
    if wait is not None and wait.wait_months is not None and wait.wait_months <= rules.wait_max_months:
        return wait, "yes_with_plan"
    loans = [s for s in scenarios if s.kind == "loan"]

    def cost(s: Scenario) -> tuple[Decimal, Decimal]:
        worst = s.total_cost_max if s.total_cost_max is not None else s.total_cost_min
        return (worst or Decimal(0), s.total_cost_min or Decimal(0))

    for status in ("comfortable", "manageable"):
        fitting = sorted((s for s in loans if s.status == status), key=cost)
        if fitting:
            return fitting[0], "yes_with_plan"
    if wait is not None and wait.wait_months is not None and wait.wait_months <= rules.wait_long_months:
        return wait, "not_now"
    return None, "not_now"


# --- goal impact ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class GoalInput:
    id: str
    name: str
    target: Decimal
    saved: Decimal
    contribution: Decimal


@dataclass(frozen=True)
class GoalImpact:
    goal_id: str
    goal_name: str
    contribution: Decimal
    monthly_room: Decimal
    reduced_contribution: Decimal
    affected: bool
    commitment_months: int
    months_before: int
    months_after: int
    delay_months: int
    finish_before: date | None
    finish_after: date | None


def months_to_finish(remaining: Decimal, contribution: Decimal, reduced: Decimal, reduced_months: int) -> int:
    """Months to save `remaining` at `reduced` a month for `reduced_months`, then at `contribution`."""
    if remaining <= 0:
        return 0
    during = reduced * reduced_months
    if reduced > 0 and during >= remaining:
        return _ceil(remaining / reduced)
    return reduced_months + _ceil((remaining - during) / contribution)


def _finish(today: date, months: int) -> date | None:
    return add_months(today, months) if months <= (date.max.year - today.year - 1) * 12 else None


def goal_impact(
    goal: GoalInput, free_cash: Decimal, commitment: Decimal, commitment_months: int, today: date
) -> GoalImpact | None:
    remaining = remaining_of(goal.target, goal.saved)
    if remaining <= 0 or goal.contribution <= 0:
        return None
    before = months_to_finish(remaining, goal.contribution, goal.contribution, 0)
    room = free_cash - commitment
    affected = commitment > 0 and commitment_months > 0 and room < goal.contribution
    reduced = max(room, Decimal(0)) if affected else goal.contribution
    after = months_to_finish(remaining, goal.contribution, reduced, commitment_months) if affected else before
    return GoalImpact(
        goal_id=goal.id,
        goal_name=goal.name,
        contribution=goal.contribution,
        monthly_room=room,
        reduced_contribution=reduced,
        affected=affected,
        commitment_months=commitment_months,
        months_before=before,
        months_after=after,
        delay_months=after - before,
        finish_before=_finish(today, before),
        finish_after=_finish(today, after),
    )


# --- assessment -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class AffordResult:
    item: str
    category: Category
    price: Decimal
    tenure_months: int
    verdict: Verdict
    recommended: Scenario | None
    scenarios: tuple[Scenario, ...]
    context: Context
    goal_impact: GoalImpact | None


def assess(
    item: str,
    category: Category,
    price: Decimal,
    money: Money,
    *,
    today: date,
    down_payment: Decimal | None = None,
    goal: GoalInput | None = None,
    tenure_months: int | None = None,
    rules: AffordRules | None = None,
    catalogue: Catalogue | None = None,
) -> AffordResult:
    if price <= 0:
        raise ValueError("price must be above 0")
    if down_payment is not None and not 0 <= down_payment <= price:
        raise ValueError("down payment must be between 0 and the price")
    config = rules or afford_rules()
    book = catalogue or load_catalogue()
    tenure = tenure_months or book.default_tenure_months[category]
    context = context_of(money, config)
    scenarios: list[Scenario] = [cash_scenario(price, money, context)]
    for scenario_id, down in down_payments(category, price, down_payment, config):
        loan = loan_scenario(scenario_id, category, price, down, money, context, config, tenure, book)
        if loan is not None:
            scenarios.append(loan)
    if (wait := wait_scenario(price, money, context, config)) is not None:
        scenarios.append(wait)
    recommended, verdict = recommend(scenarios, config)
    impact = None
    if goal is not None and recommended is not None and recommended.status != "not_possible":
        impact = goal_impact(
            goal, context.free_cash, recommended.monthly_commitment, recommended.commitment_months, today
        )
    return AffordResult(
        item=item,
        category=category,
        price=price,
        tenure_months=tenure,
        verdict=verdict,
        recommended=recommended,
        scenarios=tuple(scenarios),
        context=context,
        goal_impact=impact,
    )


def first_goal(goals: Iterable[GoalInput]) -> GoalInput | None:
    """Callers pass goals already filtered and ordered by priority; the first with a contribution counts."""
    return next((goal for goal in goals if goal.contribution > 0), None)
