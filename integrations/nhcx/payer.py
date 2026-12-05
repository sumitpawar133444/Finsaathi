"""A synthetic payer for the offline and local claim exchanges. Not an insurer: it adjudicates from the synthetic
policy fixtures only, and its answers say so.

It reads what a real payer reads: the bundle is checked against the NRCeS profiles (integrations/nhcx/profiles.py)
and the NHCX bundle rules first, and a bundle that fails is refused with an error, not adjudicated. Answers are
profile-compliant collection bundles (ClaimResponseBundle, CoverageEligibilityResponseBundle) that echo the request's
Patient, Organization and Coverage entries, like the published NHCX samples.
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from integrations.nhcx import fhir, profiles
from integrations.nhcx.protocol import (
    ELIGIBILITY_CHECK,
    PREAUTH_SUBMIT,
    STATUS_COMPLETE,
    STATUS_PARTIAL,
    exchange_timestamp,
)
from mcp_servers.fixture import hospital_case_for, policy_of

ADJUDICATION = "http://terminology.hl7.org/CodeSystem/adjudication"
BENEFIT_TYPE = "http://terminology.hl7.org/CodeSystem/benefit-type"
REQUEST_PROFILES = {
    PREAUTH_SUBMIT: fhir.PROFILE.format("ClaimBundle"),
    ELIGIBILITY_CHECK: fhir.PROFILE.format("CoverageEligibilityRequestBundle"),
}
ANSWER_PATHS = {ELIGIBILITY_CHECK: "/v1/coverageeligibility/on_check", PREAUTH_SUBMIT: "/v1/preauth/on_submit"}
# NHCX error codes the documentation names; anything else the local checks find is reported under a local code.
ITEM_ID_MISSING = "PAYR-1027"
PRACTITIONER_ID_MISSING = "PAYR-1083"
PROFILE_ERROR = "LOCAL-FHIR-PROFILE"
RULE_ERROR = "LOCAL-NHCX-RULE"


@dataclass(frozen=True)
class Answer:
    status: str
    workflow_id: str | None
    bundle: dict[str, Any]


@dataclass(frozen=True)
class Refusal:
    code: str
    message: str


def check_request(path: str, bundle: dict[str, Any]) -> Refusal | None:
    """None when the bundle is one a payer can adjudicate; otherwise the first problem, NHCX code first."""
    issues = profiles.validate_bundle(bundle, REQUEST_PROFILES[path])
    rules = _preauth_rules(bundle) if path == PREAUTH_SUBMIT else []
    if rules:
        return rules[0]
    if issues:
        listed = "; ".join(str(i) for i in issues[:5])
        more = f" (+{len(issues) - 5} more)" if len(issues) > 5 else ""
        return Refusal(PROFILE_ERROR, f"NRCeS {profiles.profile_label()}: {listed}{more}")
    return None


def _preauth_rules(bundle: dict[str, Any]) -> list[Refusal]:
    found: list[Refusal] = []
    claims = fhir.resources(bundle, "Claim")
    if not claims:
        return found
    claim = claims[0]
    items = claim.get("item") or []
    if any(not item.get("id") or not item.get("sequence") for item in items):
        found.append(Refusal(ITEM_ID_MISSING, "Every Claim.item needs an element id and a sequence"))
    practitioners = fhir.resources(bundle, "Practitioner")
    if not practitioners or not any(
        i.get("system") == fhir.HPR_SYSTEM and i.get("value") for p in practitioners for i in p.get("identifier") or []
    ):
        found.append(Refusal(PRACTITIONER_ID_MISSING, "The treating practitioner needs an HPR identifier"))
    if sum(1 for i in claim.get("insurance") or [] if i.get("focal") is True) != 1:
        found.append(Refusal(RULE_ERROR, "Exactly one Claim.insurance must be focal"))
    if not any("CLN" in fhir.codes(i.get("type")) for i in claim.get("identifier") or []):
        found.append(Refusal(RULE_ERROR, "Claim.identifier typed CLN (the case number) is missing"))
    nets = Decimal(0)
    for item in items:
        unit = _amount(item.get("unitPrice"))
        quantity = Decimal(str((item.get("quantity") or {}).get("value", 1)))
        net = _amount(item.get("net"))
        if unit is None or net is None or net != (unit * quantity).quantize(Decimal("0.01")):
            found.append(Refusal(RULE_ERROR, f"Claim.item {item.get('sequence')}: net must be unitPrice x quantity"))
        nets += net or Decimal(0)
    total = _amount(claim.get("total"))
    if total is None or total != nets.quantize(Decimal("0.01")):
        found.append(Refusal(RULE_ERROR, "Claim.total must equal the sum of the item nets"))
    return found


def _amount(money: Any) -> Decimal | None:
    if not isinstance(money, dict) or money.get("value") is None:
        return None
    return Decimal(str(money["value"])).quantize(Decimal("0.01"))


def respond(path: str, bundle: dict[str, Any], workflow_id: str | None, now: datetime) -> list[Answer]:
    """The payer's answers, in the order it sends them: acknowledge on 20, then decide on 21 or 23."""
    if path == ELIGIBILITY_CHECK:
        return [Answer(STATUS_COMPLETE, workflow_id, _eligibility_answer(bundle, now))]
    return _preauth_answers(bundle, now)


