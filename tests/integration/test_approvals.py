"""Strict approvals (G4, plan §5). Every rejection the milestone names is here — wrong amount spoken, replayed token,
expired token, token for a different action, a family member approving a parent's money, a write without a token —
and a correct approval executes each action once."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import uuid
from dataclasses import replace
from datetime import timedelta
from typing import Any

import cbor2
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.approvals import service as approvals
from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target, utcnow
from core.gateway.gateway import CallContext, GatewayDenied
from core.gateway.registry import default_gateway
from core.orchestrator.playbooks import load_playbooks
from db.models import Action, ActionIntent, ApprovalRequest, ApprovalToken, AuditLog, Case, User

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def sos(client: TestClient, people: dict[str, dict[str, str]]) -> dict[str, Any]:
    response = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def start(client: TestClient, people: dict[str, dict[str, str]], case: dict[str, Any]) -> dict[str, Any]:
    response = client.post(
        f"/cases/{case['id']}/approve",
        headers=people["rahul"],
        json={"option_id": case["plan"]["recommended_option_id"]},
    )
    assert response.status_code == 200, response.text
    approval: dict[str, Any] = response.json()["approval"]
    return approval


def user(session: Session, people: dict[str, dict[str, str]], name: str) -> User:
    found = session.get(User, uuid.UUID(people[name]["X-Saathi-User"]))
    assert found is not None
    return found


def signed_tokens(
    session: Session, people: dict[str, dict[str, str]], device: SoftDevice, approval: dict[str, Any]
) -> tuple[ApprovalRequest, dict[uuid.UUID, str]]:
    """Run the protocol to the signature in-process, so the test holds the raw tokens the gateway checks."""
    assert device.confirm(approval)["matched"]
    started = device.challenge(approval["id"])
    session.expire_all()
    request = session.get(ApprovalRequest, uuid.UUID(approval["id"]))
    assert request is not None
    tokens = approvals.complete_signature(
        session,
        request,
        user(session, people, "rahul"),
        challenge=started["challenge"],
        device_id=uuid.UUID(device.id),
        signature=device.sign(started["payload"]),
    )
    return request, tokens


def gateway_ctx(session: Session, people: dict[str, dict[str, str]], case_id: str) -> CallContext:
    case = session.get(Case, uuid.UUID(case_id))
    assert case is not None
    playbook = load_playbooks()[case.playbook]
    return CallContext(
        session, user(session, people, "rahul"), case, playbook.allowed_tools, purposes=playbook.purposes
    )


def intent_for(session: Session, request: ApprovalRequest, tool: str) -> ActionIntent:
    return next(i for i in approvals.intents_of(session, request) if i.tool == tool)


# --- the happy path ---------------------------------------------------------------------------------------------


def test_a_correct_approval_executes_each_action_once(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    approval = start(client, people, case)
    assert approval["status"] == "awaiting_kfs" and approval["needs_kfs"] is True
    assert approval["kfs"]["emi"] and approval["kfs"]["annual_rate_pct"]
    assert approval["amounts"] == ["20000.00", "30000.00", "160000.00"]
    assert [i["action"] for i in approval["intents"]] == ["file_claim", "send_payment_link", "accept_loan"]
    assert "₹1,60,000" in approval["read_back"] and "₹30,000" in approval["read_back"]
    assert "for Baba" in approval["read_back"]
    assert session.execute(select(func.count()).select_from(Action)).scalar_one() == 0

    device = SoftDevice(client, people["rahul"])
    done = device.approve(approval, "Haan, approve. 1,60,000, 20,000 aur 30,000")
    assert done["status"] == "executed" and done["result"]["status"] == "actions_submitted"
    actions = session.execute(select(Action).order_by(Action.created_at)).scalars().all()
    assert [a.tool for a in actions] == ["insurer.submit_cashless_request", "paytm.create_link", "lender.create_plan"]
    tokens = session.execute(select(ApprovalToken)).scalars().all()
    assert {a.approval_token_id for a in actions} == {t.id for t in tokens}
    assert all(t.used_at is not None for t in tokens)
    logged = session.execute(select(AuditLog.action).where(AuditLog.action.like("approval.%"))).scalars().all()
    assert {"approval.prepared", "approval.kfs_acknowledged", "approval.spoken", "approval.signed"} <= set(logged)
    assert "approval.executed" in logged and "approval.device_registered" in logged
    stored = session.get(ApprovalRequest, uuid.UUID(approval["id"]))
    assert stored is not None and stored.transcript_sha256 and stored.signature_sha256
    assert stored.signed_by_user_id == user(session, people, "rahul").id

    # Approving the same plan again runs nothing twice: the gateway's idempotency keys replay the first results.
    again = start(client, people, client.get(f"/cases/{case['id']}", headers=people["rahul"]).json())
    device.approve(again)
    assert session.execute(select(func.count()).select_from(Action)).scalar_one() == 3


def test_a_signature_cannot_be_replayed(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    approval = start(client, people, sos(client, people))
    device = SoftDevice(client, people["rahul"])
    device.confirm(approval)
    started = device.challenge(approval["id"])
    device.signature(approval["id"], started)
    replayed = device.signature(approval["id"], started, expect=409)
    assert replayed["detail"]["code"] == "approval_state"


# --- the six rejections -----------------------------------------------------------------------------------------


def test_a_wrong_amount_spoken_is_rejected(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    approval = start(client, people, sos(client, people))
    device = SoftDevice(client, people["rahul"])
    wrong = device.confirm(approval, "haan approve 1,60,000, 20,000 aur 25,000")
    assert wrong["matched"] is False and wrong["missing"] == ["30000.00"] and wrong["extra"] == ["25000.00"]
    assert wrong["approval"]["status"] == "awaiting_spoken"
    refused = client.post(
        f"/approvals/{approval['id']}/challenge", headers=people["rahul"], json={"device_id": device.id}
    )
    assert refused.status_code == 409
    latest = wrong["approval"]
    for text in ("approve", "nahi, approve mat karo 1,60,000 20,000 30,000", "1,60,000 20,000 30,000", "haan"):
        attempt = device.confirm(latest, text)
        assert attempt["matched"] is False
        latest = attempt["approval"]
    final = client.get(f"/approvals/{approval['id']}", headers=people["rahul"]).json()
    assert final["status"] == "cancelled"
    assert session.execute(select(func.count()).select_from(Action)).scalar_one() == 0


def test_a_replayed_token_is_rejected(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    case = sos(client, people)
    request, tokens = signed_tokens(session, people, SoftDevice(client, people["rahul"]), start(client, people, case))
    intent = intent_for(session, request, "paytm.create_link")
    ctx = gateway_ctx(session, people, case["id"])
    approvals.invoke_intent(default_gateway(), ctx, intent, tokens)
    with pytest.raises(GatewayDenied) as replayed:
        approvals.invoke_intent(default_gateway(), ctx, intent, tokens)
    assert replayed.value.code == "approval_token_used"


def test_an_expired_token_is_rejected(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    case = sos(client, people)
    request, tokens = signed_tokens(session, people, SoftDevice(client, people["rahul"]), start(client, people, case))
    get_clock().travel_to(utcnow() + timedelta(seconds=121), freeze=True)
    with pytest.raises(GatewayDenied) as expired:
        approvals.invoke_intent(
            default_gateway(),
            gateway_ctx(session, people, case["id"]),
            intent_for(session, request, "paytm.create_link"),
            tokens,
        )
    assert expired.value.code == "approval_token_expired"


def test_a_token_for_a_different_action_is_rejected(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    request, tokens = signed_tokens(session, people, SoftDevice(client, people["rahul"]), start(client, people, case))
    link, loan = intent_for(session, request, "paytm.create_link"), intent_for(session, request, "lender.create_plan")
    ctx = gateway_ctx(session, people, case["id"])
    with pytest.raises(GatewayDenied) as other_tool:
        default_gateway().invoke(
            loan.tool, loan.args, replace(ctx, idempotency_key=loan.idempotency_key, approval_token=tokens[link.id])
        )
    assert other_tool.value.code == "approval_intent_mismatch"
    with pytest.raises(GatewayDenied) as other_amount:
        default_gateway().invoke(
            link.tool,
            {**link.args, "amount": "25000.00"},
            replace(ctx, idempotency_key=link.idempotency_key, approval_token=tokens[link.id]),
        )
    assert other_amount.value.code == "approval_intent_mismatch"
    # Neither attempt used the token up: the approved action itself still runs.
    assert not approvals.invoke_intent(default_gateway(), ctx, link, tokens).replayed


def test_a_family_member_cannot_approve_a_parents_money(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case_id = sos(client, people)["id"]
    case = session.get(Case, uuid.UUID(case_id))
    assert case is not None
    rahul, baba = user(session, people, "rahul"), user(session, people, "baba")
    tools = {"paytm.debit_owner_account": default_gateway().spec("paytm.debit_owner_account")}
    request = approvals.prepare(
        session,
        {k: v for k, v in tools.items() if v},
        actor=rahul,
        case=case,
        kind="money_sos",
        writes=[
            approvals.PlannedWrite(
                "paytm.debit_owner_account",
                {"amount": "20000.00", "payee": "hospital", "purpose": "Hospital deposit"},
                f"{case.id}:owner-debit",
            )
        ],
    )
    session.commit()
    assert request.required_approver_user_id == baba.id
    device = SoftDevice(client, people["rahul"])
    spoken = client.post(
        f"/approvals/{request.id}/spoken", headers=people["rahul"], json={"transcript": "haan approve 20,000"}
    )
    assert spoken.status_code == 403 and spoken.json()["detail"]["code"] == "approver_mismatch"
    challenge = client.post(
        f"/approvals/{request.id}/challenge", headers=people["rahul"], json={"device_id": device.id}
    )
    assert challenge.status_code == 403
    signed = client.post(
        f"/approvals/{request.id}/signature",
        headers=people["rahul"],
        json={"device_id": device.id, "challenge": "x" * 43, "signature": device.sign(base64.b64encode(b"x").decode())},
    )
    assert signed.status_code == 403
    session.expire_all()
    refused = session.execute(select(AuditLog).where(AuditLog.action == "approval.refused")).scalars().all()
    assert refused and refused[-1].actor_user_id == rahul.id
    # And the gateway never lets a member move the owner's money, approval or not.
    playbook = load_playbooks()[case.playbook]
    with pytest.raises(GatewayDenied) as denied:
        default_gateway().invoke(
            "paytm.debit_owner_account",
            {"amount": "20000.00", "payee": "hospital", "purpose": "Hospital deposit"},
            CallContext(
                session,
                rahul,
                case,
                frozenset({*playbook.allowed_tools, "paytm.debit_owner_account"}),
                idempotency_key="k",
                approval_token="anything",
            ),
        )
    assert denied.value.code == "family_scope"


def test_a_write_without_a_token_is_rejected(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    ctx = gateway_ctx(session, people, case["id"])
    args = {"amount": "20000.00", "payee": "hospital", "purpose": "Hospital deposit: your share"}
    with pytest.raises(GatewayDenied) as missing:
        default_gateway().invoke("paytm.create_link", args, replace(ctx, idempotency_key="k-1"))
    assert missing.value.code == "approval_required"
    with pytest.raises(GatewayDenied) as forged:
        default_gateway().invoke(
            "paytm.create_link", args, replace(ctx, idempotency_key="k-1", approval_token="forged")
        )
    assert forged.value.code == "approval_token_invalid"
    with pytest.raises(GatewayDenied) as keyless:
        default_gateway().invoke("paytm.create_link", args, replace(ctx, approval_token="forged"))
    assert keyless.value.code == "idempotency_key_required"


# --- the protocol's other guards --------------------------------------------------------------------------------


def test_the_kfs_comes_before_the_spoken_confirmation(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    approval = start(client, people, sos(client, people))
    early = client.post(
        f"/approvals/{approval['id']}/spoken", headers=people["rahul"], json={"transcript": "haan approve 1,60,000"}
    )
    assert early.status_code == 409 and early.json()["detail"]["code"] == "kfs_required"


def test_device_keys_must_prove_themselves(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    def started(platform: str = "android") -> dict[str, Any]:
        body: dict[str, Any] = client.post(
            "/approvals/devices/challenge", headers=people["rahul"], json={"platform": platform}
        ).json()
        return body

    key = ec.generate_private_key(ec.SECP256R1())
    spki = base64.b64encode(
        key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    ).decode()
    challenge = started()
    wrong_proof = base64.b64encode(key.sign(b"something else", ec.ECDSA(hashes.SHA256()))).decode()
    body = {"platform": "android", "challenge": challenge["challenge"], "public_key": spki, "proof": wrong_proof}
    assert client.post("/approvals/devices", headers=people["rahul"], json=body).status_code == 401

    rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rsa_spki = base64.b64encode(
        rsa_key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    ).decode()
    challenge = started()
    proof = base64.b64encode(rsa_key.sign(base64.b64decode(challenge["payload"]), _pkcs1(), hashes.SHA256())).decode()
    body = {"platform": "android", "challenge": challenge["challenge"], "public_key": rsa_spki, "proof": proof}
    assert client.post("/approvals/devices", headers=people["rahul"], json=body).status_code == 400

    challenge = started("ios")
    good = base64.b64encode(key.sign(base64.b64decode(challenge["payload"]), ec.ECDSA(hashes.SHA256()))).decode()
    point = base64.b64encode(
        key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    ).decode()
    body = {"platform": "ios", "challenge": challenge["challenge"], "public_key": point, "proof": good}
    assert client.post("/approvals/devices", headers=people["rahul"], json=body).status_code == 201
    assert client.post("/approvals/devices", headers=people["rahul"], json=body).status_code == 409


def _pkcs1() -> Any:
    from cryptography.hazmat.primitives.asymmetric import padding

    return padding.PKCS1v15()


def test_someone_elses_device_cannot_sign(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    approval = start(client, people, sos(client, people))
    SoftDevice(client, people["rahul"]).confirm(approval)
    babas = SoftDevice(client, people["baba"])
    refused = client.post(
        f"/approvals/{approval['id']}/challenge", headers=people["rahul"], json={"device_id": babas.id}
    )
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "device_mismatch"


# --- passkeys on the web ----------------------------------------------------------------------------------------

ORIGIN = "http://localhost:5180"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64url(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class SoftPasskey:
    """A software WebAuthn authenticator: "none" attestation, ES256, user verified."""

    def __init__(self) -> None:
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.credential_id = os.urandom(16)
        self.rp_hash = hashlib.sha256(b"localhost").digest()
        self.count = 0

    def create(self, options: dict[str, Any]) -> dict[str, Any]:
        numbers = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: numbers.x.to_bytes(32, "big"), -3: numbers.y.to_bytes(32, "big")})
        auth_data = (
            self.rp_hash
            + bytes([0x45])
            + self.count.to_bytes(4, "big")
            + bytes(16)
            + len(self.credential_id).to_bytes(2, "big")
            + self.credential_id
            + cose
        )
        client_data = json.dumps(
            {"type": "webauthn.create", "challenge": options["challenge"], "origin": ORIGIN, "crossOrigin": False}
        ).encode()
        return {
            "id": _b64url(self.credential_id),
            "rawId": _b64url(self.credential_id),
            "type": "public-key",
            "response": {
                "clientDataJSON": _b64url(client_data),
                "attestationObject": _b64url(cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})),
                "transports": ["internal"],
            },
            "clientExtensionResults": {},
            "authenticatorAttachment": "platform",
        }

    def get(self, options: dict[str, Any]) -> dict[str, Any]:
        self.count += 1
        auth_data = self.rp_hash + bytes([0x05]) + self.count.to_bytes(4, "big")
        client_data = json.dumps(
            {"type": "webauthn.get", "challenge": options["challenge"], "origin": ORIGIN, "crossOrigin": False}
        ).encode()
        signature = self.key.sign(auth_data + hashlib.sha256(client_data).digest(), ec.ECDSA(hashes.SHA256()))
        return {
            "id": _b64url(self.credential_id),
            "rawId": _b64url(self.credential_id),
            "type": "public-key",
            "response": {
                "clientDataJSON": _b64url(client_data),
                "authenticatorData": _b64url(auth_data),
                "signature": _b64url(signature),
            },
            "clientExtensionResults": {},
        }


def test_a_passkey_approves_on_the_web(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    passkey = SoftPasskey()
    started = client.post("/approvals/devices/challenge", headers=people["rahul"], json={"platform": "web"}).json()
    assert started["webauthn"]["authenticatorSelection"]["userVerification"] == "required"
    registered = client.post(
        "/approvals/devices",
        headers=people["rahul"],
        json={"platform": "web", "challenge": started["challenge"], "credential": passkey.create(started["webauthn"])},
    )
    assert registered.status_code == 201, registered.text
    device_id = registered.json()["id"]

    approval = start(client, people, sos(client, people))
    client.post(f"/approvals/{approval['id']}/kfs", headers=people["rahul"], json={})
    assert client.post(
        f"/approvals/{approval['id']}/spoken",
        headers=people["rahul"],
        json={"transcript": "हाँ, मंज़ूर है। एक लाख साठ हज़ार, बीस हज़ार और तीस हज़ार"},
    ).json()["matched"]
    sign = client.post(
        f"/approvals/{approval['id']}/challenge", headers=people["rahul"], json={"device_id": device_id}
    ).json()
    # The passkey signs SHA-256 of the same payload a phone key signs.
    assert _unb64url(sign["webauthn"]["challenge"]) == hashlib.sha256(base64.b64decode(sign["payload"])).digest()
    done = client.post(
        f"/approvals/{approval['id']}/signature",
        headers=people["rahul"],
        json={"device_id": device_id, "challenge": sign["challenge"], "credential": passkey.get(sign["webauthn"])},
    )
    assert done.status_code == 200, done.text
    assert done.json()["result"]["status"] == "actions_submitted"
    assert session.execute(select(func.count()).select_from(Action)).scalar_one() == 3


def test_a_tampered_passkey_assertion_is_refused(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    passkey = SoftPasskey()
    started = client.post("/approvals/devices/challenge", headers=people["rahul"], json={"platform": "web"}).json()
    device_id = client.post(
        "/approvals/devices",
        headers=people["rahul"],
        json={"platform": "web", "challenge": started["challenge"], "credential": passkey.create(started["webauthn"])},
    ).json()["id"]
    approval = start(client, people, sos(client, people))
    SoftDevice(client, people["rahul"]).confirm(approval)
    sign = client.post(
        f"/approvals/{approval['id']}/challenge", headers=people["rahul"], json={"device_id": device_id}
    ).json()
    forged = passkey.get({"challenge": _b64url(os.urandom(32))})
    refused = client.post(
        f"/approvals/{approval['id']}/signature",
        headers=people["rahul"],
        json={"device_id": device_id, "challenge": sign["challenge"], "credential": forged},
    )
    assert refused.status_code == 401
