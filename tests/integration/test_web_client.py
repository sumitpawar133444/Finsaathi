"""What the website (apps/website) needs: a cookie-held refresh token, a browser-safe case stream, consent return."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from core.clock import get_clock, parse_travel_target
from saathi_api.routers.auth import REFRESH_COOKIE, SESSION_HINT_COOKIE

WEB = {"X-Saathi-Client": "web"}
RAHUL_PHONE, BABA_PHONE = "+910000000101", "+910000000102"
SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


@pytest.fixture
def users(client: TestClient) -> dict[str, str]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    found: dict[str, str] = client.post("/dev/seed/rahul").json()["users"]
    return found


def web_sign_in(client: TestClient, phone: str) -> dict[str, Any]:
    client.post("/auth/otp/request", json={"phone": phone}, headers=WEB)
    response = client.post("/auth/otp/verify", json={"phone": phone, "code": "123456"}, headers=WEB)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_the_website_never_sees_the_refresh_token(client: TestClient, users: dict[str, str]) -> None:
    body = web_sign_in(client, RAHUL_PHONE)
    assert body["refresh_token"] is None and body["access_token"]
    assert body["user"]["id"] == users["rahul"]
    cookie = next(c for c in client.cookies.jar if c.name == REFRESH_COOKIE)
    assert cookie.has_nonstandard_attr("HttpOnly") and cookie.path == "/"

    refreshed = client.post("/auth/refresh", headers=WEB)
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["refresh_token"] is None
    assert client.get("/me", headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"}).status_code == 200


def test_the_cookie_is_ignored_without_the_website_header(client: TestClient, users: dict[str, str]) -> None:
    web_sign_in(client, RAHUL_PHONE)
    # A cross-site form post carries cookies but cannot add the header.
    assert client.post("/auth/refresh").status_code == 401
    assert client.post("/auth/refresh", headers=WEB).status_code == 200


def test_signing_out_clears_the_cookie_and_ends_the_session(client: TestClient, users: dict[str, str]) -> None:
    web_sign_in(client, RAHUL_PHONE)
    stolen = client.cookies.get(REFRESH_COOKIE)
    assert client.post("/auth/logout", headers=WEB).status_code == 204
    assert client.cookies.get(REFRESH_COOKIE) is None
    client.cookies.set(REFRESH_COOKIE, stolen or "")
    assert client.post("/auth/refresh", headers=WEB).status_code == 401


def test_a_readable_hint_says_a_session_exists_and_goes_with_it(client: TestClient, users: dict[str, str]) -> None:
    web_sign_in(client, RAHUL_PHONE)
    hint = next(c for c in client.cookies.jar if c.name == SESSION_HINT_COOKIE)
    assert hint.value == "1" and not hint.has_nonstandard_attr("HttpOnly")

    # A failed refresh (here: the token was used up by signing out elsewhere) clears both cookies.
    stolen = client.cookies.get(REFRESH_COOKIE)
    client.post("/auth/logout", headers=WEB)
    assert client.cookies.get(SESSION_HINT_COOKIE) is None
    client.cookies.set(REFRESH_COOKIE, stolen or "")
    client.cookies.set(SESSION_HINT_COOKIE, "1")
    refused = client.post("/auth/refresh", headers=WEB)
    assert refused.status_code == 401
    assert refused.json() == {"detail": refused.json()["detail"]}
    cleared = refused.headers.get_list("set-cookie")
    assert {cookie.split("=", 1)[0] for cookie in cleared} == {REFRESH_COOKIE, SESSION_HINT_COOKIE}


def test_apps_keep_getting_the_refresh_token_in_the_body(client: TestClient, users: dict[str, str]) -> None:
    client.post("/auth/otp/request", json={"phone": RAHUL_PHONE})
    body = client.post("/auth/otp/verify", json={"phone": RAHUL_PHONE, "code": "123456"}).json()
    assert body["refresh_token"] and REFRESH_COOKIE not in client.cookies
    assert client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]}).status_code == 200


def test_the_browser_streams_a_case_with_its_token_as_a_subprotocol(client: TestClient, users: dict[str, str]) -> None:
    case = client.post(
        "/cases",
        headers={"X-Saathi-User": users["rahul"]},
        json={"text": SOS_TEXT, "acting_for_user_id": users["baba"]},
    ).json()
    token = web_sign_in(client, BABA_PHONE)["access_token"]
    with client.websocket_connect(f"/ws/cases/{case['id']}", subprotocols=["saathi.bearer", token]) as stream:
        assert stream.accepted_subprotocol == "saathi.bearer"
        assert stream.receive_json()["case"]["id"] == case["id"]
    with client.websocket_connect(f"/ws/cases/{case['id']}", subprotocols=["saathi.bearer", "not-a-token"]) as bad:
        with pytest.raises(WebSocketDisconnect) as closed:
            bad.receive_json()
        assert closed.value.code == 4401


def test_consent_returns_only_to_the_website(client: TestClient, users: dict[str, str]) -> None:
    rahul = {"X-Saathi-User": users["rahul"]}
    back = "http://localhost:5180/app/consents?returned=1"
    created = client.post("/aa/consents", headers=rahul, json={"template": "emergency_once", "return_to": back})
    assert created.status_code == 201, created.text
    screen = created.json()["redirect_url"]
    handle = screen.rstrip("/").rsplit("/", 1)[-1]
    done = client.post(f"/mock-aa/consents/{handle}/approve")
    assert "http://localhost:5180/app/consents?returned=1" in done.text.replace("&amp;", "&")

    for foreign in ("https://evil.example/app", "http://localhost:5180@evil.example/", "javascript:alert(1)"):
        refused = client.post("/aa/consents", headers=rahul, json={"template": "emergency_once", "return_to": foreign})
        assert refused.status_code == 422, foreign
