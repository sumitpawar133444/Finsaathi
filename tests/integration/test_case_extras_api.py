"""What the mobile app needs around a case: voice transcription, photo upload and the live timeline socket."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target, utcnow
from core.config import get_settings
from core.security.lookups import phone_lookup
from core.storage.objects import LocalObjectStore, get_object_store
from db.models import FamilyCircle, FamilyMember, FamilyScope, User, VaultDocument

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."
JPEG = b"\xff\xd8\xff\xe0" + b"synthetic photo of an estimate" * 10


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


@pytest.fixture
def store(tmp_path: Path, client: TestClient) -> LocalObjectStore:
    local = LocalObjectStore(tmp_path / "objects")
    client.app.dependency_overrides[get_object_store] = lambda: local  # type: ignore[attr-defined]
    return local


@pytest.fixture
def fast_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    quick = get_settings().model_copy(update={"case_stream_poll_seconds": 0.05})
    monkeypatch.setattr("saathi_api.routers.case_stream.get_settings", lambda: quick)


def open_sos(client: TestClient, people: dict[str, dict[str, str]]) -> dict[str, Any]:
    response = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


# --- voice ----------------------------------------------------------------------------------------------------


def test_voice_is_transcribed_for_the_user_to_confirm(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    response = client.post(
        "/speech/transcribe",
        headers=people["rahul"],
        files={"audio": ("sos.m4a", b"\x00\x00\x00\x18ftypM4A ", "audio/m4a")},
        data={"language_hint": "hinglish"},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"text": SOS_TEXT, "language": "hinglish", "provider": "mock", "language_code": None}


def test_voice_rejects_other_files_and_empty_recordings(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    other = client.post("/speech/transcribe", headers=people["rahul"], files={"audio": ("a.txt", b"hi", "text/plain")})
    assert other.status_code == 415
    empty = client.post("/speech/transcribe", headers=people["rahul"], files={"audio": ("a.wav", b"", "audio/wav")})
    assert empty.status_code == 422
    assert client.post("/speech/transcribe", files={"audio": ("a.wav", b"x", "audio/wav")}).status_code == 401


# --- photos ---------------------------------------------------------------------------------------------------


def test_a_photo_is_stored_encrypted_in_the_owners_vault(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore, session: Session
) -> None:
    case = open_sos(client, people)
    response = client.post(
        f"/cases/{case['id']}/documents",
        headers=people["rahul"],
        files={"file": ("estimate.jpg", JPEG, "image/jpeg")},
        data={"doc_type": "estimate"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["title"] == "Hospital estimate"

    document = session.execute(select(VaultDocument).where(VaultDocument.doc_type == "estimate")).scalar_one()
    assert str(document.owner_user_id) == people["baba"]["X-Saathi-User"]
    assert str(document.user_id) == people["rahul"]["X-Saathi-User"]
    assert document.tags == [f"case:{case['id']}"]
    on_disk = next((store._root / "cases").rglob("*.jpg")).read_bytes()
    assert JPEG not in on_disk
    assert store.get(document.storage_key) == JPEG

    timeline = client.get(f"/cases/{case['id']}", headers=people["baba"]).json()["timeline"]
    assert {"title": "Hospital estimate added", "detail": "Added by Rahul (son)"}.items() <= timeline[-1].items()


def test_files_must_be_what_they_claim(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore
) -> None:
    case = open_sos(client, people)
    url = f"/cases/{case['id']}/documents"
    disguised = client.post(url, headers=people["rahul"], files={"file": ("x.jpg", b"MZ\x90\x00exe", "image/jpeg")})
    assert disguised.status_code == 415
    text = client.post(url, headers=people["rahul"], files={"file": ("x.txt", b"hello", "text/plain")})
    assert text.status_code == 415
    bad_type = client.post(
        url, headers=people["rahul"], files={"file": ("x.jpg", JPEG, "image/jpeg")}, data={"doc_type": "selfie"}
    )
    assert bad_type.status_code == 422


def test_adding_documents_needs_raise_claim(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore, session: Session
) -> None:
    case = open_sos(client, people)
    session.execute(delete(FamilyScope).where(FamilyScope.scope == "raise_claim"))
    session.commit()
    response = client.post(
        f"/cases/{case['id']}/documents", headers=people["rahul"], files={"file": ("e.jpg", JPEG, "image/jpeg")}
    )
    assert response.status_code == 403
    assert "raise_claim" in response.json()["detail"]


# --- live timeline --------------------------------------------------------------------------------------------


def test_the_stream_sends_the_case_then_each_change(
    client: TestClient, people: dict[str, dict[str, str]], fast_stream: None
) -> None:
    case = open_sos(client, people)
    with client.websocket_connect(f"/ws/cases/{case['id']}", headers=people["baba"]) as stream:
        first = stream.receive_json()
        assert first["type"] == "case"
        assert first["case"]["status"] == "awaiting_approval"
        assert first["case"]["plan"]["gap"] == "30000.00"
        approved = client.post(
            f"/cases/{case['id']}/approve",
            headers=people["rahul"],
            json={"option_id": case["plan"]["recommended_option_id"]},
        )
        assert approved.status_code == 200, approved.text
        SoftDevice(client, people["rahul"]).approve(approved.json()["approval"])
        update = stream.receive_json()
        assert update["case"]["status"] == "actions_submitted"
        assert len(update["case"]["timeline"]) > len(first["case"]["timeline"])


def test_the_stream_accepts_a_signed_in_token(
    client: TestClient, people: dict[str, dict[str, str]], fast_stream: None
) -> None:
    case = open_sos(client, people)
    client.post("/auth/otp/request", json={"phone": "+910000000102"})
    token = client.post("/auth/otp/verify", json={"phone": "+910000000102", "code": "123456"}).json()["access_token"]
    with client.websocket_connect(f"/ws/cases/{case['id']}", headers={"Authorization": f"Bearer {token}"}) as stream:
        assert stream.receive_json()["case"]["id"] == case["id"]


def test_the_stream_refuses_strangers_and_unsigned_callers(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = open_sos(client, people)
    stranger = User(phone="+910000000103", phone_lookup=phone_lookup("+910000000103"), name="Priya Deshmukh")
    session.add(stranger)
    session.commit()
    for headers, code in (({"X-Saathi-User": str(stranger.id)}, 4404), ({}, 4401)):
        with client.websocket_connect(f"/ws/cases/{case['id']}", headers=headers) as stream:
            with pytest.raises(WebSocketDisconnect) as closed:
                stream.receive_json()
            assert closed.value.code == code


def test_revoking_track_case_cuts_the_stream(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, fast_stream: None
) -> None:
    case = open_sos(client, people)
    circle = session.execute(select(FamilyCircle)).scalar_one()
    cousin = User(phone="+910000000103", phone_lookup=phone_lookup("+910000000103"), name="Priya Deshmukh")
    session.add(cousin)
    session.flush()
    member = FamilyMember(circle_id=circle.id, member_user_id=cousin.id, relation="niece", status="active")
    session.add(member)
    session.flush()
    session.add(FamilyScope(member_id=member.id, scope="track_case", granted_at=utcnow()))
    session.commit()

    with client.websocket_connect(f"/ws/cases/{case['id']}", headers={"X-Saathi-User": str(cousin.id)}) as stream:
        assert stream.receive_json()["type"] == "case"
        session.execute(delete(FamilyScope).where(FamilyScope.member_id == member.id))
        session.commit()
        with pytest.raises(WebSocketDisconnect) as closed:
            stream.receive_json()
        assert closed.value.code == 4404
