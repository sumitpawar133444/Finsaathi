"""NHCX FHIR bundles (G3): what we build follows the NHCX FHIR reference; every documented answer shape reads right."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from integrations.nhcx import fhir

NOW = datetime(2026, 12, 9, 2, 10, tzinfo=UTC)
PERSON = fhir.Beneficiary(
    name="Vasant Deshmukh",
    gender="male",
    birth_date=date(1958, 3, 14),
    member_id="SYN-MEM-0102",
    abha_number="91000000000102",
    phone="0000000102",
)
POLICY = fhir.PolicyRef(policy_number="SYN-POL-0102", payer_id="1000003538", payer_name="Synthetic Payer")
FACILITY = fhir.Facility(facility_id="IN0000000001", name="Demo Multispeciality Hospital, Pune (synthetic)")
DOCTOR = fhir.Doctor(hpr_id="71-0000-0000-0001", name="Dr. Synthetic Rao")
TREATMENT = fhir.Treatment(
    diagnosis_code="S72.0",
    diagnosis_display="Fracture of neck of femur",
    package_code="SYN-ORTHO-01",
    package_name="Hip fracture surgery",
    admission=datetime(2026, 12, 9, 2, 0, tzinfo=UTC),
    expected_discharge=datetime(2026, 12, 15, 6, 30, tzinfo=UTC),
)


def _entries(bundle: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    return [e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == kind]


def _codes(concept: dict[str, Any]) -> list[str]:
    return [c["code"] for c in concept["coding"]]


def test_the_preauthorisation_bundle_follows_the_reference() -> None:
    request = fhir.PreauthRequest(
        case_number="SAATHI-0123456789ABCDEF0123",
        beneficiary=PERSON,
        policy=POLICY,
        facility=FACILITY,
        doctor=DOCTOR,
        treatment=TREATMENT,
        amount=Decimal("160000.00"),
    )
    bundle = fhir.preauth_bundle(request, NOW)
    assert bundle["resourceType"] == "Bundle" and bundle["type"] == "collection"
    assert bundle["id"] == request.case_number and bundle["timestamp"] == "2026-12-09T07:40:00+05:30"
    urls = {e["fullUrl"] for e in bundle["entry"]}
    assert len(urls) == len(bundle["entry"])

    (claim,) = _entries(bundle, "Claim")
    assert claim["meta"]["profile"] == ["https://nrces.in/ndhm/fhir/r4/StructureDefinition/Claim"]
    assert claim["use"] == "preauthorization" and claim["status"] == "active"
    (identifier,) = claim["identifier"]
    assert identifier["value"] == request.case_number and _codes(identifier["type"]) == ["CLN"]
    assert _codes(claim["type"]) == ["737481003"] and _codes(claim["priority"]) == ["normal"]
    assert claim["billablePeriod"] == {"start": "2026-12-09T07:30:00+05:30", "end": "2026-12-15T12:00:00+05:30"}
    assert [i for i in claim["insurance"] if i["focal"]] == claim["insurance"] and len(claim["insurance"]) == 1
    (item,) = claim["item"]
    assert item["id"] == "Item/1" and item["sequence"] == 1
    assert item["careTeamSequence"] == [1] and item["diagnosisSequence"] == [1] and item["procedureSequence"] == [1]
    assert item["net"]["value"] == item["unitPrice"]["value"] * item["quantity"]["value"] == 160000.0
    assert claim["total"] == {"value": 160000.0, "currency": "INR"}
    assert _codes(claim["diagnosis"][0]["diagnosisCodeableConcept"]) == ["S72.0"]
    assert claim["diagnosis"][0]["diagnosisCodeableConcept"]["coding"][0]["system"] == fhir.ICD10
    assert _codes(claim["procedure"][0]["procedureCodeableConcept"]) == ["SYN-ORTHO-01"]

    refs = {claim["patient"]["reference"], claim["insurer"]["reference"], claim["provider"]["reference"]}
    assert refs <= urls and claim["insurance"][0]["coverage"]["reference"] in urls
    assert claim["careTeam"][0]["provider"]["reference"] in urls

    (patient,) = _entries(bundle, "Patient")
    assert {_codes(i["type"])[0]: i["value"] for i in patient["identifier"]} == {
        "MB": "SYN-MEM-0102",
        "ABHA": "91000000000102",
    }
    assert patient["telecom"] == [{"system": "phone", "value": "0000000102", "use": "mobile"}]
    provider, payer = _entries(bundle, "Organization")
    assert _codes(provider["type"][0]) == ["prov"] and _codes(provider["identifier"][0]["type"]) == ["NPI"]
    assert provider["identifier"][0]["system"] == "https://facility.abdm.gov.in"
    assert _codes(payer["type"][0]) == ["pay"] and _codes(payer["identifier"][0]["type"]) == ["NIIP"]
    assert payer["identifier"][0] | {"type": None} == {
        "system": "https://irdai.gov.in",
        "type": None,
        "value": "1000003538",
    }
    (coverage,) = _entries(bundle, "Coverage")
    assert coverage["subscriberId"] == "SYN-MEM-0102" and _codes(coverage["type"]) == ["HIP"]
    assert _codes(coverage["identifier"][0]["type"]) == ["NH"]
    (practitioner,) = _entries(bundle, "Practitioner")
    assert _codes(practitioner["identifier"][0]["type"]) == ["HPIN"]


def test_inputs_are_validated_before_anything_is_built() -> None:
    with pytest.raises(ValueError):
        fhir.Beneficiary(name="X", gender="male", birth_date=date(1990, 1, 1), member_id="M", abha_number="123")
    with pytest.raises(ValueError):
        fhir.Treatment.model_validate({**TREATMENT.model_dump(), "diagnosis_code": "hip"})
    with pytest.raises(ValueError):
        fhir.PreauthRequest(
            case_number="bad case/number",
            beneficiary=PERSON,
            policy=POLICY,
            facility=FACILITY,
            doctor=DOCTOR,
            treatment=TREATMENT,
            amount=Decimal("1"),
        )


@pytest.mark.parametrize(
    ("purpose", "has_item", "has_coverage"),
    [("discovery", False, False), ("validation", False, True), ("benefits", True, True)],
)
def test_eligibility_requests_switch_on_purpose(purpose: Any, has_item: bool, has_coverage: bool) -> None:
    request = fhir.EligibilityRequest(
        case_number="SAATHI-1",
        purpose=purpose,
        beneficiary=PERSON,
        policy=POLICY,
        facility=FACILITY,
        doctor=DOCTOR,
        serviced_date=date(2026, 12, 9),
        package_code="SYN-ORTHO-01",
        package_name="Hip fracture surgery",
    )
    bundle = fhir.eligibility_bundle(request, NOW)
    assert bundle["meta"]["profile"] == [fhir.PROFILE.format("CoverageEligibilityRequestBundle")]
    (asked,) = _entries(bundle, "CoverageEligibilityRequest")
    assert asked["purpose"] == [purpose] and asked["servicedDate"] == "2026-12-09"
    assert asked["enterer"]["reference"] in {e["fullUrl"] for e in bundle["entry"]}
    assert ("item" in asked) is has_item
    assert ("insurance" in asked) is has_coverage and bool(_entries(bundle, "Coverage")) is has_coverage
    assert _entries(bundle, "Location")[0]["managingOrganization"]["reference"] == asked["provider"]["reference"]


def test_benefit_questions_need_a_package() -> None:
    request = fhir.EligibilityRequest(
        case_number="SAATHI-1",
        purpose="auth-requirements",
        beneficiary=PERSON,
        policy=POLICY,
        facility=FACILITY,
        doctor=DOCTOR,
        serviced_date=date(2026, 12, 9),
    )
    with pytest.raises(ValueError, match="package"):
        fhir.eligibility_bundle(request, NOW)


# --- reading answers --------------------------------------------------------------------------------------------

ADJ = "http://terminology.hl7.org/CodeSystem/adjudication"


def _claim_response(
    outcome: str | None,
    reason: str | None,
    *,
    benefit: str | None = None,
    item_note: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    response: dict[str, Any] = {
        "resourceType": "ClaimResponse",
        "identifier": [{"type": fhir.concept(fhir.IDENTIFIER_TYPE, "CLN"), "value": "SAATHI-1"}],
        "preAuthRef": "CL/26/0SE000108",
        "disposition": "Approved after the status enquiry.",
        "total": [{"category": fhir.concept(ADJ, "submitted"), "amount": {"value": 160000, "currency": "INR"}}],
        "item": [
            {
                "itemSequence": 1,
                "adjudication": [
                    {"category": fhir.concept(ADJ, "submitted"), "amount": {"value": 160000}},
                    *(
                        [{"category": fhir.concept(ADJ, "reason"), "reason": {"coding": [{"display": item_note}]}}]
                        if item_note
                        else []
                    ),
                ],
            }
        ],
        **extra,
    }
    if outcome:
        response["outcome"] = outcome
    if reason:
        response["adjudication"] = [{"category": fhir.concept(ADJ, "status"), "reason": fhir.concept(ADJ, reason)}]
    if benefit is not None:
        response["total"].append(
            {"id": "MEM/PLAN", "category": fhir.concept(ADJ, "benefit"), "amount": {"value": benefit}}
        )
    return {"resourceType": "Bundle", "type": "collection", "entry": [{"fullUrl": "urn:uuid:1", "resource": response}]}


def test_an_acknowledgement_carries_the_payer_case_number_and_no_amount() -> None:
    decision = fhir.read_claim_response(_claim_response("queued", "submitted"), "20")
    assert decision.status == "acknowledged" and decision.preauth_ref == "CL/26/0SE000108"
    assert decision.approved_amount is None and decision.case_number == "SAATHI-1"


def test_an_approval_reads_the_benefit_total_and_the_conditions() -> None:
    decision = fhir.read_claim_response(
        _claim_response(
            "complete",
            "approved",
            benefit="110000.5",
            item_note="Room rent capped at 1% of sum insured",
            processNote=[{"text": "Implants billed at actuals"}],
        ),
        "21",
    )
    assert decision.status == "approved" and decision.approved_amount == Decimal("110000.50")
    assert decision.submitted_amount == Decimal("160000.00")
    assert decision.conditions == ("Room rent capped at 1% of sum insured", "Implants billed at actuals")
    assert decision.items[0].sequence == 1 and decision.items[0].submitted == Decimal("160000.00")


@pytest.mark.parametrize(
    ("outcome", "reason", "workflow"),
    [("error", "rejected", "23"), ("complete", "cancelled", None), ("complete", "rejected", "21")],
)
def test_rejections_in_every_documented_shape(outcome: str, reason: str, workflow: str | None) -> None:
    decision = fhir.read_claim_response(_claim_response(outcome, reason), workflow)
    assert decision.status == "rejected" and decision.approved_amount == Decimal("0.00")


def test_a_query_carries_the_question_as_a_condition() -> None:
    decision = fhir.read_claim_response(
        _claim_response("partial", "queried", item_note="Send the X-ray report of the left hip"), "24"
    )
    assert decision.status == "queried" and decision.approved_amount is None
    assert decision.conditions == ("Send the X-ray report of the left hip",)


def test_without_a_reason_the_workflow_then_the_outcome_decide() -> None:
    assert fhir.read_claim_response(_claim_response("complete", None, benefit="5"), "23").status == "rejected"
    assert fhir.read_claim_response(_claim_response("queued", None), None).status == "acknowledged"
    assert fhir.read_claim_response(_claim_response("complete", None, benefit="5"), None).status == "approved"
    with pytest.raises(fhir.FHIRError):
        fhir.read_claim_response(_claim_response(None, None), None)
    with pytest.raises(fhir.FHIRError):
        fhir.read_claim_response({"resourceType": "Bundle", "entry": []}, "21")


def test_an_eligibility_answer_gives_cover_left_documents_and_status() -> None:
    bundle = {
        "resourceType": "Bundle",
        "entry": [
            {
                "fullUrl": "urn:uuid:r",
                "resource": {
                    "resourceType": "CoverageEligibilityResponse",
                    "outcome": "complete",
                    "request": {"reference": "urn:uuid:4955a87f"},
                    "disposition": "Policy is in force until 2026-12-31.",
                    "insurance": [
                        {
                            "inforce": True,
                            "benefitPeriod": {"start": "2026-01-01", "end": "2026-12-31"},
                            "item": [
                                {
                                    "authorizationRequired": True,
                                    "productOrService": fhir.concept("x", "SYN-ORTHO-01", "Hip fracture surgery"),
                                    "benefit": [
                                        {
                                            "type": fhir.concept("t", "benefit"),
                                            "allowedMoney": {"value": 485000},
                                            "usedMoney": {"value": 15000},
                                        }
                                    ],
                                    "authorizationSupporting": [
                                        {"text": "Type: preProcedure", **fhir.concept("d", "POI")},
                                        {"text": "Type: preProcedure", **fhir.concept("d", "CER")},
                                    ],
                                }
                            ],
                        }
                    ],
                },
            }
        ],
    }
    answer = fhir.read_eligibility_response(bundle)
    assert answer.inforce is True and answer.outcome == "complete"
    assert answer.balance_left == Decimal("485000.00")
    assert answer.items[0].benefits[0].used == Decimal("15000.00")
    assert answer.items[0].documents == ("POI", "CER") and answer.items[0].codes == ("SYN-ORTHO-01",)
    assert answer.benefit_period == ("2026-01-01", "2026-12-31")
    assert answer.request_reference == "urn:uuid:4955a87f"


def test_a_lean_eligibility_answer_still_reads() -> None:
    bundle = {
        "resourceType": "Bundle",
        "entry": [
            {
                "resource": {
                    "resourceType": "CoverageEligibilityResponse",
                    "outcome": "complete",
                    "insurance": [{"inforce": True, "item": [{"excluded": False, "authorizationRequired": True}]}],
                }
            }
        ],
    }
    answer = fhir.read_eligibility_response(bundle)
    assert answer.balance_left is None and answer.items[0].excluded is False
