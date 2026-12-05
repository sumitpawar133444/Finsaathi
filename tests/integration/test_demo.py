""" "Try the demo" (G7): each visitor's own synthetic family, signed in, isolated from other visitors, linked to AA
sandbox test accounts, and deleted at expiry."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, utcnow
from core.config import get_settings
from core.demo.phones import demo_phone, fixture_phone, is_synthetic, workspace_of
from core.storage.objects import get_object_store
from db.models import AAConsent, DemoWorkspace, User
from integrations.aa.factory import set_aa_provider
from integrations.aa.provider import ConsentHandle, ConsentRequest
from mcp_servers.fixture import hospital_case_for, person_key
from saathi_api import demo

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


@pytest.fixture
def demo_on(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def start(client: TestClient, **body: Any) -> dict[str, Any]:
    response = client.post("/demo/start", json=body)
    assert response.status_code == 201, response.text
    started: dict[str, Any] = response.json()
    return started


def bearer(started: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {started['access_token']}"}


def test_demo_numbers_stay_in_the_invalid_range_and_map_back_to_their_persona() -> None:
    phone = demo_phone("+910000000102", 48213)
    assert phone == "+910948213102" and is_synthetic(phone) and workspace_of(phone) == 48213
    assert fixture_phone(phone) == "+910000000102" and fixture_phone("+919876543210") == "+919876543210"
    assert person_key(phone) == "baba" and hospital_case_for(phone) is not None
    with pytest.raises(ValueError):
        demo_phone("+919876543210", 1)


def test_the_demo_is_off_unless_turned_on(client: TestClient) -> None:
    assert client.get("/demo/available").json() == {"enabled": False}
    response = client.post("/demo/start", json={})
    assert response.status_code == 404 and response.json()["detail"]["code"] == "demo_off"


def test_a_visitor_gets_their_own_family_signed_in_as_rahul(
    client: TestClient, demo_on: None, session: Session
) -> None:
    assert client.get("/demo/available").json() == {"enabled": True}
    started = start(client, language="hi")
    assert started["user"]["name"] == "Rahul Deshmukh" and started["user"]["language"] == "hi"
    assert started["refresh_token"] and started["token_type"] == "bearer"
    view = started["demo"]
    assert view["you"] == "rahul" and view["aa_mode"] == "synthetic"
    assert view["aa_label"] == "Synthetic bank data (AA sandbox not connected)"
    assert [(p["key"], p["name"], p["is_you"], p["aa_sandbox"]) for p in view["people"]] == [
        ("rahul", "Rahul Deshmukh", True, None),
        ("baba", "Vasant Deshmukh", False, None),
    ]
    assert client.get("/me", headers=bearer(started)).json()["name"] == "Rahul Deshmukh"
    assert client.get("/demo", headers=bearer(started)).json()["workspace"] == view["workspace"]
    workspace = session.execute(select(DemoWorkspace)).scalar_one()
    people = [session.get(User, uuid.UUID(i)) for i in workspace.people.values()]
    assert all(p is not None and workspace_of(p.phone) == workspace.number for p in people)
    assert client.get("/aa/consents", headers=bearer(started)).json()


def test_the_website_gets_the_refresh_token_as_a_cookie_only(client: TestClient, demo_on: None) -> None:
    response = client.post("/demo/start", json={}, headers={"X-Saathi-Client": "web"})
    assert response.status_code == 201
    assert response.json()["refresh_token"] is None and "saathi_refresh" in response.cookies


def test_visitors_never_see_each_others_cases(client: TestClient, demo_on: None) -> None:
    first, second = start(client), start(client)
    assert first["demo"]["workspace"] != second["demo"]["workspace"]
    baba = client.post("/demo/switch", headers=bearer(first), json={"person": "baba"}).json()["user"]
    case = client.post("/cases", headers=bearer(first), json={"text": SOS_TEXT, "acting_for_user_id": baba["id"]})
    assert case.status_code == 201, case.text
    plan = case.json()["plan"]
    # The mock hospital and insurer recognised Baba through his demo number.
    assert plan["estimate"] == "160000.00" and plan["cashless_approved"] == "110000.00"
    assert client.get("/cases", headers=bearer(second)).json() == []
    assert client.get(f"/cases/{case.json()['id']}", headers=bearer(second)).status_code == 404


def test_switching_person_signs_in_as_someone_in_the_same_family(client: TestClient, demo_on: None) -> None:
    started = start(client)
    switched = client.post("/demo/switch", headers=bearer(started), json={"person": "baba"})
    assert switched.status_code == 200, switched.text
    body = switched.json()
    assert body["user"]["name"] == "Vasant Deshmukh" and body["demo"]["you"] == "baba"
    assert client.get("/demo", headers=bearer(body)).json()["you"] == "baba"
    missing = client.post("/demo/switch", headers=bearer(started), json={"person": "aai"})
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "no_such_person"


def test_people_outside_a_demo_family_have_no_demo(client: TestClient, demo_on: None) -> None:
    users = client.post("/dev/seed/rahul").json()["users"]
    headers = {"X-Saathi-User": users["rahul"]}
    assert client.get("/demo", headers=headers).status_code == 404
    assert client.post("/demo/switch", headers=headers, json={"person": "baba"}).status_code == 404


def test_expired_families_are_deleted_with_their_files(client: TestClient, demo_on: None, session: Session) -> None:
    old = start(client)
    workspace = session.execute(select(DemoWorkspace)).scalar_one()
    ids, keys = list(workspace.people.values()), list(workspace.storage_keys)
    assert keys and all(key.startswith(f"demo/w{workspace.number:05d}/") for key in keys)
    assert get_object_store().get(keys[0])
    get_clock().travel_to(utcnow() + timedelta(hours=25))
    start(client)
    session.expire_all()
    assert all(session.get(User, uuid.UUID(i)) is None for i in ids)
    assert len(session.execute(select(DemoWorkspace)).scalars().all()) == 1
    with pytest.raises(FileNotFoundError):
        get_object_store().get(keys[0])
    assert client.get("/me", headers=bearer(old)).status_code == 401


def test_starting_the_demo_is_limited_per_address(client: TestClient, demo_on: None) -> None:
    for _ in range(5):
        start(client)
    response = client.post("/demo/start", json={})
    assert response.status_code == 429 and response.json()["detail"]["code"] == "rate_limited"
    assert int(response.headers["Retry-After"]) > 0


class FakeSetu:
    """Stands in for Setu's sandbox: records the consent it is asked for."""

    name = "setu"

    def __init__(self) -> None:
        self.asked: list[tuple[str, ConsentRequest]] = []

    def create_consent(self, user_ref: str, request: ConsentRequest) -> ConsentHandle:
        self.asked.append((user_ref, request))
        return ConsentHandle(
            handle="SETU-1",
            consent_id="SETU-1",
            status="PENDING",
            redirect_url="https://fiu-sandbox.setu.co/consents/webview/SETU-1",
        )


def test_with_the_sandbox_connected_people_link_banks_through_their_test_account(
    client: TestClient, demo_on: None, monkeypatch: pytest.MonkeyPatch, session: Session
) -> None:
    monkeypatch.setattr(demo, "aa_mode", lambda: "sandbox")
    started = start(client)
    view = started["demo"]
    assert view["aa_mode"] == "sandbox" and view["aa_label"] == "Setu AA sandbox, test bank Setu FIP-2"
    assert view["people"][0]["aa_sandbox"] == {
        "provider": "Setu AA sandbox",
        "mobile": "9999999999",
        "fip": "Setu FIP-2",
        "fip_id": "setu-fip-2",
        "otp": "123456",
    }
    assert session.execute(select(AAConsent)).scalars().all() == []  # no synthetic bank data in sandbox mode
    setu = FakeSetu()
    set_aa_provider(setu)  # type: ignore[arg-type]
    response = client.post("/aa/consents", headers=bearer(started), json={"template": "cashflow_alerts"})
    assert response.status_code in (200, 201), response.text
    ((user_ref, request),) = setu.asked
    assert user_ref == "9999999999" and request.fip_ids == ("setu-fip-2",)
