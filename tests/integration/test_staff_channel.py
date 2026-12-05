"""Frontline staff in Gemini Enterprise (G6), through the API: a hospital billing desk and an insurer helpline find a
family's case by its reference, see only their role's figures with sources, and the desk prepares the pre-auth draft.
Nothing staff do sends or approves anything: the family's spoken confirmation and device signature still do."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target
from core.config import get_settings
from db.models import Action, ApprovalToken, AuditLog, NHCXMessage
from integrations.nhcx.exchange import set_exchange
from integrations.nhcx.offline import OfflineExchange
from saathi_api.staff_auth import GoogleIdentity, set_staff_verifier

CLIENT_ID = "finsaathi-staff-test.apps.googleusercontent.com"
EMAIL_SCOPE = "https://www.googleapis.com/auth/userinfo.email"
DESK = {"Authorization": "Bearer desk-token"}
HELPLINE = {"Authorization": "Bearer helpline-token"}
SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."
DETAILS = {
    "beneficiary": {
        "name": "Vasant Deshmukh",
        "gender": "male",
        "birth_date": "1958-03-14",
        "member_id": "SYN-MEM-0102",
        "abha_number": "91000000000102",
        "phone": "0000000102",
    },
    "policy": {"policy_number": "SYN-POL-0102", "payer_id": "synthetic-payer", "payer_name": "Synthetic Payer"},
    "facility": {"facility_id": "IN0000000001", "name": "Demo Multispeciality Hospital, Pune (synthetic)"},
    "doctor": {"hpr_id": "71-0000-0000-0001", "name": "Dr. Synthetic Rao"},
    "treatment": {
        "diagnosis_code": "S72.0",
        "diagnosis_display": "Fracture of neck of femur",
        "package_code": "SYN-ORTHO-01",
        "package_name": "Hip fracture surgery",
        "admission": "2026-12-09T02:00:00+05:30",
        "expected_discharge": "2026-12-15T12:00:00+05:30",
    },
}


class FakeGoogle:
    """Stands in for Google's tokeninfo: what each test token would come back as."""

    def __init__(self) -> None:
        def who(email: str, *, client: str = CLIENT_ID, verified: bool = True, scopes: str = EMAIL_SCOPE) -> Any:
            return GoogleIdentity(email, verified, client, frozenset(scopes.split()), 3000)

        self.tokens = {
            "desk-token": who("Desk@Hospital.example"),
            "helpline-token": who("helpline@insurer.example"),
            "other-client-token": who("desk@hospital.example", client="someone-else.apps.googleusercontent.com"),
            "stranger-token": who("stranger@example.com"),
            "unverified-token": who("desk@hospital.example", verified=False),
            "no-email-scope-token": who("desk@hospital.example", scopes="openid"),
        }

    def identify(self, token: str) -> GoogleIdentity | None:
        identity: GoogleIdentity | None = self.tokens.get(token)
        return identity


