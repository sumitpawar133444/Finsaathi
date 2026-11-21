"""Money SOS arithmetic (spec §6.9, §6.11). Deterministic; every result says how it was computed.

pay_now = min(max(0, liquid balance - obligations in the next 14 days - safety buffer), user cap); 0 with no
          bank account linked for Money SOS
gap     = max(0, estimate - approved cover - pay_now)
new EMI is affordable if new EMI <= cap x average monthly inflow - existing EMIs
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from core.rules import load_rule_file


@dataclass(frozen=True)
class SosRules:
    obligations_window_days: int
    safety_buffer: Decimal
    affordability_cap: Decimal


@lru_cache
def sos_rules() -> SosRules:
    sos = load_rule_file("money_sos")
    return SosRules(
        obligations_window_days=int(sos["obligations_window_days"]),
        safety_buffer=Decimal(str(sos["safety_buffer"])),
        affordability_cap=Decimal(str(load_rule_file("affordability")["cap"])),
    )


@dataclass(frozen=True)
class PayNow:
    amount: Decimal
    uncapped: Decimal
    capped_by_preference: bool
    formula: str = "min(max(0, liquid - obligations_next_14_days - safety_buffer), preference cap)"


def pay_now(liquid: Decimal, obligations: Decimal, safety_buffer: Decimal, cap: Decimal | None) -> PayNow:
    uncapped = max(Decimal(0), liquid - obligations - safety_buffer)
    amount = min(uncapped, cap) if cap is not None else uncapped
    return PayNow(amount=amount, uncapped=uncapped, capped_by_preference=cap is not None and cap < uncapped)


def pay_now_unlinked() -> PayNow:
    """Money SOS without a linked bank account (design system §8: it must work if linking was skipped). Saathi
    cannot see what is available, so it assumes nothing is paid now and the plan covers the rest."""
    return PayNow(
        amount=Decimal(0),
        uncapped=Decimal(0),
        capped_by_preference=False,
        formula="0: no bank account is linked for Money SOS, so nothing is assumed paid now",
    )


def gap(estimate: Decimal, approved_cover: Decimal, paying_now: Decimal) -> Decimal:
    return max(Decimal(0), estimate - approved_cover - paying_now)


@dataclass(frozen=True)
class Affordability:
    affordable: bool
    max_new_emi: Decimal
    formula: str = "new EMI <= cap x average monthly inflow - existing EMIs"


def affordability(new_emi: Decimal, monthly_inflow: Decimal, existing_emis: Decimal, cap: Decimal) -> Affordability:
    limit = max(Decimal(0), cap * monthly_inflow - existing_emis)
    return Affordability(affordable=new_emi <= limit, max_new_emi=limit)
