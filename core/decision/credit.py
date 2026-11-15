"""Credit health (M12): Saathi's transparent estimate of a credit score, saathi-credit-v1, ported from v1's credit.ts.

Saathi's own estimate on the 300-900 scale Indian bureaus use, NOT a bureau score: TransUnion CIBIL, Experian,
Equifax and CRIF High Mark use proprietary models. Every point is explained by a factor:

| Factor          | Max | Points                                                                               |
| Payment history | 210 | 210 minus, for each late payment, points by days past due x a weight by how long ago |
| Card use        | 180 | by card balances / card limits: 10% or less full, then 30%, 50%, 75% bands           |
| Credit age      | 90  | age of the oldest account (closed ones count), full at 10 years                      |
| Credit mix      | 60  | both secured and unsecured credit 60, one kind 35, none 0                            |
| New credit      | 60  | 60 minus 15 per enquiry and 10 per new account in the last 6 months                  |

Score = 300 + the points, rounded and kept within 300-900. Simulations apply one hypothetical change to a copy of
the report and score it again. Config: config/rules/credit.yaml. Pure and deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from functools import lru_cache
from typing import Any, Final, Literal

from core.money import format_inr
from core.rules import load_rule_file
from integrations.bureau.provider import BureauAccount, CreditReportData, LatePayment

ENGINE: Final = "core.decision.credit"
RULES_SOURCE: Final = "config/rules/credit.yaml"
FACTOR_IDS: Final = ("payment_history", "utilisation", "credit_age", "credit_mix", "new_credit")
SCENARIOS: Final = ("pay_card_to_10", "take_small_loan", "miss_one_emi", "close_oldest_card")
Scenario = Literal["pay_card_to_10", "take_small_loan", "miss_one_emi", "close_oldest_card"]
Status = Literal["good", "fair", "poor"]
SIMULATED_LOAN_ID: Final = "SIM-NEW-LOAN"


@dataclass(frozen=True)
class Threshold:
    limit: Decimal | None
    value: Decimal


@dataclass(frozen=True)
class Band:
    min: int
    band: str
    label: str


@dataclass(frozen=True)
class CreditRules:
    model: str
    label: str
    disclaimer: str
    scale_min: int
    scale_max: int
    max_points: dict[str, int]
    late_points: tuple[Threshold, ...]  # limit: minimum days past due
    recency_weights: tuple[Threshold, ...]  # limit: under this many months (None: any)
    no_cards_points: Decimal
    utilisation_bands: tuple[Threshold, ...]  # limit: up to this share (None: any)
    age_full_at_months: int
    age_good_at_months: int
    age_fair_at_months: int
    mix_both_points: Decimal
    mix_one_points: Decimal
    per_enquiry: Decimal
    per_new_account: Decimal
    status_good_at: Decimal
    status_fair_at: Decimal
    bands: tuple[Band, ...]
    simulations: dict[str, dict[str, Any]]
    last_verified: str


def _thresholds(items: list[dict[str, Any]], limit_key: str, value_key: str) -> tuple[Threshold, ...]:
    return tuple(
        Threshold(Decimal(str(item[limit_key])) if limit_key in item else None, Decimal(str(item[value_key])))
        for item in items
    )


@lru_cache
def credit_rules() -> CreditRules:
    data = load_rule_file("credit")
    f = data["factors"]
    max_points = {key: int(f[key]["max_points"]) for key in FACTOR_IDS}
    if set(data["simulations"]) != set(SCENARIOS):
        raise ValueError(f"credit.yaml simulations must be {list(SCENARIOS)}")
    return CreditRules(
        model=str(data["model"]),
        label=str(data["label"]),
        disclaimer=str(data["disclaimer"]).strip(),
        scale_min=int(data["scale"]["min"]),
        scale_max=int(data["scale"]["max"]),
        max_points=max_points,
        late_points=_thresholds(f["payment_history"]["late_points"], "min_dpd", "points"),
        recency_weights=_thresholds(f["payment_history"]["recency_weights"], "under_months", "weight"),
        no_cards_points=Decimal(str(f["utilisation"]["no_cards_points"])),
        utilisation_bands=_thresholds(f["utilisation"]["bands"], "up_to", "points"),
        age_full_at_months=int(f["credit_age"]["full_at_months"]),
        age_good_at_months=int(f["credit_age"]["good_at_months"]),
        age_fair_at_months=int(f["credit_age"]["fair_at_months"]),
        mix_both_points=Decimal(str(f["credit_mix"]["secured_and_unsecured_points"])),
        mix_one_points=Decimal(str(f["credit_mix"]["one_kind_points"])),
        per_enquiry=Decimal(str(f["new_credit"]["per_enquiry"])),
        per_new_account=Decimal(str(f["new_credit"]["per_new_account"])),
        status_good_at=Decimal(str(data["status_good_at"])),
        status_fair_at=Decimal(str(data["status_fair_at"])),
        bands=tuple(Band(int(b["min"]), str(b["band"]), str(b["label"])) for b in data["bands"]),
        simulations={key: dict(value) for key, value in data["simulations"].items()},
        last_verified=str(data["last_verified"]),
    )


@dataclass(frozen=True)
class Factor:
    id: str
    label: str
    value: str
    points: Decimal
    max_points: int
    status: Status
    detail: str
    tip: str
    measure: dict[str, Any]


@dataclass(frozen=True)
class CreditScore:
    score: int
    band: str
    label: str
    factors: tuple[Factor, ...]
    utilisation: Decimal | None
    model: str


def months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month)


def band_for(score: int, rules: CreditRules | None = None) -> Band:
    config = rules or credit_rules()
    return next((band for band in config.bands if score >= band.min), config.bands[-1])


def _status(points: Decimal, max_points: int, rules: CreditRules) -> Status:
    if points >= max_points * rules.status_good_at:
        return "good"
    return "fair" if points >= max_points * rules.status_fair_at else "poor"


def _late_points(late: LatePayment, rules: CreditRules) -> Decimal:
    severity = next(t.value for t in rules.late_points if t.limit is not None and late.dpd >= t.limit)
    weight = next(t.value for t in rules.recency_weights if t.limit is None or late.months_ago < t.limit)
    return severity * weight


def utilisation_of(report: CreditReportData) -> tuple[Decimal, Decimal, Decimal | None]:
    """Card balances, card limits and their ratio (None without card limits)."""
    cards = [a for a in report.accounts if a.status == "active" and a.type == "credit_card"]
    limit = sum((a.limit or Decimal(0) for a in cards), Decimal(0))
    balance = sum((a.outstanding for a in cards), Decimal(0))
    return balance, limit, (balance / limit if limit > 0 else None)


def _plural(count: int, word: str, many: str | None = None) -> str:
    return f"{count} {word if count == 1 else (many or word + 's')}"


def score_report(report: CreditReportData, rules: CreditRules | None = None) -> CreditScore:
    config = rules or credit_rules()
    mp = config.max_points
    active = [a for a in report.accounts if a.status == "active"]
    lates = report.payment_history.late_payments

    payment = max(
        Decimal(mp["payment_history"]) - sum((_late_points(late, config) for late in lates), Decimal(0)), Decimal(0)
    )

    balance, limit, ratio = utilisation_of(report)
    if ratio is None:
        util = config.no_cards_points
    else:
        util = next(t.value for t in config.utilisation_bands if t.limit is None or ratio <= t.limit)

    age_months = max((months_between(a.opened, report.as_of) for a in report.accounts), default=0)
    share = min(Decimal(age_months) / config.age_full_at_months, Decimal(1))
    age = (share * mp["credit_age"]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    secured = any(a.secured for a in active)
    unsecured = any(not a.secured for a in active)
    mix = config.mix_both_points if secured and unsecured else config.mix_one_points if secured or unsecured else 0
    mix = Decimal(mix)

    new = max(
        Decimal(mp["new_credit"])
        - config.per_enquiry * report.enquiries_6m
        - config.per_new_account * report.new_accounts_6m,
        Decimal(0),
    )

    pct = None if ratio is None else int((ratio * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if age_months >= config.age_good_at_months:
        age_status: Status = "good"
    else:
        age_status = "fair" if age_months >= config.age_fair_at_months else "poor"
    factors = (
        Factor(
            "payment_history",
            "Payment history",
            _plural(len(lates), "late payment") if lates else "Always on time",
            payment,
            mp["payment_history"],
            _status(payment, mp["payment_history"], config),
            "; ".join(f"{late.dpd} days late, {late.months_ago} months ago" for late in lates)
            if lates
            else f"{report.payment_history.on_time_payments} payments, none late",
            "Pay every EMI and card bill on time; set autopay for at least the minimum due.",
            {
                "late_payments": len(lates),
                "on_time_payments": report.payment_history.on_time_payments,
            },
        ),
        Factor(
            "utilisation",
            "Credit card use",
            "No cards" if pct is None else f"{pct}% of limit",
            util,
            mp["utilisation"],
            _status(util, mp["utilisation"], config),
            "No card limits on file." if ratio is None else f"{format_inr(balance)} used of {format_inr(limit)}",
            "Keep card balances under 30% of the limit, ideally under 10%.",
            {
                "card_balance": str(balance),
                "card_limit": str(limit),
                "ratio": None if ratio is None else str(ratio.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
            },
        ),
        Factor(
            "credit_age",
            "Credit age",
            f"{age_months // 12} yr {age_months % 12} mo",
            age,
            mp["credit_age"],
            age_status,
            "Age of your oldest account; closed accounts still count.",
            "Keep your oldest card open, even if you use it lightly.",
            {"oldest_account_months": age_months},
        ),
        Factor(
            "credit_mix",
            "Credit mix",
            "Loan + card"
            if secured and unsecured
            else "Secured only"
            if secured
            else "Unsecured only"
            if unsecured
            else "None",
            mix,
            mp["credit_mix"],
            _status(mix, mp["credit_mix"], config),
            f"{_plural(len(active), 'open account')}.",
            "A mix of secured loans and cards, all paid on time, helps over time. Never borrow just for the score.",
            {"secured": secured, "unsecured": unsecured, "open_accounts": len(active)},
        ),
        Factor(
            "new_credit",
            "New credit",
            f"{_plural(report.enquiries_6m, 'enquiry', 'enquiries')} in 6 months",
            new,
            mp["new_credit"],
            _status(new, mp["new_credit"], config),
            f"{_plural(report.new_accounts_6m, 'new account')} in 6 months.",
            "Space out loan and card applications; each hard enquiry lowers the score for a while.",
            {"enquiries_6m": report.enquiries_6m, "new_accounts_6m": report.new_accounts_6m},
        ),
    )
    total = Decimal(config.scale_min) + sum((f.points for f in factors), Decimal(0))
    score = int(total.to_integral_value(rounding=ROUND_HALF_UP))
    score = min(max(score, config.scale_min), config.scale_max)
    band = band_for(score, config)
    return CreditScore(score, band.band, band.label, factors, ratio, config.model)


def simulate(report: CreditReportData, scenario: Scenario, rules: CreditRules | None = None) -> CreditReportData:
    """A copy of the report with one hypothetical change; the report itself is never touched."""
    config = rules or credit_rules()
    params = config.simulations[scenario]
    accounts = list(report.accounts)
    history = report.payment_history
    enquiries, new_accounts = report.enquiries_6m, report.new_accounts_6m
    if scenario == "pay_card_to_10":
        share = Decimal(str(params["utilisation"]))
        accounts = [
            a.model_copy(
                update={
                    "outstanding": min(
                        a.outstanding, ((a.limit or Decimal(0)) * share).quantize(Decimal(1), rounding=ROUND_FLOOR)
                    )
                }
            )
            if a.type == "credit_card" and a.status == "active"
            else a
            for a in accounts
        ]
    elif scenario == "take_small_loan":
        amount = Decimal(str(params["amount"]))
        enquiries, new_accounts = enquiries + 1, new_accounts + 1
        accounts.append(
            BureauAccount(
                account_id=SIMULATED_LOAN_ID,
                type="personal_loan",
                secured=False,
                lender="Hypothetical lender",
                opened=report.as_of,
                sanctioned=amount,
                outstanding=amount,
                status="active",
            )
        )
    elif scenario == "miss_one_emi":
        loan = next((a for a in accounts if a.type != "credit_card" and a.status == "active"), None)
        target = loan or (accounts[0] if accounts else None)
        late = LatePayment(account_id=target.account_id if target else "unknown", dpd=int(params["dpd"]), months_ago=0)
        history = history.model_copy(update={"late_payments": (*history.late_payments, late)})
    elif scenario == "close_oldest_card":
        cards = sorted(
            (a for a in accounts if a.type == "credit_card" and a.status == "active"), key=lambda a: a.opened
        )
        if cards:
            oldest = cards[0]
            accounts = [
                a.model_copy(update={"status": "closed", "outstanding": Decimal(0), "closed": report.as_of})
                if a is oldest
                else a
                for a in accounts
            ]
    return report.model_copy(
        update={
            "accounts": tuple(accounts),
            "payment_history": history,
            "enquiries_6m": enquiries,
            "new_accounts_6m": new_accounts,
        }
    )


def scenario_label(scenario: Scenario, rules: CreditRules | None = None) -> str:
    return str((rules or credit_rules()).simulations[scenario]["label"])
