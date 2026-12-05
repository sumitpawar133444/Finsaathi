"""FHIR R4 bundles for the provider side of NHCX, on the NRCeS profiles as the NHCX FHIR reference applies them.

Builders take amounts already decided by `core.decision`; nothing here computes money beyond the profile's own rule
that an item's net is unit price times quantity and the claim total is the sum of the nets. Parsers read the payer's
answers the way the reference says to: outcome together with the claim-level reason, totals by category, items by
sequence, `allowedMoney` as the balance left (not the sum insured).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from integrations.nhcx.protocol import exchange_timestamp

NRCES = "https://nrces.in/ndhm/fhir/r4"
# Resource and Bundle profiles from the NRCeS implementation guide (FHIR package ndhm.in 6.5.0): ClaimBundle and
# CoverageEligibilityRequestBundle are the collection profiles NHCX's Claim and eligibility bundles follow.
PROFILE = NRCES + "/StructureDefinition/{}"
IDENTIFIER_TYPE = NRCES + "/CodeSystem/ndhm-identifier-type-code"
V2_0203 = "http://terminology.hl7.org/CodeSystem/v2-0203"
ORG_TYPE = "http://terminology.hl7.org/CodeSystem/organization-type"
NHCX_SYSTEM = "https://nhcx.abdm.gov.in"
FACILITY_SYSTEM = "https://facility.abdm.gov.in"
IRDAI_SYSTEM = "https://irdai.gov.in"
HPR_SYSTEM = "https://hpr.abdm.gov.in"
ABHA_SYSTEM = "https://healthid.ndhm.gov.in"
ICD10 = "http://hl7.org/fhir/sid/icd-10"
SNOMED = "http://snomed.info/sct"
PROCEDURE_CODES = NRCES + "/CodeSystem/ndhm-procedure-code"
PRODUCT_CODES = NHCX_SYSTEM + "/product-code"
INPATIENT_CARE = "737481003"

EligibilityPurpose = Literal["discovery", "validation", "benefits", "auth-requirements"]
# Identifier types with the displays the NRCeS profiles require (wording from the NHCX FHIR reference).
ID_TYPES = {
    "MB": (V2_0203, "Member Number"),
    "PMJAY": (IDENTIFIER_TYPE, "Pradhan Mantri Jan Aarogya Yojana (PMJAY) ID"),
    "ABHA": (IDENTIFIER_TYPE, "Ayushman Bharat Health Account (ABHA) ID"),
    "NPI": (V2_0203, "National provider identifier"),
    "NIIP": (V2_0203, "National Insurance Payor Identifier (Payor)"),
    "HPIN": (IDENTIFIER_TYPE, "Health Practitioner ID issued by NDHM"),
    "NH": (V2_0203, "National Health Plan Identifier"),
    "CLN": (IDENTIFIER_TYPE, "Claim number"),
}


def id_type(code: str) -> dict[str, Any]:
    system, display = ID_TYPES[code]
    return concept(system, code, display)


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Beneficiary(_Input):
    name: str = Field(min_length=1, max_length=120)
    gender: Literal["male", "female", "other", "unknown"]
    birth_date: date
    member_id: str = Field(min_length=1, max_length=64)
    member_id_type: Literal["MB", "PMJAY"] = "MB"
    abha_number: str | None = Field(default=None, pattern=r"^\d{14}$")
    phone: str | None = Field(default=None, pattern=r"^\d{10}$")


class PolicyRef(_Input):
    policy_number: str = Field(min_length=1, max_length=64)
    payer_id: str = Field(min_length=1, max_length=32, description="NIIP, e.g. the payer code without @hcx")
    payer_name: str = Field(min_length=1, max_length=120)


class Facility(_Input):
    facility_id: str = Field(min_length=1, max_length=32, description="HFR id, e.g. IN1910000151")
    name: str = Field(min_length=1, max_length=160)


class Doctor(_Input):
    hpr_id: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)


class Treatment(_Input):
    diagnosis_code: str = Field(pattern=r"^[A-Z][0-9]{2}(\.[0-9A-Z]{1,4})?$", description="ICD-10")
    diagnosis_display: str = Field(min_length=1, max_length=200)
    package_code: str = Field(min_length=1, max_length=40)
    package_name: str = Field(min_length=1, max_length=200)
    admission: datetime
    expected_discharge: datetime


class PreauthRequest(_Input):
    case_number: str = Field(pattern=r"^[A-Za-z0-9\-.]{1,64}$")
    beneficiary: Beneficiary
    policy: PolicyRef
    facility: Facility
    doctor: Doctor
    treatment: Treatment
    amount: Decimal = Field(gt=0, decimal_places=2)


class EligibilityRequest(_Input):
    case_number: str = Field(pattern=r"^[A-Za-z0-9\-.]{1,64}$")
    purpose: EligibilityPurpose
    beneficiary: Beneficiary
    policy: PolicyRef
    facility: Facility
    # The NRCeS profile makes CoverageEligibilityRequest.enterer mandatory: the doctor asking.
    doctor: Doctor
    serviced_date: date
    package_code: str | None = None
    package_name: str | None = None


def _coding(system: str, code: str, display: str | None = None) -> dict[str, Any]:
    coding = {"system": system, "code": code}
    if display:
        coding["display"] = display
    return coding


def concept(system: str, code: str, display: str | None = None) -> dict[str, Any]:
    return {"coding": [_coding(system, code, display)]}


def money(value: Decimal) -> dict[str, Any]:
    """FHIR Money. Kept as Decimal (never float) until the JWE serialiser writes it as a JSON number."""
    return {"value": value.quantize(Decimal("0.01")), "currency": "INR"}


def _ref(full_url: str) -> dict[str, str]:
    return {"reference": full_url}


@dataclass
class _Refs:
    patient: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    provider: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    payer: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    coverage: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    practitioner: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    procedure: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")
    location: str = field(default_factory=lambda: f"urn:uuid:{uuid.uuid4()}")


def _resource(kind: str, body: dict[str, Any], *, profiled: bool = True) -> dict[str, Any]:
    """A resource on its NRCeS profile; `profiled=False` for those NRCeS does not profile (Location)."""
    meta = {"meta": {"profile": [PROFILE.format(kind)]}} if profiled else {}
    return {"resourceType": kind, "id": str(uuid.uuid4()), **meta, **body}


def _patient(person: Beneficiary) -> dict[str, Any]:
    identifiers = [{"type": id_type(person.member_id_type), "value": person.member_id}]
    if person.abha_number:
        identifiers.append({"system": ABHA_SYSTEM, "type": id_type("ABHA"), "value": person.abha_number})
    body: dict[str, Any] = {
        "identifier": identifiers,
        "name": [{"text": person.name}],
        "gender": person.gender,
        "birthDate": person.birth_date.isoformat(),
    }
    if person.phone:
        body["telecom"] = [{"system": "phone", "value": person.phone, "use": "mobile"}]
    return _resource("Patient", body)


def _provider(facility: Facility) -> dict[str, Any]:
    # TODO(verify): the element table puts the HFR id under https://facility.abdm.gov.in, the sample under
    # https://nhcx.abdm.gov.in; we follow the element table.
    return _resource(
        "Organization",
        {
            "identifier": [{"system": FACILITY_SYSTEM, "type": id_type("NPI"), "value": facility.facility_id}],
            "type": [concept(ORG_TYPE, "prov", "Healthcare Provider")],
            "name": facility.name,
        },
    )


def _payer(policy: PolicyRef) -> dict[str, Any]:
    return _resource(
        "Organization",
        {
            "identifier": [{"system": IRDAI_SYSTEM, "type": id_type("NIIP"), "value": policy.payer_id}],
            "type": [concept(ORG_TYPE, "pay", "Payer")],
            "name": policy.payer_name,
        },
    )


def _coverage(policy: PolicyRef, person: Beneficiary, refs: _Refs) -> dict[str, Any]:
    return _resource(
        "Coverage",
        {
            "identifier": [{"type": id_type("NH"), "value": policy.policy_number}],
            "status": "active",
            "type": concept("http://terminology.hl7.org/CodeSystem/v3-ActCode", "HIP", "health insurance plan policy"),
            "subscriber": _ref(refs.patient),
            "subscriberId": person.member_id,
            "beneficiary": _ref(refs.patient),
            "relationship": concept("http://terminology.hl7.org/CodeSystem/subscriber-relationship", "self"),
            "payor": [_ref(refs.payer)],
        },
    )


def _practitioner(doctor: Doctor) -> dict[str, Any]:
    return _resource(
        "Practitioner",
        {
            "identifier": [{"system": HPR_SYSTEM, "type": id_type("HPIN"), "value": doctor.hpr_id}],
            "name": [{"text": doctor.name}],
        },
    )


def _bundle(bundle_id: str, profile: str, now: datetime, entries: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    return {
        "resourceType": "Bundle",
        "id": bundle_id,
        "meta": {"profile": [PROFILE.format(profile)]},
        "type": "collection",
        "timestamp": exchange_timestamp(now),
        "entry": [{"fullUrl": url, "resource": resource} for url, resource in entries],
    }


def preauth_bundle(request: PreauthRequest, now: datetime) -> dict[str, Any]:
    """The pre-authorisation bundle (workflow 12): one package as one item, the estimate as its price."""
    refs = _Refs()
    treatment = request.treatment
    amount = request.amount
    claim = _resource(
        "Claim",
        {
            "identifier": [
                {
                    "system": NHCX_SYSTEM,
                    "type": id_type("CLN"),
                    "value": request.case_number,
                }
            ],
            "status": "active",
            # TODO(verify): the element table gives claim-type `institutional`; the rules and the sample give
            # SNOMED 737481003, which we send.
            "type": concept(SNOMED, INPATIENT_CARE, "Inpatient care management (procedure)"),
            "use": "preauthorization",
            "patient": _ref(refs.patient),
            "billablePeriod": {
                "start": exchange_timestamp(treatment.admission),
                "end": exchange_timestamp(treatment.expected_discharge),
            },
            "created": exchange_timestamp(now),
            "insurer": _ref(refs.payer),
            "provider": _ref(refs.provider),
            "priority": concept("http://terminology.hl7.org/CodeSystem/processpriority", "normal", "Normal"),
            "careTeam": [
                {
                    "sequence": 1,
                    "provider": _ref(refs.practitioner),
                    "role": concept(
                        "http://terminology.hl7.org/CodeSystem/claimcareteamrole", "primary", "Primary provider"
                    ),
                }
            ],
            "diagnosis": [
                {
                    "sequence": 1,
                    "diagnosisCodeableConcept": concept(ICD10, treatment.diagnosis_code, treatment.diagnosis_display),
                    "type": [
                        concept("http://terminology.hl7.org/CodeSystem/ex-diagnosistype", "admitting", "Admitting")
                    ],
                }
            ],
            "procedure": [
                {
                    "id": "Procedure/1",
                    "sequence": 1,
                    "date": exchange_timestamp(treatment.admission),
                    "procedureCodeableConcept": concept(
                        PROCEDURE_CODES, treatment.package_code, treatment.package_name
                    ),
                }
            ],
            "insurance": [{"sequence": 1, "focal": True, "coverage": _ref(refs.coverage)}],
            "item": [
                {
                    "id": "Item/1",
                    "sequence": 1,
                    "careTeamSequence": [1],
                    "diagnosisSequence": [1],
                    "procedureSequence": [1],
                    "productOrService": concept(PROCEDURE_CODES, treatment.package_code, treatment.package_name),
                    "servicedPeriod": {
                        "start": treatment.admission.date().isoformat(),
                        "end": treatment.expected_discharge.date().isoformat(),
                    },
                    "quantity": {"value": 1},
                    "unitPrice": money(amount),
                    "net": money(amount),
                }
            ],
            "total": money(amount),
        },
    )
    return _bundle(
        request.case_number,
        "ClaimBundle",
        now,
        [
            (f"urn:uuid:{claim['id']}", claim),
            (refs.patient, _patient(request.beneficiary)),
            (refs.provider, _provider(request.facility)),
            (refs.payer, _payer(request.policy)),
            (refs.coverage, _coverage(request.policy, request.beneficiary, refs)),
            (refs.practitioner, _practitioner(request.doctor)),
        ],
    )


def eligibility_bundle(request: EligibilityRequest, now: datetime) -> dict[str, Any]:
    """The CoverageEligibilityRequest bundle: one purpose; an item for benefits and auth-requirements."""
    refs = _Refs()
    body: dict[str, Any] = {
        "identifier": [{"system": NHCX_SYSTEM, "value": request.case_number}],
        "status": "active",
        "priority": concept("http://terminology.hl7.org/CodeSystem/processpriority", "normal", "Normal"),
        "purpose": [request.purpose],
        "patient": _ref(refs.patient),
        "servicedDate": request.serviced_date.isoformat(),
        "created": exchange_timestamp(now),
        "enterer": _ref(refs.practitioner),
        "provider": _ref(refs.provider),
        "insurer": _ref(refs.payer),
        "facility": _ref(refs.location),
    }
    # TODO(verify): the NRCeS profile makes insurance 1..*, while the NHCX reference says discovery omits Coverage;
    # discovery follows NHCX and so fails the profile check of the local exchange.
    if request.purpose != "discovery":
        body["insurance"] = [{"focal": True, "coverage": _ref(refs.coverage)}]
    if request.purpose in ("benefits", "auth-requirements"):
        if not request.package_code:
            raise ValueError(f"{request.purpose} needs the package code")
        body["item"] = [
            {
                "productOrService": concept(PRODUCT_CODES, request.package_code, request.package_name),
                "quantity": {"value": 1},
            }
        ]
    asked = _resource("CoverageEligibilityRequest", body)
    location = _resource(
        "Location", {"name": request.facility.name, "managingOrganization": _ref(refs.provider)}, profiled=False
    )
    entries = [
        (f"urn:uuid:{asked['id']}", asked),
        (refs.patient, _patient(request.beneficiary)),
        (refs.provider, _provider(request.facility)),
        (refs.payer, _payer(request.policy)),
        (refs.location, location),
        (refs.practitioner, _practitioner(request.doctor)),
    ]
    if request.purpose != "discovery":
        entries.append((refs.coverage, _coverage(request.policy, request.beneficiary, refs)))
    return _bundle(request.case_number, "CoverageEligibilityRequestBundle", now, entries)


# ---- reading the payer's answers -------------------------------------------------------------------------------


class FHIRError(ValueError):
    """The bundle is not the answer we can read."""


def resources(bundle: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    if bundle.get("resourceType") != "Bundle":
        raise FHIRError("not a FHIR Bundle")
    found = []
    for entry in bundle.get("entry") or []:
        resource = entry.get("resource") if isinstance(entry, dict) else None
        if isinstance(resource, dict) and resource.get("resourceType") == kind:
            found.append(resource)
    return found


def codes(concept: Any) -> list[str]:
    if not isinstance(concept, dict):
        return []
    return [str(c["code"]).strip() for c in concept.get("coding") or [] if isinstance(c, dict) and c.get("code")]


def _display(concept: Any) -> str | None:
    if not isinstance(concept, dict):
        return None
    for coding in concept.get("coding") or []:
        if isinstance(coding, dict) and coding.get("display"):
            return str(coding["display"])
    return str(concept["text"]) if concept.get("text") else None


def _amount(money: Any) -> Decimal | None:
    if not isinstance(money, dict) or money.get("value") is None:
        return None
    try:
        return Decimal(str(money["value"])).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise FHIRError(f"unreadable amount {money.get('value')!r}") from None


PreauthStatus = Literal["acknowledged", "approved", "rejected", "queried"]

_WORKFLOW_STATUS: dict[str, PreauthStatus] = {
    "20": "acknowledged",
    "21": "approved",
    "22": "approved",
    "23": "rejected",
    "231": "rejected",
    "24": "queried",
    "241": "queried",
}
_REASON_STATUS: dict[str, PreauthStatus] = {
    "submitted": "acknowledged",
    "approved": "approved",
    "rejected": "rejected",
    "cancelled": "rejected",
    "queried": "queried",
}
_OUTCOME_STATUS: dict[str, PreauthStatus] = {"queued": "acknowledged", "error": "rejected", "partial": "queried"}


@dataclass(frozen=True)
class ItemDecision:
    sequence: int
    submitted: Decimal | None
    eligible: Decimal | None
    benefit: Decimal | None
    notes: tuple[str, ...]


@dataclass(frozen=True)
class PreauthDecision:
    status: PreauthStatus
    outcome: str | None
    case_number: str | None
    preauth_ref: str | None
    approved_amount: Decimal | None
    submitted_amount: Decimal | None
    disposition: str | None
    conditions: tuple[str, ...]
    items: tuple[ItemDecision, ...]


def read_claim_response(bundle: dict[str, Any], workflow_id: str | None) -> PreauthDecision:
    responses = resources(bundle, "ClaimResponse")
    if not responses:
        raise FHIRError("no ClaimResponse in the bundle")
    answer = responses[0]
    outcome = str(answer["outcome"]) if answer.get("outcome") else None
    reasons = [
        code.lower() for adjudication in answer.get("adjudication") or [] for code in codes(adjudication.get("reason"))
    ]
    status = next((_REASON_STATUS[r] for r in reasons if r in _REASON_STATUS), None)
    if status is None and workflow_id in _WORKFLOW_STATUS:
        status = _WORKFLOW_STATUS[workflow_id]
    if status is None:
        if outcome is None:
            raise FHIRError("the ClaimResponse says neither outcome, reason nor workflow")
        status = _OUTCOME_STATUS.get(outcome, "approved")

    totals: dict[str, Decimal] = {}
    for total in answer.get("total") or []:
        amount = _amount(total.get("amount"))
        for code in codes(total.get("category")):
            if amount is not None and code not in totals:
                totals[code] = amount

    disposition = str(answer["disposition"]).strip() if answer.get("disposition") else None
    notes: list[str] = []
    items: list[ItemDecision] = []
    for item in answer.get("item") or []:
        by_category: dict[str, Decimal] = {}
        item_notes: list[str] = []
        for adjudication in item.get("adjudication") or []:
            amount = _amount(adjudication.get("amount"))
            for code in codes(adjudication.get("category")):
                if amount is not None:
                    by_category.setdefault(code, amount)
            text = _display(adjudication.get("reason"))
            if text and text.lower() not in _REASON_STATUS:
                item_notes.append(text)
        items.append(
            ItemDecision(
                sequence=int(item.get("itemSequence") or 0),
                submitted=by_category.get("submitted"),
                eligible=by_category.get("eligible"),
                benefit=by_category.get("benefit"),
                notes=tuple(item_notes),
            )
        )
        notes.extend(item_notes)
    for note in answer.get("processNote") or []:
        if isinstance(note, dict) and note.get("text"):
            notes.append(str(note["text"]).strip())
    for error in answer.get("error") or []:
        text = _display(error.get("code")) if isinstance(error, dict) else None
        if text:
            notes.append(text)

    conditions = tuple(dict.fromkeys(n for n in notes if n and n != disposition))
    case_number = next(
        (
            str(i["value"])
            for i in answer.get("identifier") or []
            if isinstance(i, dict) and i.get("value") and "CLN" in codes(i.get("type"))
        ),
        None,
    )
    approved = totals.get("benefit")
    if status == "rejected" and approved is None:
        approved = Decimal("0.00")
    return PreauthDecision(
        status=status,
        outcome=outcome,
        case_number=case_number,
        preauth_ref=str(answer["preAuthRef"]) if answer.get("preAuthRef") else None,
        approved_amount=approved if status in ("approved", "rejected") else None,
        submitted_amount=totals.get("submitted"),
        disposition=disposition,
        conditions=conditions,
        items=tuple(sorted(items, key=lambda i: i.sequence)),
    )


@dataclass(frozen=True)
class Benefit:
    type: str
    allowed: Decimal | None
    used: Decimal | None


@dataclass(frozen=True)
class EligibilityItem:
    codes: tuple[str, ...]
    name: str | None
    excluded: bool | None
    authorization_required: bool | None
    benefits: tuple[Benefit, ...]
    documents: tuple[str, ...]


@dataclass(frozen=True)
class EligibilityDecision:
    outcome: str | None
    inforce: bool | None
    benefit_period: tuple[str | None, str | None]
    disposition: str | None
    items: tuple[EligibilityItem, ...]
    request_reference: str | None

    @property
    def balance_left(self) -> Decimal | None:
        """The remaining wallet as the payer stated it: the first stated `allowedMoney`, never a computed figure."""
        for item in self.items:
            for benefit in item.benefits:
                if benefit.allowed is not None:
                    return benefit.allowed
        return None


def read_eligibility_response(bundle: dict[str, Any]) -> EligibilityDecision:
    responses = resources(bundle, "CoverageEligibilityResponse")
    if not responses:
        raise FHIRError("no CoverageEligibilityResponse in the bundle")
    answer = responses[0]
    insurance = [i for i in answer.get("insurance") or [] if isinstance(i, dict)]
    first = insurance[0] if insurance else {}
    items: list[EligibilityItem] = []
    for block in insurance:
        for item in block.get("item") or []:
            benefits = tuple(
                Benefit(
                    type=(codes(b.get("type")) or ["unknown"])[0],
                    allowed=_amount(b.get("allowedMoney")),
                    used=_amount(b.get("usedMoney")),
                )
                for b in item.get("benefit") or []
                if isinstance(b, dict)
            )
            documents = tuple(
                dict.fromkeys(
                    code for supporting in item.get("authorizationSupporting") or [] for code in codes(supporting)
                )
            )
            items.append(
                EligibilityItem(
                    codes=tuple(codes(item.get("productOrService"))),
                    name=_display(item.get("productOrService")),
                    excluded=item.get("excluded") if isinstance(item.get("excluded"), bool) else None,
                    authorization_required=(
                        item["authorizationRequired"] if isinstance(item.get("authorizationRequired"), bool) else None
                    ),
                    benefits=benefits,
                    documents=documents,
                )
            )
    period = first.get("benefitPeriod") or {}
    request = answer.get("request") or {}
    return EligibilityDecision(
        outcome=str(answer["outcome"]) if answer.get("outcome") else None,
        inforce=first["inforce"] if isinstance(first.get("inforce"), bool) else None,
        benefit_period=(period.get("start"), period.get("end")),
        disposition=str(answer["disposition"]).strip() if answer.get("disposition") else None,
        items=tuple(items),
        request_reference=str(request["reference"]) if isinstance(request, dict) and request.get("reference") else None,
    )
