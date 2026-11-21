"""Insights, what-ifs and net worth for the API and the assistant (M12).

Each reads account data only under an active consent from its own template (AGENTS rule 4; the M11 lesson), through
a gateway tool that can serve only that purpose and audits the read:

| Feature            | Template  | Purpose           | Gateway tool          |
| Spending insights  | insights  | spending_insights | aa.fetch_insights_data |
| What-ifs           | what_if   | cashflow_what_if  | aa.fetch_what_if_data  |
| Net worth          | net_worth | net_worth         | aa.fetch_holdings      |

Without that consent nothing is called and the caller gets `NeedsConsent` naming the template to offer.

Insights and what-ifs also use the user's statement uploads (C1): each upload has its own `statement_import` consent
whose `used_by` lists `spending_insights` and `cashflow_what_if` (config/ingest/imports.yaml). With uploads and no
AA consent, they work from the uploads alone. Net worth does not use uploads.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from sqlalchemy.orm import Session

from core.gateway.gateway import CallContext, GatewayDenied, ToolGateway
from core.gateway.internal_tools import (
    INSIGHTS_PURPOSE,
    INSIGHTS_TOOL,
    NET_WORTH_PURPOSE,
    NET_WORTH_TOOL,
    WHAT_IF_PURPOSE,
    WHAT_IF_TOOL,
)
from core.gateway.registry import default_gateway
from core.insights.views import InsightsInputError
from core.signals.context import consents_for, statement_consent_for
from db.models import User

INSIGHTS_TEMPLATE: Final = "insights"
WHAT_IF_TEMPLATE: Final = "what_if"
NET_WORTH_TEMPLATE: Final = "net_worth"
# Tools that also read the user's statement uploads under their statement_import consent (C1).
STATEMENT_TOOLS: Final = frozenset({INSIGHTS_TOOL, WHAT_IF_TOOL})


@dataclass(frozen=True)
class NeedsConsent:
    template: str
    purpose: str

    def body(self) -> dict[str, Any]:
        return {
            "detail": "This needs your consent first.",
            "needs_consent": self.template,
            "purpose": self.purpose,
        }


def _read(
    session: Session,
    user: User,
    *,
    tool: str,
    purpose: str,
    template: str,
    args: dict[str, Any],
    gateway: ToolGateway | None,
) -> dict[str, Any] | NeedsConsent:
    uploads = tool in STATEMENT_TOOLS and statement_consent_for(session, user.id, [purpose]) is not None
    if not consents_for(session, user.id, purpose) and not uploads:
        return NeedsConsent(template, purpose)
    ctx = CallContext(session, user, None, frozenset({tool}), purposes=frozenset({purpose}))
    try:
        return (gateway or default_gateway()).invoke(tool, args, ctx).data
    except GatewayDenied as denied:
        if denied.code == "consent_required":
            return NeedsConsent(template, purpose)
        if denied.code == "invalid_input":
            raise InsightsInputError(str(denied)) from None
        raise


def insights_for(
    session: Session, user: User, month: str | None = None, gateway: ToolGateway | None = None
) -> dict[str, Any] | NeedsConsent:
    return _read(
        session,
        user,
        tool=INSIGHTS_TOOL,
        purpose=INSIGHTS_PURPOSE,
        template=INSIGHTS_TEMPLATE,
        args={"month": month},
        gateway=gateway,
    )


def what_if_for(
    session: Session,
    user: User,
    salary_delay_days: int = 0,
    skip: Sequence[str] = (),
    gateway: ToolGateway | None = None,
) -> dict[str, Any] | NeedsConsent:
    return _read(
        session,
        user,
        tool=WHAT_IF_TOOL,
        purpose=WHAT_IF_PURPOSE,
        template=WHAT_IF_TEMPLATE,
        args={"salary_delay_days": salary_delay_days, "skip": tuple(skip)},
        gateway=gateway,
    )


def net_worth_for(session: Session, user: User, gateway: ToolGateway | None = None) -> dict[str, Any] | NeedsConsent:
    return _read(
        session,
        user,
        tool=NET_WORTH_TOOL,
        purpose=NET_WORTH_PURPOSE,
        template=NET_WORTH_TEMPLATE,
        args={},
        gateway=gateway,
    )
