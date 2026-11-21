"""Cashless navigator (spec §6.10): network hospitals near the user for a policy they may see, and where a case's
pre-authorisation stands. Both go through the gateway, so Family Circle scopes apply (view_policy to search with
the owner's policy, track_case to follow the owner's pre-authorisation)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.family.service import membership
from core.gateway.gateway import CallContext, ToolGateway
from core.orchestrator.playbooks import load_playbooks
from core.rules import BENCHMARKS_DIR, load_rule_file
from core.signals.context import visible_policies
from db.models import Case, CaseFact, Policy, User

NAVIGATOR_PLAYBOOK = "cashless_navigator"


class CashlessError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@lru_cache
def _centroids() -> dict[str, Any]:
    return load_rule_file("city_centroids", BENCHMARKS_DIR)


def city_centroid(city: str | None) -> tuple[float, float, str] | None:
    lowered = (city or "").lower()
    for name, point in _centroids()["cities"].items():
        if name in lowered:
            return float(point["lat"]), float(point["lng"]), name.title()
    return None


def policies_view(session: Session, user: User, now: datetime | None = None) -> list[dict[str, Any]]:
    views = []
    for view in visible_policies(session, user, now or utcnow()):
        policy = session.get(Policy, view.id)
        assert policy is not None
        views.append(
            {
                "id": view.id,
                "owner_user_id": view.owner_user_id,
                "owner_label": view.owner_label,
                "mine": view.owner_user_id == user.id,
                "insurer": view.insurer,
                "policy_number_masked": policy.policy_number_masked,
                "type": policy.type,
                "sum_insured": str(view.sum_insured),
                "renewal_date": view.renewal_date,
                "evidence": view.evidence.as_dict(),
            }
        )
    return views


def search_hospitals(
    session: Session,
    gateway: ToolGateway,
    *,
    actor: User,
    policy_id: uuid.UUID,
    lat: float | None,
    lng: float | None,
    radius_km: float = 15,
) -> dict[str, Any]:
    policy = session.get(Policy, policy_id)
    # Strangers learn nothing; circle members without view_policy are refused by the gateway (403).
    if policy is None or (policy.user_id != actor.id and membership(session, actor.id, policy.user_id) is None):
        raise CashlessError("Policy not found.", 404)
    if lat is None or lng is None:
        owner = session.get(User, policy.user_id)
        centre = city_centroid(actor.city) or city_centroid(owner.city if owner else None)
        if centre is None:
            raise CashlessError("Share your location, or set your city, to find hospitals near you.", 422)
        lat, lng, origin = centre[0], centre[1], f"city:{centre[2]}"
    else:
        origin = "device"
    playbook = load_playbooks()[NAVIGATOR_PLAYBOOK]
    ctx = CallContext(
        session,
        actor,
        None,
        playbook.allowed_tools,
        acting_for_user_id=policy.user_id if policy.user_id != actor.id else None,
    )
    # About 100 m: enough to rank hospitals, and the audit log never holds a precise location.
    point = (Decimal(str(lat)).quantize(Decimal("0.001")), Decimal(str(lng)).quantize(Decimal("0.001")))
    radius = Decimal(str(radius_km)).quantize(Decimal("0.1"))
    result = gateway.invoke(
        "provider.search_network_hospitals",
        {"policy_number": policy.policy_number_masked, "lat": point[0], "lng": point[1], "radius_km": radius},
        ctx,
    )
    return {
        "policy": {"id": policy.id, "insurer": policy.insurer, "policy_number_masked": policy.policy_number_masked},
        "origin": {"lat": str(point[0]), "lng": str(point[1]), "source": origin},
        "radius_km": str(radius),
        "hospitals": result.data.get("hospitals", []),
        "evidence": result.evidence.as_dict(),
    }


def preauth_status(session: Session, gateway: ToolGateway, *, actor: User, case: Case) -> dict[str, Any]:
    fact = session.execute(
        select(CaseFact).where(CaseFact.case_id == case.id, CaseFact.key == "cashless_approved")
    ).scalar_one_or_none()
    ref = (fact.value or {}).get("preauth_ref") if fact else None
    if not ref:
        raise CashlessError("This case has no cashless pre-authorisation.", 404)
    playbook = load_playbooks()[case.playbook]
    result = gateway.invoke(
        "provider.get_preauth_status", {"preauth_ref": ref}, CallContext(session, actor, case, playbook.allowed_tools)
    )
    return {**result.data, "evidence": result.evidence.as_dict()}
