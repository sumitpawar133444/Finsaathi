"""Net worth view (M12): assets from the `net_worth` AA consent, liabilities from the credit report.

Called only by the gateway tool aa.fetch_holdings, which has checked the net_worth consent. It reads:
- bank balances and holdings fetched under a consent given for `net_worth` (and nothing fetched for other purposes);
- the stored credit report, only under an active credit_report consent whose `used_by` includes
  `net_worth_liabilities` (the read is audited). Without one, liabilities and net worth are null and `needs` says
  which consent would fill them in.
No 6-month trend: the AA shares current values (SUMMARY), not past valuations, so there is nothing honest to plot
until Saathi has kept its own monthly readings.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.credit import service as credit
from core.signals.context import Evidence, consents_for, load_finance
from core.signals.net_worth import (
    CLASS_LABELS,
    ENGINE,
    FROM_HOLDING,
    AssetLine,
    LiabilityLine,
    NetWorth,
    compute_net_worth,
)
from db.models import Holding, User

CALCULATION: Final = "saathi_calculation"
NOT_COVERED: Final = (
    {
        "asset_class": "retirement",
        "label": CLASS_LABELS["retirement"],
        "reason": (
            "PPF and EPF aren't among the account types your net-worth consent shares through the Account Aggregator."
        ),
    },
    {
        "asset_class": "property",
        "label": "Property and vehicles",
        "reason": "Not shared through the Account Aggregator.",
    },
)


def load_holdings(session: Session, user_id: uuid.UUID, purposes: Collection[str]) -> list[Holding]:
    allowed = {consent_id for name in purposes for consent_id in consents_for(session, user_id, name)}
    if not allowed:
        return []
    return list(
        session.execute(
            select(Holding).where(Holding.user_id == user_id, Holding.consent_id.in_(allowed)).order_by(Holding.name)
        ).scalars()
    )


def asset_lines(session: Session, subject: User, purposes: Collection[str]) -> list[AssetLine]:
    finance = load_finance(session, subject.id, purposes)
    lines = [
        AssetLine(
            asset_class="savings",
            name=f"{finance.account_label(a.id).capitalize()} {a.masked_number}",
            institution=a.fip_name,
            masked_ref=a.masked_number,
            value=a.balance,
            cost=None,
            valued_on=a.as_of,
            evidence=a.evidence,
        )
        for a in finance.accounts
    ]
    lines += [
        AssetLine(
            asset_class=FROM_HOLDING[h.asset_class],
            name=h.name,
            institution=h.institution,
            masked_ref=h.masked_ref,
            value=h.current_value,
            cost=h.cost_value,
            valued_on=h.valued_on,
            evidence=Evidence(h.source, h.source_ref, h.observed_at),
            details={**(h.details or {}), "units": None if h.units is None else str(h.units), "fi_type": h.fi_type},
        )
        for h in load_holdings(session, subject.id, purposes)
    ]
    return lines


def liability_lines(session: Session, subject: User, now: datetime) -> list[LiabilityLine] | None:
    try:
        _, row = credit.current_report(session, subject, None, now, use=credit.NET_WORTH_USE)
    except credit.CreditConsentRequired:
        return None
    if row is None:
        return None
    return [
        LiabilityLine(
            kind=str(item["type"]),
            lender=str(item["lender"]),
            account_id=str(item["account_id"]),
            outstanding=item["outstanding"],
            emi=item["emi"],
            evidence=Evidence(item["source"], item["source_ref"], item["observed_at"]),
        )
        for item in credit.liabilities_from(row)
    ]


def fact(
    key: str, label: str, value: Any, evidence: Evidence | None = None, *, ref: str = "", now: datetime
) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": str(value) if isinstance(value, Decimal) else value,
        "source": evidence.source if evidence else CALCULATION,
        "source_ref": evidence.source_ref if evidence else ref,
        "observed_at": (evidence.observed_at if evidence else now).isoformat(),
    }


def net_worth_view(result: NetWorth, now: datetime) -> dict[str, Any]:
    facts = [
        fact(f"asset_{n}", f"{a.name} ({a.institution})", a.value, a.evidence, now=now)
        for n, a in enumerate(result.assets, 1)
    ]
    for c in result.classes:
        facts.append(fact(f"class_{c.id}", f"{c.label}: total", c.value, ref=f"{ENGINE}:compute_net_worth", now=now))
    facts += [
        fact("total_assets", "What you own", result.total_assets, ref=f"{ENGINE}:compute_net_worth", now=now),
        fact(
            "liquid",
            "Liquid money (bank accounts and fixed deposits)",
            result.liquid,
            ref=f"{ENGINE}:compute_net_worth",
            now=now,
        ),
    ]
    if result.liabilities is not None:
        facts += [
            fact(
                f"liability_{line.account_id}", f"{line.lender}: outstanding", line.outstanding, line.evidence, now=now
            )
            for line in result.liabilities
        ]
        facts += [
            fact(
                "total_liabilities",
                "What you owe",
                result.total_liabilities,
                ref=f"{ENGINE}:compute_net_worth",
                now=now,
            ),
            fact(
                "net_worth",
                "Net worth (what you own - what you owe)",
                result.net_worth,
                ref=f"{ENGINE}:compute_net_worth",
                now=now,
            ),
        ]
    as_of = max((a.valued_on for a in result.assets), default=None)
    return {
        "as_of": as_of.isoformat() if as_of else None,
        "total_assets": str(result.total_assets),
        "total_liabilities": None if result.total_liabilities is None else str(result.total_liabilities),
        "net_worth": None if result.net_worth is None else str(result.net_worth),
        "liquid": str(result.liquid),
        "market_value": str(result.market_value),
        "market_invested": str(result.market_invested),
        "market_gain": str(result.market_gain),
        "allocation": [
            {
                "asset_class": c.id,
                "label": c.label,
                "value": str(c.value),
                "invested": str(c.invested),
                "count": c.count,
                "share": str(c.share),
            }
            for c in result.classes
        ],
        "assets": [
            {
                "asset_class": a.asset_class,
                "name": a.name,
                "institution": a.institution,
                "masked_ref": a.masked_ref,
                "value": str(a.value),
                "cost": None if a.cost is None else str(a.cost),
                "valued_on": a.valued_on.isoformat(),
                "details": a.details,
                "fact_key": f"asset_{n}",
            }
            for n, a in enumerate(result.assets, 1)
        ],
        "liabilities": None
        if result.liabilities is None
        else [
            {
                "kind": line.kind,
                "lender": line.lender,
                "account_id": line.account_id,
                "outstanding": str(line.outstanding),
                "emi": None if line.emi is None else str(line.emi),
            }
            for line in result.liabilities
        ],
        "liabilities_source": None if result.liabilities is None else "credit_report",
        "needs": [] if result.liabilities is not None else [credit.PURPOSE],
        "not_covered": list(NOT_COVERED),
        "trend": None,
        "trend_note": (
            "No trend yet: the Account Aggregator shares today's values, not past ones. Saathi will show one once it "
            "has kept monthly readings."
        ),
        "facts": facts,
    }


def build_net_worth(session: Session, subject: User, purposes: Collection[str], now: datetime) -> dict[str, Any]:
    assets = asset_lines(session, subject, purposes)
    return net_worth_view(compute_net_worth(assets, liability_lines(session, subject, now)), now)
