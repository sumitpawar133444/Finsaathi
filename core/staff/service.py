"""Frontline staff in Gemini Enterprise (G6).

A hospital billing desk or an insurer helpline finds a family's hospital-bill case by the reference the family gives
them (`SAATHI-` and 20 hex digits of the case id), sees only the figures their role may see (config/rules/staff.yaml),
each with its source, and the desk prepares the cashless pre-authorisation draft. Staff cannot approve or send
anything: the draft reaches the insurer only through the family's approved plan, after their spoken confirmation and
device signature (core/approvals). Every look and every draft is audited, and the family's timeline shows who opened
their case.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.claims import nhcx
from core.clock import utcnow
from core.gateway.audit import append_audit
from core.gateway.gateway import GatewayDenied, ToolGateway, record_denial
from core.orchestrator import money_sos
from core.orchestrator.common import add_timeline
from core.rules import load_rule_file
from db.models import Action, Case, CaseFact, CaseOption, TimelineEvent
from integrations.nhcx import fhir, profiles
from integrations.nhcx.exchange import get_exchange

REFERENCE = re.compile(r"SAATHI-([0-9A-F]{20})")
_CLAIM_TOOLS = (nhcx.PREAUTH_TOOL, "insurer.submit_cashless_request")


class StaffError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class StaffMember:
    email: str
    role: str
    label: str

    def ref(self) -> dict[str, str]:
        return {"email": self.email, "role": self.role, "label": self.label}


@lru_cache
def rules() -> dict[str, Any]:
    return load_rule_file("staff")


def member_for(email: str, directory: dict[str, str]) -> StaffMember | None:
    role = directory.get(email.strip().lower())
    known = rules()["roles"]
    if role is None or role not in known:
        return None
    return StaffMember(email=email.strip().lower(), role=role, label=known[role]["label"])


def _role(member: StaffMember) -> dict[str, Any]:
    role: dict[str, Any] = rules()["roles"][member.role]
    return role


def find_case(session: Session, reference: str) -> Case:
    match = REFERENCE.fullmatch(reference.strip().upper())
    if match is None:
        raise StaffError("That is not a FinSaathi case reference: it looks like SAATHI- and 20 letters or digits.", 404)
    prefix = match.group(1).lower()
    low, high = uuid.UUID(prefix + "0" * 12), uuid.UUID(prefix + "f" * 12)
    case = session.execute(select(Case).where(Case.id >= low, Case.id <= high)).scalars().first()
    if case is None or case.playbook not in rules()["playbooks"]:
        raise StaffError("No hospital-bill case has that reference.", 404)
    return case


# --- the staff view ---------------------------------------------------------------------------------------------


def _current_facts(session: Session, case: Case) -> dict[str, CaseFact]:
    facts = session.execute(select(CaseFact).where(CaseFact.case_id == case.id)).scalars()
    return {fact.key: fact for fact in facts if "superseded_by" not in fact.value}


def _evidence(fact: CaseFact) -> dict[str, Any]:
    return {"source": fact.source, "source_ref": fact.source_ref, "observed_at": fact.observed_at}


def _in_family_plan(session: Session, case: Case) -> bool:
    """Whether the plan waiting for the family's approval sends the cashless request over NHCX."""
    options = session.execute(select(CaseOption).where(CaseOption.case_id == case.id)).scalars()
    return any(o.components.get("recommended") and nhcx.PREAUTH_TOOL in o.components["writes"] for o in options)


def _claim_sent(session: Session, case: Case) -> bool:
    sent = session.execute(
        select(Action.id).where(Action.case_id == case.id, Action.tool.in_(_CLAIM_TOOLS), Action.status == "completed")
    ).first()
    return sent is not None


def case_for_staff(session: Session, case: Case, member: StaffMember) -> dict[str, Any]:
    role, staff_rules = _role(member), rules()
    facts = _current_facts(session, case)
    labels = staff_rules["figure_labels"]
    figures = [
        {
            "key": key,
            "label": labels[key],
            "amount": facts[key].value["amount"],
            "text": facts[key].value.get("text"),
            **_evidence(facts[key]),
        }
        for key in role["figures"]
        if key in facts
    ]
    estimate = facts.get("estimate")
    preauth = facts.get("preauth_status")
    eligibility = facts.get("coverage_eligibility") if role["show_eligibility"] else None
    details = nhcx.load_details(session, case.id)
    events = session.execute(
        select(TimelineEvent)
        .where(TimelineEvent.case_id == case.id)
        .order_by(TimelineEvent.at, TimelineEvent.created_at)
    ).scalars()
    prefixes = tuple(role["timeline"])
    return {
        "reference": nhcx.case_number(case),
        "viewer": member.ref(),
        "status": case.status,
        "family": staff_rules["status_text"].get(case.status, case.status.replace("_", " ")),
        "hospital": estimate.value.get("hospital") if estimate else None,
        "procedure": estimate.value.get("procedure") if estimate else None,
        "figures": figures,
        "preauth": None
        if preauth is None
        else {
            **{
                key: preauth.value.get(key)
                for key in ("status", "preauth_ref", "approved_amount", "conditions", "source_label", "caller_verified")
            },
            **_evidence(preauth),
        },
        "eligibility": None
        if eligibility is None
        else {
            **{
                key: eligibility.value.get(key)
                for key in ("inforce", "documents", "authorization_required", "amount", "text", "source_label")
            },
            **_evidence(eligibility),
        },
        "claim_details": None if details is None else _details_summary(details),
        "preauth_draft": {
            "details_saved": details is not None,
            "in_family_plan": _in_family_plan(session, case),
            "sent": _claim_sent(session, case),
            "can_prepare": bool(role["can_prepare_preauth"]),
        },
        "timeline": [
            {"type": e.type, "title": e.title, "detail": e.detail, "at": e.at}
            for e in events
            if e.type.startswith(prefixes)
        ],
    }