@pytest.fixture
def staff(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("STAFF_OAUTH_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("SAATHI_STAFF", "desk@hospital.example=hospital_desk, helpline@insurer.example=insurer_helpline")
    get_settings.cache_clear()
    set_staff_verifier(FakeGoogle())
    yield
    set_staff_verifier(None)
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.fixture
def exchange() -> Iterator[OfflineExchange]:
    installed = OfflineExchange(callback_url=None)
    set_exchange(installed)
    yield installed
    set_exchange(None, reset=True)


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def open_sos(client: TestClient, people: dict[str, dict[str, str]]) -> dict[str, Any]:
    response = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def staff_view(client: TestClient, reference: str, headers: dict[str, str]) -> dict[str, Any]:
    response = client.get(f"/staff/cases/{reference}", headers=headers)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def count(session: Session, model: Any) -> int:
    session.expire_all()
    return int(session.execute(select(func.count()).select_from(model)).scalar_one())


# --- what each role sees ----------------------------------------------------------------------------------------


def test_the_desk_sees_its_figures_with_sources_and_nothing_of_the_familys_bank(
    client: TestClient, people: dict[str, dict[str, str]], staff: None, session: Session
) -> None:
    case = open_sos(client, people)
    assert case["reference"].startswith("SAATHI-")
    seen = staff_view(client, case["reference"], DESK)

    assert seen["viewer"] == {
        "email": "desk@hospital.example",
        "role": "hospital_desk",
        "label": "Hospital billing desk",
    }
    assert [f["key"] for f in seen["figures"]] == ["estimate", "cashless_approved", "pay_now"]
    family_facts = {f["key"]: f for f in case["facts"] if not f["superseded"]}
    for figure in seen["figures"]:
        fact = family_facts[figure["key"]]
        assert figure["amount"] == fact["value"]["amount"]
        assert (figure["source"], figure["source_ref"]) == (fact["source"], fact["source_ref"])
        assert figure["observed_at"]
    text = json.dumps(seen)
    for private in ("liquid_balance", "obligations_next_14_days", "gap", "safety_buffer", "pay_now_cap", "options"):
        assert f'"{private}"' not in text, private
    for private in ("liquid_balance", "obligations_next_14_days", "gap"):
        assert f'"{family_facts[private]["value"]["amount"]}"' not in text, private
    assert seen["family"] == "Waiting for the family to approve the plan on their own phone."
    assert seen["preauth_draft"] == {
        "details_saved": False,
        "in_family_plan": False,
        "sent": False,
        "can_prepare": True,
    }
    assert all(e["type"] in ("sos_raised", "staff:viewed") for e in seen["timeline"])

    staff_view(client, case["reference"].lower(), DESK)
    family = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    opened = [e for e in family["timeline"] if e["type"] == "staff:viewed"]
    assert [(e["title"], e["detail"]) for e in opened] == [
        ("Hospital billing desk opened this case", "desk@hospital.example")
    ]
    views = session.execute(select(AuditLog).where(AuditLog.action == "staff.case_viewed")).scalars().all()
    assert [v.tool for v in views] == ["staff:hospital_desk", "staff:hospital_desk"]
    assert all(v.actor_user_id is None and v.payload_hash for v in views)


def test_the_helpline_sees_cover_not_the_familys_share_and_cannot_prepare_a_draft(
    client: TestClient, people: dict[str, dict[str, str]], staff: None, exchange: OfflineExchange
) -> None:
    case = open_sos(client, people)
    seen = staff_view(client, case["reference"], HELPLINE)
    assert [f["key"] for f in seen["figures"]] == ["estimate", "cashless_approved", "sum_insured"]
    assert seen["preauth_draft"]["can_prepare"] is False
    response = client.put(f"/staff/cases/{case['reference']}/preauth-draft", headers=HELPLINE, json=DETAILS)
    assert response.status_code == 403


# --- who may call -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 401),
        ({"Authorization": "Bearer"}, 401),
        ({"Authorization": "Bearer forged-token"}, 401),
        ({"Authorization": "Bearer other-client-token"}, 401),
        ({"Authorization": "Bearer stranger-token"}, 403),
        ({"Authorization": "Bearer unverified-token"}, 403),
        ({"Authorization": "Bearer no-email-scope-token"}, 403),
    ],
)
def test_only_listed_staff_with_a_token_issued_to_finsaathi_get_in(
    client: TestClient, people: dict[str, dict[str, str]], staff: None, headers: dict[str, str], status: int
) -> None:
    case = open_sos(client, people)
    assert client.get(f"/staff/cases/{case['reference']}", headers=headers).status_code == status
    assert (
        client.put(f"/staff/cases/{case['reference']}/preauth-draft", headers=headers, json=DETAILS).status_code
        == status
    )


def test_family_sign_in_does_not_open_staff_routes(
    client: TestClient, people: dict[str, dict[str, str]], staff: None
) -> None:
    case = open_sos(client, people)
    assert client.get(f"/staff/cases/{case['reference']}", headers=people["rahul"]).status_code == 401