# --- building answers -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Echo:
    """The request's parties, echoed into the answer under the same fullUrls."""

    entries: list[dict[str, Any]]
    patient: str
    provider: str
    payer: str
    coverage: str | None
    phone: str


def _echo(bundle: dict[str, Any]) -> _Echo:
    kept: list[dict[str, Any]] = []
    refs: dict[str, str] = {}
    phone = ""
    for entry in bundle.get("entry") or []:
        resource = entry.get("resource") or {}
        kind = resource.get("resourceType")
        url = entry.get("fullUrl")
        if kind == "Patient":
            refs["patient"] = url
            mobile = next((str(t["value"]) for t in resource.get("telecom") or [] if t.get("system") == "phone"), "")
            phone = f"+91{mobile}" if len(mobile) == 10 and mobile.isdigit() else mobile
        elif kind == "Organization":
            org_type = (fhir.codes((resource.get("type") or [{}])[0]) or [""])[0]
            refs["provider" if org_type == "prov" else "payer"] = url
        elif kind == "Coverage":
            refs["coverage"] = url
        else:
            continue
        kept.append({"fullUrl": url, "resource": resource})
    if not {"patient", "provider", "payer"} <= refs.keys():
        raise ValueError("the request names no patient, provider or payer")
    return _Echo(kept, refs["patient"], refs["provider"], refs["payer"], refs.get("coverage"), phone)


def _answer_bundle(profile: str, now: datetime, spine: dict[str, Any], echo: _Echo) -> dict[str, Any]:
    return {
        "resourceType": "Bundle",
        "id": str(uuid.uuid4()),
        "meta": {"profile": [fhir.PROFILE.format(profile)]},
        "type": "collection",
        "timestamp": exchange_timestamp(now),
        "entry": [{"fullUrl": f"urn:uuid:{spine['id']}", "resource": spine}, *echo.entries],
    }


