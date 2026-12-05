"""The staff agent's tools: look up a case, prepare the pre-authorisation draft. There is no write tool: nothing the
agent can call approves, files, sends or pays; the family approves on their own device (plan §5)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from google.adk.tools.tool_context import ToolContext

from finsaathi_staff.api import Reply, StaffAPI


def staff_token(tool_context: ToolContext, auth_id: str) -> str | None:
    """The staff member's Google access token, which Gemini Enterprise puts in session state under the authorization
    id. TODO(verify): the key is the bare id with google-cloud-aiplatform >= 1.126 (adk-python#3274, Google Cloud blog
    "Bridge Gemini Enterprise and Snowflake with Google ADK"); older runtimes used "temp:<id>", also accepted."""
    state = tool_context.state
    token = state.get(auth_id) or state.get(f"temp:{auth_id}")
    return str(token) if token else None


_NOT_SIGNED_IN = {
    "status": "not_signed_in",
    "message": "Ask them to authorise FinSaathi when Gemini Enterprise prompts them, then try again.",
}


def outcome(reply: Reply) -> dict[str, Any]:
    detail = reply.body.get("detail") if isinstance(reply.body, dict) else None
    if reply.status == 200 and isinstance(reply.body, dict):
        return {"status": "ok", **reply.body}
    if reply.status == 401:
        return {**_NOT_SIGNED_IN, "detail": detail}
    if reply.status == 403:
        return {"status": "not_allowed", "message": detail or "This account may not do that in FinSaathi."}
    if reply.status == 404:
        return {"status": "not_found", "message": detail or "No case has that reference."}
    if reply.status == 409:
        return {"status": "cannot_now", "message": detail}
    if reply.status == 422 and isinstance(detail, list):
        problems = [
            f"{'.'.join(str(p) for p in item.get('loc', [])[1:])}: {item.get('msg')}"
            for item in detail
            if isinstance(item, dict)
        ]
        return {"status": "invalid_details", "problems": problems}
    return {"status": "unavailable", "message": "FinSaathi is not answering right now. Try again in a minute."}


def build_tools(api: StaffAPI, auth_id: str) -> list[Callable[..., dict[str, Any]]]:
    def look_up_case(tool_context: ToolContext, case_reference: str) -> dict[str, Any]:
        """Look up a family's hospital-bill case by the reference the family gave (SAATHI- followed by 20 letters
        and digits). Returns only what this staff member's role may see: figures with their source, source_ref and
        observed_at; the insurer's pre-authorisation and eligibility answers; the hospital details on file; whether a
        pre-authorisation draft exists and was sent; where the family's approval stands; and the case timeline.
        Read figures exactly as given and say where each comes from; never calculate with them."""
        token = staff_token(tool_context, auth_id)
        if token is None:
            return _NOT_SIGNED_IN
        return outcome(api.case(token, case_reference))

    def prepare_preauth_draft(
        tool_context: ToolContext,
        case_reference: str,
        patient_name: str,
        patient_gender: str,
        patient_birth_date: str,
        member_id: str,
        policy_number: str,
        payer_id: str,
        payer_name: str,
        hospital_hfr_id: str,
        hospital_name: str,
        doctor_hpr_id: str,
        doctor_name: str,
        diagnosis_icd10: str,
        diagnosis_text: str,
        package_code: str,
        package_name: str,
        admission_time: str,
        expected_discharge_time: str,
        abha_number: str = "",
        patient_phone: str = "",
        member_id_type: str = "MB",
    ) -> dict[str, Any]:
        """Hospital billing desk only. Save the hospital's details for the cashless pre-authorisation and build the
        NHCX request exactly as it would be sent, checked against the NRCeS ClaimBundle profile. Nothing is sent:
        the family approves on their own phone first. The requested amount is the hospital estimate on the case, not
        something you supply.

        Args:
            case_reference: The family's case reference (SAATHI-...).
            patient_gender: male, female, other or unknown.
            patient_birth_date: YYYY-MM-DD.
            member_id: The insurer's member id on the card.
            payer_id: The insurer's NHCX payer code without @hcx.
            hospital_hfr_id: The hospital's HFR id, for example IN1910000151.
            doctor_hpr_id: The treating doctor's HPR id.
            diagnosis_icd10: ICD-10 code, for example S72.0.
            package_code: The insurer's package or procedure code.
            admission_time: ISO date-time with offset, for example 2026-12-09T02:00:00+05:30.
            expected_discharge_time: ISO date-time with offset.
            abha_number: 14-digit ABHA number, if the patient has one.
            patient_phone: 10-digit mobile number, if given.
            member_id_type: MB for an insurer member id, PMJAY for a PM-JAY id.
        """
        token = staff_token(tool_context, auth_id)
        if token is None:
            return _NOT_SIGNED_IN
        details = {
            "beneficiary": {
                "name": patient_name,
                "gender": patient_gender.strip().lower(),
                "birth_date": patient_birth_date,
                "member_id": member_id,
                "member_id_type": member_id_type.strip().upper() or "MB",
                "abha_number": abha_number.replace("-", "").replace(" ", "") or None,
                "phone": patient_phone.replace(" ", "")[-10:] or None,
            },
            "policy": {"policy_number": policy_number, "payer_id": payer_id, "payer_name": payer_name},
            "facility": {"facility_id": hospital_hfr_id, "name": hospital_name},
            "doctor": {"hpr_id": doctor_hpr_id, "name": doctor_name},
            "treatment": {
                "diagnosis_code": diagnosis_icd10.strip().upper(),
                "diagnosis_display": diagnosis_text,
                "package_code": package_code,
                "package_name": package_name,
                "admission": admission_time,
                "expected_discharge": expected_discharge_time,
            },
        }
        return outcome(api.prepare_preauth_draft(token, case_reference, details))

    return [look_up_case, prepare_preauth_draft]