def _details_summary(details: nhcx.ClaimDetails) -> dict[str, Any]:
    return {
        "patient": details.beneficiary.name,
        "member_id": details.beneficiary.member_id,
        "policy_number": details.policy.policy_number,
        "payer": details.policy.payer_name,
        "hospital": details.facility.name,
        "doctor": details.doctor.name,
        "diagnosis": f"{details.treatment.diagnosis_code} {details.treatment.diagnosis_display}",
        "package": f"{details.treatment.package_code} {details.treatment.package_name}",
        "admission": details.treatment.admission,
        "expected_discharge": details.treatment.expected_discharge,
    }


def view_case(session: Session, reference: str, member: StaffMember) -> dict[str, Any]:
    case = find_case(session, reference)
    _record_access(session, case, member, "staff.case_viewed")
    return case_for_staff(session, case, member)


def _record_access(session: Session, case: Case, member: StaffMember, action: str, **extra: Any) -> None:
    append_audit(
        session,
        action=action,
        tool=f"staff:{member.role}",
        on_behalf_of_user_id=case.acting_for_user_id or case.user_id,
        case_id=case.id,
        payload={"staff": member.ref(), "reference": nhcx.case_number(case), **extra},
    )
    seen = session.execute(
        select(TimelineEvent.id).where(
            TimelineEvent.case_id == case.id, TimelineEvent.type == "staff:viewed", TimelineEvent.detail == member.email
        )
    ).first()
    if seen is None:
        add_timeline(session, case, "staff:viewed", f"{member.label} opened this case", member.email)
    session.flush()


# --- the pre-authorisation draft --------------------------------------------------------------------------------


def prepare_preauth_draft(
    session: Session, gateway: ToolGateway, reference: str, member: StaffMember, details: nhcx.ClaimDetails
) -> dict[str, Any]:
    """Save the desk's details and build the NHCX pre-authorisation exactly as it would be sent, without sending it.
    While the plan awaits the family's approval it is re-planned so the approved plan sends this request."""
    if not _role(member)["can_prepare_preauth"]:
        raise StaffError(
            f"The {member.label.lower()} cannot prepare the cashless request; the hospital desk does.", 403
        )
    case = find_case(session, reference)
    if _claim_sent(session, case):
        raise StaffError("The cashless request for this case has already been sent.", 409)
    nhcx.save_details(session, actor=None, case=case, details=details, staff=member.ref())
    if case.status == "awaiting_approval" and get_exchange() is not None:
        try:
            money_sos.replan(session, gateway, case, trigger="nhcx_details_staff")
        except GatewayDenied as denied:
            record_denial(session, denied)
            raise StaffError(str(denied), denied.status) from None
        except money_sos.SosError as error:
            raise StaffError(str(error), error.status) from None
    draft = _draft(session, case, details)
    _record_access(
        session, case, member, "staff.preauth_draft_prepared", conforms=draft["conforms"], amount=draft["amount"]
    )
    add_timeline(
        session,
        case,
        "staff:preauth_draft",
        "Cashless request prepared by the hospital desk",
        "Nothing is sent until you approve it on your phone.",
    )
    session.flush()
    return {"draft": draft, "case": case_for_staff(session, case, member)}


def _draft(session: Session, case: Case, details: nhcx.ClaimDetails) -> dict[str, Any]:
    estimate = _current_facts(session, case).get("estimate")
    if estimate is None:
        raise StaffError("This case has no hospital estimate yet, so there is no amount to request.", 409)
    request = fhir.PreauthRequest(
        case_number=nhcx.case_number(case),
        beneficiary=details.beneficiary,
        policy=details.policy,
        facility=details.facility,
        doctor=details.doctor,
        treatment=details.treatment,
        amount=Decimal(estimate.value["amount"]),
    )
    bundle = fhir.preauth_bundle(request, utcnow())
    issues = profiles.validate_bundle(bundle, fhir.PROFILE.format("ClaimBundle"))
    exchange = get_exchange()
    in_plan = _in_family_plan(session, case)
    return {
        "case_number": request.case_number,
        "amount": estimate.value["amount"],
        "amount_text": estimate.value.get("text"),
        "amount_evidence": _evidence(estimate),
        **_details_summary(details),
        "profile": f"NRCeS ClaimBundle ({profiles.profile_label()})",
        "conforms": not issues,
        "issues": [str(issue) for issue in issues[:10]],
        "exchange": exchange.source_label if exchange else None,
        "sent": False,
        "in_family_plan": in_plan,
        "next_step": "The family approves on their own phone (spoken confirmation and device signature); only then is "
        "it sent to the insurer."
        if in_plan
        else "The family's plan does not send this request yet; it goes over NHCX once their plan is re-made.",
    }
