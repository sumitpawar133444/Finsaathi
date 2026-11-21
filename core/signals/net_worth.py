"""Net worth (M12), ported from v1's holdings.ts: what you own, what you owe, and how it is spread.

- Assets: bank balances and the holdings (fixed deposits, mutual funds, shares, gold funds) fetched under the
  `net_worth` consent, at the values the FIPs report.
- Liabilities: the outstanding loans and card dues on the credit report, only when the user's credit_report consent
  allows that use. Without them, liabilities and net worth are unknown (None), never assumed to be zero.
- Liquid money: bank balances and fixed deposits (v1's definition).
- Allocation: each asset class's share of total assets.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final

from core.signals.context import Evidence

ENGINE: Final = "core.signals.net_worth"
CLASS_LABELS: Final = {
    "savings": "Bank accounts",
    "fixed_deposits": "Fixed deposits",
    "mutual_funds": "Mutual funds",
    "stocks": "Shares",
    "gold": "Gold",
    "retirement": "PPF and EPF",
}
FROM_HOLDING: Final = {
    "fixed_deposit": "fixed_deposits",
    "mutual_fund": "mutual_funds",
    "equity": "stocks",
    "gold": "gold",
    "retirement": "retirement",
}
LIQUID: Final = frozenset({"savings", "fixed_deposits"})
MARKET: Final = frozenset({"mutual_funds", "stocks", "gold"})
_SHARE: Final = Decimal("0.0001")


@dataclass(frozen=True)
class AssetLine:
    asset_class: str
    name: str
    institution: str
    masked_ref: str
    value: Decimal
    cost: Decimal | None
    valued_on: date
    evidence: Evidence
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LiabilityLine:
    kind: str
    lender: str
    account_id: str
    outstanding: Decimal
    emi: Decimal | None
    evidence: Evidence


@dataclass(frozen=True)
class ClassTotal:
    id: str
    label: str
    value: Decimal
    invested: Decimal
    count: int
    share: Decimal


@dataclass(frozen=True)
class NetWorth:
    total_assets: Decimal
    total_liabilities: Decimal | None
    net_worth: Decimal | None
    liquid: Decimal
    market_value: Decimal
    market_invested: Decimal
    classes: tuple[ClassTotal, ...]
    assets: tuple[AssetLine, ...]
    liabilities: tuple[LiabilityLine, ...] | None

    @property
    def market_gain(self) -> Decimal:
        return self.market_value - self.market_invested


def compute_net_worth(assets: list[AssetLine], liabilities: list[LiabilityLine] | None) -> NetWorth:
    total = sum((a.value for a in assets), Decimal(0))
    classes = []
    for key, label in CLASS_LABELS.items():
        lines = [a for a in assets if a.asset_class == key]
        if not lines:
            continue
        value = sum((a.value for a in lines), Decimal(0))
        invested = sum((a.cost if a.cost is not None else a.value for a in lines), Decimal(0))
        share = (value / total).quantize(_SHARE, rounding=ROUND_HALF_UP) if total > 0 else Decimal(0)
        classes.append(ClassTotal(key, label, value, invested, len(lines), share))
    classes.sort(key=lambda c: (-c.value, c.id))
    owed = None if liabilities is None else sum((line.outstanding for line in liabilities), Decimal(0))
    market = [a for a in assets if a.asset_class in MARKET]
    return NetWorth(
        total_assets=total,
        total_liabilities=owed,
        net_worth=None if owed is None else total - owed,
        liquid=sum((a.value for a in assets if a.asset_class in LIQUID), Decimal(0)),
        market_value=sum((a.value for a in market), Decimal(0)),
        market_invested=sum((a.cost if a.cost is not None else a.value for a in market), Decimal(0)),
        classes=tuple(classes),
        assets=tuple(sorted(assets, key=lambda a: (list(CLASS_LABELS).index(a.asset_class), -a.value, a.name))),
        liabilities=None if liabilities is None else tuple(sorted(liabilities, key=lambda line: -line.outstanding)),
    )
