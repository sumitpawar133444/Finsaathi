"""Emergency vault (spec §6.4): encrypted documents, owner-only sharing with Family Circle members, revocation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.security.lookups import phone_lookup
from core.storage.objects import LocalObjectStore, get_object_store
from db.models import FamilyMember, User

PNG = b"\x89PNG\r\n\x1a\n" + b"synthetic prescription" * 20


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


@pytest.fixture
def store(tmp_path: Path, client: TestClient, people: dict[str, dict[str, str]]) -> LocalObjectStore:
    local = LocalObjectStore(tmp_path / "objects")
    client.app.dependency_overrides[get_object_store] = lambda: local  # type: ignore[attr-defined]
    return local


def upload(client: TestClient, who: dict[str, str], **form: str) -> Any:
    return client.post(
        "/vault/documents",
        headers=who,
        files={"file": ("rx.png", PNG, "image/png")},
        data={"doc_type": "prescription", **form},
    )


def test_baba_owns_the_seeded_policy_and_rahul_sees_it_shared(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    [mine] = client.get("/vault/documents", headers=people["baba"]).json()
    assert (mine["mine"], mine["owner"]["label"], mine["doc_type"]) == (True, "You", "health_policy")
    assert [s["name"] for s in mine["shared_with"]] == ["Rahul Deshmukh"]
    [shared] = client.get("/vault/documents", headers=people["rahul"]).json()
    assert (shared["mine"], shared["owner"]["label"], shared["shared_with"]) == (False, "Baba", [])
    content = client.get(f"/vault/documents/{shared['id']}/content", headers=people["rahul"])
    assert content.status_code == 200
    assert content.headers["content-type"] == "application/pdf"
    assert content.content.startswith(b"%PDF-")
    assert b"SYNTHETIC DEMO DOCUMENT" in content.content
    assert content.headers["cache-control"] == "no-store"


def test_uploads_are_encrypted_at_rest(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore
) -> None:
    created = upload(client, people["rahul"], title="Rahul's prescription")
    assert created.status_code == 201, created.text
    body = created.json()
    assert (body["title"], body["size_bytes"], body["mine"]) == ("Rahul's prescription", len(PNG), True)
    on_disk = next(store._root.rglob("*.png")).read_bytes()
    assert b"synthetic prescription" not in on_disk
    assert client.get(f"/vault/documents/{body['id']}/content", headers=people["rahul"]).content == PNG


def test_a_member_uploading_for_the_owner_keeps_a_share(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore
) -> None:
    baba_id = people["baba"]["X-Saathi-User"]
    body = upload(client, people["rahul"], owner_user_id=baba_id).json()
    assert body["owner"]["label"] == "Baba" and body["mine"] is False
    owned = {d["id"]: d for d in client.get("/vault/documents", headers=people["baba"]).json()}
    assert [s["name"] for s in owned[body["id"]]["shared_with"]] == ["Rahul Deshmukh"]


def test_only_the_owner_shares_unshares_and_deletes(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore
) -> None:
    [policy] = client.get("/vault/documents", headers=people["baba"]).json()
    rahul_id = people["rahul"]["X-Saathi-User"]
    url = f"/vault/documents/{policy['id']}"
    assert client.delete(url, headers=people["rahul"]).status_code == 403
    assert client.post(f"{url}/share", headers=people["rahul"], json={"member_user_id": rahul_id}).status_code == 403

    after = client.delete(f"{url}/share/{rahul_id}", headers=people["baba"])
    assert after.status_code == 200 and after.json()["shared_with"] == []
    assert client.get("/vault/documents", headers=people["rahul"]).json() == []
    assert client.get(f"{url}/content", headers=people["rahul"]).status_code == 404

    again = client.post(f"{url}/share", headers=people["baba"], json={"member_user_id": rahul_id})
    assert again.status_code == 200 and len(again.json()["shared_with"]) == 1
    assert client.delete(url, headers=people["baba"]).status_code == 204
    assert client.get("/vault/documents", headers=people["baba"]).json() == []


def test_sharing_needs_an_active_circle_member(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    stranger = User(phone="+910000000103", phone_lookup=phone_lookup("+910000000103"), name="Priya Deshmukh")
    session.add(stranger)
    session.commit()
    [policy] = client.get("/vault/documents", headers=people["baba"]).json()
    refused = client.post(
        f"/vault/documents/{policy['id']}/share", headers=people["baba"], json={"member_user_id": str(stranger.id)}
    )
    assert refused.status_code == 422
    assert (
        client.get(f"/vault/documents/{policy['id']}", headers={"X-Saathi-User": str(stranger.id)}).status_code == 404
    )


def test_leaving_the_circle_ends_access_at_once(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    session.execute(update(FamilyMember).values(status="revoked"))
    session.commit()
    assert client.get("/vault/documents", headers=people["rahul"]).json() == []
    assert session.execute(select(FamilyMember)).scalar_one().status == "revoked"


def test_files_must_be_what_they_claim(
    client: TestClient, people: dict[str, dict[str, str]], store: LocalObjectStore
) -> None:
    fake = client.post(
        "/vault/documents",
        headers=people["rahul"],
        files={"file": ("x.png", b"MZ\x90\x00", "image/png")},
        data={"doc_type": "prescription"},
    )
    assert fake.status_code == 415
    assert upload(client, people["rahul"], doc_type="passport").status_code == 422
