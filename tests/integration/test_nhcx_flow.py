"""NHCX on a family Money SOS (G3), end to end through the API with the offline exchange: claim details, eligibility,
the approved pre-authorisation over NHCX, the payer's callbacks mapped into the case, and the ledger."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target
from core.gateway.audit import verify_audit_chain
from core.gateway.gateway import CallContext, GatewayDenied
from core.gateway.registry import default_gateway
from core.orchestrator.playbooks import load_playbooks
from core.security.canonical import payload_hash
from db.models import Action, AuditLog, Case, NHCXCaseDetails, NHCXMessage, User
from integrations.nhcx import offline, payer
from integrations.nhcx.exchange import set_exchange
from integrations.nhcx.offline import PROVIDER_CODE, OfflineExchange
from mcp_servers.fixture import hospital_case_for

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


def save_details(client: TestClient, people: dict[str, dict[str, str]], case_id: str) -> dict[str, Any]:
    response = client.put(f"/cases/{case_id}/nhcx/details", headers=people["rahul"], json=DETAILS)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def approve(client: TestClient, people: dict[str, dict[str, str]], case: dict[str, Any]) -> dict[str, Any]:
    """Approve the recommended option the G4 way: spoken confirmation and a device signature."""
    response = client.post(
        f"/cases/{case['id']}/approve",
        headers=people["rahul"],
        json={"option_id": case["plan"]["recommended_option_id"]},
    )
    assert response.status_code == 200, response.text
    done = SoftDevice(client, people["rahul"]).approve(response.json()["approval"])
    body: dict[str, Any] = done["result"]
    return body


def deliver(client: TestClient, exchange: OfflineExchange) -> list[dict[str, Any]]:
    receipts = []
    for delivery in exchange.drain():
        response = client.post(f"/nhcx{delivery.path}", json=delivery.body)
        assert response.status_code == 202, response.text
        receipts.append(response.json())
    return receipts


def titles(case: dict[str, Any]) -> list[str]:
    return [event["title"] for event in case["timeline"]]


def facts(case: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {fact["key"]: fact for fact in case["facts"] if not fact["superseded"]}


def recommended_writes(case: dict[str, Any]) -> list[str]:
    option = next(o for o in case["options"] if o["recommended"])
    writes: list[str] = option["writes"]
    return writes


# --- without NHCX nothing changes -------------------------------------------------------------------------------


def test_without_claim_details_the_plan_keeps_the_insurer_tool(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange
) -> None:
    case = open_sos(client, people)
    assert recommended_writes(case) == ["insurer.submit_cashless_request", "paytm.create_link", "lender.create_plan"]
    assert (case["plan"]["cashless_approved"], case["plan"]["pay_now"], case["plan"]["gap"]) == (
        "110000.00",
        "20000.00",
        "30000.00",
    )


def test_details_cannot_be_saved_by_someone_else(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange
) -> None:
    case = open_sos(client, people)
    response = client.put(f"/cases/{case['id']}/nhcx/details", headers=people["baba"], json=DETAILS)
    assert response.status_code == 403


# --- the whole journey ------------------------------------------------------------------------------------------


def test_the_cashless_request_goes_over_nhcx_and_the_answer_lands_in_the_case(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange, session: Session
) -> None:
    case = open_sos(client, people)
    case = save_details(client, people, case["id"])
    assert recommended_writes(case) == ["nhcx.submit_preauth", "paytm.create_link", "lender.create_plan"]
    assert case["status"] == "awaiting_approval" and "Plan updated" in titles(case)
    assert sum(1 for o in case["options"] if "superseded" in o["flags"]) == 5
    row = session.execute(select(NHCXCaseDetails)).scalar_one()
    assert row.details["beneficiary"]["abha_number"] == "91000000000102"

    eligibility = client.post(f"/cases/{case['id']}/nhcx/eligibility", headers=people["rahul"], json={})
    assert eligibility.status_code == 202, eligibility.text
    assert eligibility.json()["protocol_status"] == "request.queued"
    (receipt,) = deliver(client, exchange)
    assert receipt["result"] == {
        "sender_code": offline.PAYER_CODE,
        "recipient_code": PROVIDER_CODE,
        "entity_type": "coverageeligibility",
        "protocol_status": "request.queued",
    }
    assert receipt["correlation_id"] == eligibility.json()["correlation_id"]
    case = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    eligible = facts(case)["coverage_eligibility"]
    assert eligible["value"]["inforce"] is True and eligible["value"]["documents"] == ["CER", "POI"]
    assert eligible["source"] == "nhcx-offline"
    assert eligible["value"]["amount"] == facts(case)["sum_insured"]["value"]["amount"]
    assert "Insurer confirmed the policy is in force" in titles(case)

    case = approve(client, people, case)
    assert case["status"] == "actions_submitted"
    actions = session.execute(select(Action).order_by(Action.created_at)).scalars().all()
    assert [a.tool for a in actions] == ["nhcx.submit_preauth", "paytm.create_link", "lender.create_plan"]
    assert actions[0].args_redacted["amount"] == "160000.00" and actions[0].status == "completed"
    assert "Cashless request sent to the insurer over NHCX" in titles(case)

    acknowledged, decided = deliver(client, exchange)
    assert acknowledged["result"]["entity_type"] == decided["result"]["entity_type"] == "preauth"
    case = client.get(f"/cases/{case['id']}", headers=people["baba"]).json()
    assert "Insurer received the cashless request" in titles(case)
    assert "Insurer approved ₹1,10,000" in titles(case)
    cover = facts(case)["cashless_approved"]
    assert cover["source"] == "nhcx-offline" and cover["value"]["amount"] == "110000.00"
    assert cover["value"]["status"] == "approved" and cover["value"]["preauth_ref"].startswith("SYN-NHCX-PA-")
    assert cover["value"]["conditions"]
    # Same amount as planned: the plan stands and nothing is re-planned.
    assert (case["plan"]["cashless_approved"], case["plan"]["pay_now"], case["plan"]["gap"]) == (
        "110000.00",
        "20000.00",
        "30000.00",
    )
    assert case["status"] == "actions_submitted"
    assert case["plan"]["preauth"]["status"] == "approved"
    assert case["plan"]["preauth"]["source_label"] == "Offline exchange (synthetic payer)"
    # The offline exchange has no NHCX signature to check, so nothing it says counts as caller-verified.
    assert case["plan"]["preauth"]["caller_verified"] is False and cover["value"]["caller_verified"] is False


def test_every_message_is_recorded_and_covered_by_the_audit_chain(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange, session: Session
) -> None:
    case = save_details(client, people, open_sos(client, people)["id"])
    client.post(f"/cases/{case['id']}/nhcx/eligibility", headers=people["rahul"], json={"purpose": "validation"})
    deliver(client, exchange)
    approve(client, people, client.get(f"/cases/{case['id']}", headers=people["rahul"]).json())
    deliveries = exchange.drain()
    for delivery in deliveries:
        assert client.post(f"/nhcx{delivery.path}", json=delivery.body).status_code == 202
    # NHCX may deliver twice: the same api_call_id is receipted again but applied once.
    again = client.post(f"/nhcx{deliveries[-1].path}", json=deliveries[-1].body)
    assert again.status_code == 202

    listed = client.get(f"/cases/{case['id']}/nhcx/messages", headers=people["baba"]).json()
    assert [(m["direction"], m["kind"], m["outcome"]) for m in listed] == [
        ("outbound", "eligibility", "request.queued"),
        ("inbound", "eligibility", "in_force"),
        ("outbound", "preauth", "request.queued"),
        ("inbound", "preauth", "acknowledged"),
        ("inbound", "preauth", "approved"),
    ]
    assert [m["workflow_id"] for m in listed][2:] == ["12", "20", "21"]
    assert len({m["api_call_id"] for m in listed}) == 5
    assert listed[2]["correlation_id"] == listed[3]["correlation_id"] == listed[4]["correlation_id"]

    for message in session.execute(select(NHCXMessage)).scalars():
        audit = session.get(AuditLog, message.audit_id)
        assert audit is not None and audit.case_id == message.case_id
        assert audit.action == ("nhcx.sent" if message.direction == "outbound" else "nhcx.received")
        assert audit.payload_hash == payload_hash(
            {
                "api_call_id": message.api_call_id,
                "correlation_id": message.correlation_id,
                "request_id": message.request_id,
                "workflow_id": message.workflow_id,
                "protocol_status": message.protocol_status,
                "sender_code": message.sender_code,
                "recipient_code": message.recipient_code,
                "exchange": message.exchange,
                "kind": message.kind,
                "outcome": message.outcome,
                "error_code": message.error_code,
                "authenticated": message.authenticated,
            }
        )
        assert message.content is not None
    assert verify_audit_chain(session).ok


def test_a_lower_approval_replans_the_gap_through_the_decision_engine(
    client: TestClient,
    people: dict[str, dict[str, str]],
    exchange: OfflineExchange,
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def stingier(phone: str) -> dict[str, Any] | None:
        found = hospital_case_for(phone)
        return {**found, "cashless_approved": "90000.00"} if found else None

    monkeypatch.setattr(payer, "hospital_case_for", stingier)
    case = save_details(client, people, open_sos(client, people)["id"])
    case = approve(client, people, case)
    deliver(client, exchange)
    case = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    assert (case["plan"]["cashless_approved"], case["plan"]["pay_now"], case["plan"]["gap"]) == (
        "90000.00",
        "20000.00",
        "50000.00",
    )
    current = facts(case)
    assert current["gap"]["source"] == "core.decision.money_sos"
    assert current["cashless_approved"]["source"] == "nhcx-offline"
    assert case["status"] == "needs_review" and "Insurer approved ₹90,000" in titles(case)
    live = [o for o in case["options"] if "superseded" not in o["flags"]]
    # The insurer has decided and the payment link exists: neither is offered again.
    assert all(not {"nhcx.submit_preauth", "paytm.create_link"} & set(o["writes"]) for o in live)
    old = [f for f in case["facts"] if f["key"] == "gap" and f["superseded"]]
    assert [f["value"]["amount"] for f in old] == ["30000.00", "30000.00"]


def test_a_rejection_moves_the_whole_estimate_to_the_gap(
    client: TestClient,
    people: dict[str, dict[str, str]],
    exchange: OfflineExchange,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = save_details(client, people, open_sos(client, people)["id"])
    monkeypatch.setattr(payer, "hospital_case_for", lambda phone: None)
    approve(client, people, case)
    deliver(client, exchange)
    case = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    assert "Insurer rejected the cashless request" in titles(case)
    assert (case["plan"]["cashless_approved"], case["plan"]["gap"]) == ("0.00", "140000.00")
    assert case["plan"]["preauth"]["status"] == "rejected"


# --- callbacks that must not touch a case -----------------------------------------------------------------------


def test_a_message_for_another_participant_is_recorded_but_not_applied(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange, session: Session
) -> None:
    case = save_details(client, people, open_sos(client, people)["id"])
    approve(client, people, case)
    exchange.drain()
    body = {
        "type": "ProtocolResponse",
        "x-hcx-sender_code": offline.PAYER_CODE,
        "x-hcx-recipient_code": "someone-else@hcx",
        "x-hcx-api_call_id": str(uuid.uuid4()),
        "x-hcx-correlation_id": str(uuid.uuid4()),
        "x-hcx-status": "response.error",
    }
    assert client.post("/nhcx/v1/preauth/on_submit", json=body).status_code == 202
    stray = session.execute(
        select(NHCXMessage).where(NHCXMessage.api_call_id == body["x-hcx-api_call_id"])
    ).scalar_one()
    assert stray.outcome == "wrong_recipient" and stray.case_id is None


def test_unmatched_and_error_answers_are_kept(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange, session: Session
) -> None:
    case = save_details(client, people, open_sos(client, people)["id"])
    approve(client, people, case)
    acknowledged, _ = exchange.drain()
    request = session.execute(select(NHCXMessage).where(NHCXMessage.direction == "outbound")).scalar_one()

    error = {
        "type": "ProtocolResponse",
        "x-hcx-sender_code": offline.PAYER_CODE,
        "x-hcx-recipient_code": PROVIDER_CODE,
        "x-hcx-api_call_id": str(uuid.uuid4()),
        "x-hcx-correlation_id": request.correlation_id,
        "x-hcx-status": "response.error",
        "x-hcx-error_details": {"code": "PAYR-1083", "message": "Practitioner HPR id missing"},
    }
    assert client.post("/nhcx/v1/preauth/on_submit", json=error).status_code == 202
    row = session.execute(select(NHCXMessage).where(NHCXMessage.api_call_id == error["x-hcx-api_call_id"])).scalar_one()
    assert (row.outcome, row.error_code, row.case_id) == ("error", "PAYR-1083", request.case_id)
    view = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    assert "The insurer could not process the request" in titles(view)

    report = {"correlation_id": request.correlation_id, "message": "delivery to payer failed"}
    receipt = client.post("/nhcx/v1/error", json=report)
    assert receipt.status_code == 202 and receipt.json()["result"]["entity_type"] == "error"

    request.correlation_id = "forgotten"
    session.commit()
    assert client.post(f"/nhcx{acknowledged.path}", json=acknowledged.body).status_code == 202
    kinds = session.execute(select(NHCXMessage.outcome).where(NHCXMessage.direction == "inbound")).scalars().all()
    assert sorted(kind or "" for kind in kinds) == ["error", "error_report", "unmatched"]


def test_the_offline_payer_posts_its_answers_to_our_callbacks_by_itself(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    statuses: list[int] = []

    def post(url: str, body: dict[str, Any]) -> None:
        statuses.append(client.post(url.removeprefix("http://testserver"), json=body).status_code)

    set_exchange(OfflineExchange(callback_url="http://testserver/nhcx", delay_seconds=0.05, post=post))
    case = save_details(client, people, open_sos(client, people)["id"])
    approve(client, people, case)
    deadline = time.monotonic() + 10
    while len(statuses) < 2 and time.monotonic() < deadline:
        time.sleep(0.05)
    assert statuses == [202, 202]
    view = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    assert view["plan"]["preauth"]["status"] == "approved"


def test_callbacks_need_a_configured_exchange_and_a_real_body(client: TestClient) -> None:
    set_exchange(None)
    assert client.post("/nhcx/v1/preauth/on_submit", json={}).status_code == 503
    set_exchange(OfflineExchange(callback_url=None))
    assert client.post("/nhcx/v1/preauth/on_submit", json={"type": "JWEPayload"}).status_code == 400
    assert client.post("/nhcx/v1/preauth/on_submit", json={"payload": "not-a-jwe"}).status_code == 400


# --- the write cannot be reached without the family's approval -------------------------------------------------


def test_the_preauth_write_cannot_bypass_approval(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange, session: Session
) -> None:
    case = save_details(client, people, open_sos(client, people)["id"])
    rahul = session.get(User, uuid.UUID(people["rahul"]["X-Saathi-User"]))
    row = session.get(Case, uuid.UUID(case["id"]))
    assert rahul is not None and row is not None
    playbook = load_playbooks()[row.playbook]
    ctx = CallContext(session, rahul, row, playbook.allowed_tools, purposes=playbook.purposes)
    args = {"amount": "160000.00", "hospital": "Demo Multispeciality Hospital, Pune (synthetic)"}
    with pytest.raises(GatewayDenied) as unapproved:
        default_gateway().invoke("nhcx.submit_preauth", args, ctx)
    assert unapproved.value.code == "approval_required"
    with pytest.raises(GatewayDenied) as keyless:
        default_gateway().invoke("nhcx.submit_preauth", args, CallContext(session, rahul, row, frozenset()))
    assert keyless.value.code == "playbook_scope"
    assert exchange.drain() == []
    assert session.execute(select(NHCXMessage)).first() is None


def test_an_old_option_without_the_nhcx_write_cannot_send_it(
    client: TestClient, people: dict[str, dict[str, str]], exchange: OfflineExchange
) -> None:
    before = open_sos(client, people)
    save_details(client, people, before["id"])
    response = client.post(
        f"/cases/{before['id']}/approve",
        headers=people["rahul"],
        json={"option_id": before["plan"]["recommended_option_id"], "method": "tap"},
    )
    assert response.status_code == 409 and "superseded" in response.text
    assert exchange.drain() == []