def _preauth_answers(bundle: dict[str, Any], now: datetime) -> list[Answer]:
    claim = fhir.resources(bundle, "Claim")[0]
    echo = _echo(bundle)
    case_number = next(
        (str(i["value"]) for i in claim.get("identifier") or [] if "CLN" in fhir.codes(i.get("type"))), ""
    )
    asked = Decimal(str(claim["total"]["value"])).quantize(Decimal("0.01"))
    policy = policy_of(echo.phone)
    admission = hospital_case_for(echo.phone)
    reference = f"SYN-NHCX-PA-{secrets.token_hex(3).upper()}"

    def response(outcome: str, reason: str, disposition: str, benefit: Decimal | None) -> dict[str, Any]:
        submitted = {"category": fhir.concept(ADJUDICATION, "submitted"), "amount": fhir.money(asked)}
        approved = (
            [{"category": fhir.concept(ADJUDICATION, "benefit"), "amount": fhir.money(benefit)}]
            if benefit is not None
            else []
        )
        notes = [f"{c.clause_ref}: {c.text}" for c in policy.clauses] if policy and benefit else []
        return {
            "resourceType": "ClaimResponse",
            "id": str(uuid.uuid4()),
            "meta": {"profile": [fhir.PROFILE.format("ClaimResponse")]},
            "identifier": [{"type": fhir.id_type("CLN"), "value": case_number}],
            "status": "active",
            "type": claim["type"],
            "use": "preauthorization",
            "patient": {"reference": echo.patient},
            "created": exchange_timestamp(now),
            "insurer": {"reference": echo.payer},
            "requestor": {"reference": echo.provider},
            "outcome": outcome,
            "disposition": disposition,
            "preAuthRef": reference,
            "adjudication": [
                {
                    "category": fhir.concept(ADJUDICATION, "status"),
                    "reason": fhir.concept(ADJUDICATION, reason, reason.title()),
                }
            ],
            "item": [{"itemSequence": 1, "adjudication": [submitted, *approved]}],
            "total": [submitted, *approved],
            **(
                {"insurance": [{"sequence": 1, "focal": True, "coverage": {"reference": echo.coverage}}]}
                if echo.coverage
                else {}
            ),
            **({"processNote": [{"number": n, "text": t} for n, t in enumerate(notes, start=1)]} if notes else {}),
        }

    acknowledged = response("queued", "submitted", "Received by the synthetic payer.", None)
    first = Answer(STATUS_PARTIAL, "20", _answer_bundle("ClaimResponseBundle", now, acknowledged, echo))
    if policy is None or admission is None:
        refused = response("error", "rejected", "No active policy for this member at the synthetic payer.", Decimal(0))
        return [first, Answer(STATUS_COMPLETE, "23", _answer_bundle("ClaimResponseBundle", now, refused, echo))]
    amount = min(Decimal(str(admission["cashless_approved"])), asked)
    decided = response("complete", "approved", f"Approved by the synthetic payer under {policy.insurer}.", amount)
    return [first, Answer(STATUS_COMPLETE, "21", _answer_bundle("ClaimResponseBundle", now, decided, echo))]


def _eligibility_answer(bundle: dict[str, Any], now: datetime) -> dict[str, Any]:
    asked = fhir.resources(bundle, "CoverageEligibilityRequest")[0]
    echo = _echo(bundle)
    policy = policy_of(echo.phone)
    items = []
    for item in asked.get("item") or []:
        answer: dict[str, Any] = {
            "productOrService": item["productOrService"],
            "excluded": False,
            "authorizationRequired": True,
            "authorizationSupporting": [
                {"text": "Type: preProcedure", **fhir.concept(fhir.NHCX_SYSTEM + "/document-code", "POI")},
                {"text": "Type: preProcedure", **fhir.concept(fhir.NHCX_SYSTEM + "/document-code", "CER")},
            ],
        }
        if policy is not None:
            answer["benefit"] = [
                {
                    "type": fhir.concept(BENEFIT_TYPE, "benefit", "Benefit"),
                    "allowedMoney": fhir.money(Decimal(str(policy.sum_insured))),
                }
            ]
        items.append(answer)
    insurance: dict[str, Any] = {"inforce": policy is not None}
    if echo.coverage:
        insurance["coverage"] = {"reference": echo.coverage}
    if policy is not None:
        insurance["item"] = items
        if policy.renewal_date:
            insurance["benefitPeriod"] = {"end": policy.renewal_date.isoformat()}
    spine = {
        "resourceType": "CoverageEligibilityResponse",
        "id": str(uuid.uuid4()),
        "meta": {"profile": [fhir.PROFILE.format("CoverageEligibilityResponse")]},
        "status": "active",
        "purpose": asked.get("purpose") or ["validation"],
        "patient": {"reference": echo.patient},
        "created": exchange_timestamp(now),
        "requestor": {"reference": echo.provider},
        "request": {"reference": f"urn:uuid:{asked['id']}"},
        "outcome": "complete",
        "disposition": (
            f"Policy with {policy.insurer} is in force (synthetic payer)."
            if policy is not None
            else "No policy found for this member at the synthetic payer."
        ),
        "insurer": {"reference": echo.payer},
        "insurance": [insurance] if echo.coverage else [],
    }
    return _answer_bundle("CoverageEligibilityResponseBundle", now, spine, echo)
