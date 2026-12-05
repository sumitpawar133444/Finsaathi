"""NRCeS profile checks (G3 fallback): our bundles and the synthetic payer's answers conform; broken ones are caught."""

from __future__ import annotations

import copy
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from integrations.nhcx import fhir, payer, profiles
from integrations.nhcx.protocol import ELIGIBILITY_CHECK, PREAUTH_SUBMIT
from tests.unit.test_nhcx_fhir import DOCTOR, FACILITY, NOW, POLICY, TREATMENT

CLAIM_BUNDLE = fhir.PROFILE.format("ClaimBundle")
BABA = fhir.Beneficiary(
    name="Vasant Deshmukh",
    gender="male",
    birth_date=date(1958, 3, 14),
    member_id="SYN-MEM-0102",
    phone="0000000102",
)


def preauth() -> dict[str, Any]:
    return fhir.preauth_bundle(
        fhir.PreauthRequest(
            case_number="SAATHI-1",
            beneficiary=BABA,
            policy=POLICY,
            facility=FACILITY,
            doctor=DOCTOR,
            treatment=TREATMENT,
            amount=Decimal("160000.00"),
        ),
        NOW,
    )


def eligibility(purpose: Any = "benefits") -> dict[str, Any]:
    return fhir.eligibility_bundle(
        fhir.EligibilityRequest(
            case_number="SAATHI-1",
            purpose=purpose,
            beneficiary=BABA,
            policy=POLICY,
            facility=FACILITY,
            doctor=DOCTOR,
            serviced_date=date(2026, 12, 9),
            package_code="SYN-ORTHO-01",
            package_name="Hip fracture surgery",
        ),
        NOW,
    )


def test_the_digest_comes_from_the_official_package() -> None:
    digest = profiles.digest()
    assert digest["package"] == "ndhm.in" and digest["source"].startswith("https://packages.fhir.org/ndhm.in/")
    assert digest["last_verified"]
    assert CLAIM_BUNDLE in digest["profiles"]


@pytest.mark.parametrize("purpose", ["validation", "benefits", "auth-requirements"])
def test_our_bundles_conform(purpose: Any) -> None:
    assert profiles.validate_bundle(preauth(), CLAIM_BUNDLE) == []
    assert profiles.validate_bundle(eligibility(purpose)) == []


def test_missing_required_elements_and_wrong_fixed_values_are_found() -> None:
    bundle = preauth()
    claim = bundle["entry"][0]["resource"]
    del claim["patient"]
    claim["item"][0].pop("productOrService")
    bundle["type"] = "batch"
    patient = bundle["entry"][1]["resource"]
    patient["name"] = [{"family": "Deshmukh"}]
    found = {str(issue) for issue in profiles.validate_bundle(bundle, CLAIM_BUNDLE)}
    assert "Bundle.entry[0].Claim.patient: required by Claim (1..)" in found
    assert "Bundle.entry[0].Claim.item[0].productOrService: required by Claim (1..)" in found
    assert 'Bundle.type: must be "collection" (ClaimBundle)' in found
    assert "Bundle.entry[1].Patient.name[0].text: required by Patient (1..)" in found


def test_bundle_slices_unknown_profiles_and_duplicates_are_found() -> None:
    bundle = preauth()
    bundle["entry"] = [e for e in bundle["entry"] if e["resource"]["resourceType"] != "Claim"]
    assert [str(i) for i in profiles.validate_bundle(bundle, CLAIM_BUNDLE)] == [
        "Bundle.entry:Claim: needs at least 1 Claim"
    ]
    other = preauth()
    other["entry"][1]["resource"]["meta"]["profile"] = [profiles.NRCES_PREFIX + "Invented"]
    other["entry"].append(copy.deepcopy(other["entry"][2]))
    found = [str(i) for i in profiles.validate_bundle(other, CLAIM_BUNDLE)]
    assert any("does not define" in f for f in found) and "Bundle.entry.fullUrl: must be unique" in found
    assert profiles.validate_bundle(preauth(), fhir.PROFILE.format("CoverageEligibilityRequestBundle")) == [
        profiles.Issue("Bundle.meta.profile", "must declare " + fhir.PROFILE.format("CoverageEligibilityRequestBundle"))
    ]


def test_the_synthetic_payer_answers_with_conforming_bundles() -> None:
    acknowledged, decided = payer.respond(PREAUTH_SUBMIT, preauth(), "12", NOW)
    assert (acknowledged.workflow_id, decided.workflow_id) == ("20", "21")
    for answer in (acknowledged, decided):
        assert profiles.validate_bundle(answer.bundle, fhir.PROFILE.format("ClaimResponseBundle")) == []
    assert fhir.read_claim_response(decided.bundle, "21").approved_amount == Decimal("110000.00")
    (eligible,) = payer.respond(ELIGIBILITY_CHECK, eligibility(), None, NOW)
    assert profiles.validate_bundle(eligible.bundle, fhir.PROFILE.format("CoverageEligibilityResponseBundle")) == []
    assert fhir.read_eligibility_response(eligible.bundle).inforce is True


def test_the_payer_refuses_bundles_that_break_the_rules() -> None:
    assert payer.check_request(PREAUTH_SUBMIT, preauth()) is None
    no_item_id = preauth()
    del no_item_id["entry"][0]["resource"]["item"][0]["id"]
    refusal = payer.check_request(PREAUTH_SUBMIT, no_item_id)
    assert refusal is not None and refusal.code == "PAYR-1027"
    bad_total = preauth()
    bad_total["entry"][0]["resource"]["total"]["value"] = Decimal("1.00")
    refusal = payer.check_request(PREAUTH_SUBMIT, bad_total)
    assert refusal is not None and refusal.code == "LOCAL-NHCX-RULE" and "sum of the item nets" in refusal.message
    no_patient = preauth()
    del no_patient["entry"][0]["resource"]["patient"]
    refusal = payer.check_request(PREAUTH_SUBMIT, no_patient)
    assert refusal is not None and refusal.code == "LOCAL-FHIR-PROFILE" and "ndhm.in 6.5.0" in refusal.message