def test_staff_access_is_off_until_the_oauth_client_is_configured(
    client: TestClient, people: dict[str, dict[str, str]], staff: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = open_sos(client, people)
    monkeypatch.setenv("STAFF_OAUTH_CLIENT_ID", "")
    get_settings.cache_clear()
    assert client.get(f"/staff/cases/{case['reference']}", headers=DESK).status_code == 503


@pytest.mark.parametrize("reference", ["SAATHI-0000000000000000000F", "SAATHI-123", "not-a-reference"])
def test_unknown_or_malformed_references_find_nothing(
    client: TestClient, people: dict[str, dict[str, str]], staff: None, reference: str
) -> None:
    open_sos(client, people)
    assert client.get(f"/staff/cases/{reference}", headers=DESK).status_code == 404


def test_staff_routes_are_read_and_draft_only(client: TestClient) -> None:
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    staff_routes = {(path, method) for path, ops in paths.items() if path.startswith("/staff") for method in ops}
    assert staff_routes == {
        ("/staff/me", "get"),
        ("/staff/cases/{reference}", "get"),
        ("/staff/cases/{reference}/preauth-draft", "put"),
    }


# --- the pre-authorisation draft --------------------------------------------------------------------------------


def test_the_desk_prepares_a_conforming_draft_that_only_the_familys_approval_sends(
    client: TestClient, people: dict[str, dict[str, str]], staff: None, exchange: OfflineExchange, session: Session
) -> None:
    case = open_sos(client, people)
    estimate = next(f for f in case["facts"] if f["key"] == "estimate" and not f["superseded"])

    response = client.put(f"/staff/cases/{case['reference']}/preauth-draft", headers=DESK, json=DETAILS)
    assert response.status_code == 200, response.text
    draft = response.json()["draft"]
    assert draft["conforms"] is True and draft["issues"] == []
    assert draft["profile"].startswith("NRCeS ClaimBundle (ndhm.in ")
    assert draft["amount"] == estimate["value"]["amount"]
    assert draft["amount_evidence"]["source"] == estimate["source"]
    assert (draft["patient"], draft["policy_number"], draft["sent"], draft["in_family_plan"]) == (
        "Vasant Deshmukh",
        "SYN-POL-0102",
        False,
        True,
    )
    assert response.json()["case"]["preauth_draft"]["details_saved"] is True
    # Prepared, not sent: no action, no approval token, nothing on the exchange.
    assert count(session, Action) == count(session, ApprovalToken) == count(session, NHCXMessage) == 0

    family = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    recommended = next(o for o in family["options"] if o["recommended"])
    assert recommended["writes"][0] == "nhcx.submit_preauth"
    titles = [e["title"] for e in family["timeline"]]
    assert "Cashless request prepared by the hospital desk" in titles
    saved = session.execute(select(AuditLog).where(AuditLog.action == "nhcx.details_saved")).scalar_one()
    assert saved.actor_user_id is None
    assert any(
        (e["detail"] or "").endswith("Hip fracture surgery · by the hospital billing desk") for e in family["timeline"]
    )
    drafted = session.execute(select(AuditLog).where(AuditLog.action == "staff.preauth_draft_prepared")).scalar_one()
    assert drafted.tool == "staff:hospital_desk"

    approval = client.post(
        f"/cases/{case['id']}/approve", headers=people["rahul"], json={"option_id": recommended["id"]}
    ).json()["approval"]
    done = SoftDevice(client, people["rahul"]).approve(approval)["result"]
    assert done["status"] == "actions_submitted"
    sent = session.execute(select(Action).where(Action.tool == "nhcx.submit_preauth")).scalar_one()
    assert sent.status == "completed" and sent.args_redacted["amount"] == draft["amount"]

    again = client.put(f"/staff/cases/{case['reference']}/preauth-draft", headers=DESK, json=DETAILS)
    assert again.status_code == 409
    assert staff_view(client, case["reference"], DESK)["preauth_draft"]["sent"] is True


def test_without_an_exchange_the_draft_is_built_but_not_in_the_familys_plan(
    client: TestClient, people: dict[str, dict[str, str]], staff: None
) -> None:
    case = open_sos(client, people)
    response = client.put(f"/staff/cases/{case['reference']}/preauth-draft", headers=DESK, json=DETAILS)
    assert response.status_code == 200, response.text
    draft = response.json()["draft"]
    assert draft["conforms"] is True and draft["in_family_plan"] is False and draft["exchange"] is None


def test_invalid_details_are_refused_field_by_field(
    client: TestClient, people: dict[str, dict[str, str]], staff: None
) -> None:
    case = open_sos(client, people)
    bad = {**DETAILS, "treatment": {**DETAILS["treatment"], "diagnosis_code": "hip"}}
    response = client.put(f"/staff/cases/{case['reference']}/preauth-draft", headers=DESK, json=bad)
    assert response.status_code == 422
    assert any(item["loc"][-1] == "diagnosis_code" for item in response.json()["detail"])
