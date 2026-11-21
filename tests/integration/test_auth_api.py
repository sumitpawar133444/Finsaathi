"""Phone OTP sign-in, token refresh/rotation, sign-out and /me (spec §9 Auth, Me)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock
from core.config import Settings
from core.identity import tokens
from db.models import AuditLog, AuthSession

NEW_PHONE = "+910000000555"
RAHUL_PHONE = "+910000000101"


def sign_in(client: TestClient, phone: str, code: str = "123456") -> dict[str, Any]:
    requested = client.post("/auth/otp/request", json={"phone": phone, "language": "mr"})
    assert requested.status_code == 202, requested.text
    verified = client.post("/auth/otp/verify", json={"phone": phone, "code": code, "device": "Android test"})
    assert verified.status_code == 200, verified.text
    body: dict[str, Any] = verified.json()
    return body


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_a_new_number_signs_up_and_completes_the_profile(client: TestClient) -> None:
    requested = client.post("/auth/otp/request", json={"phone": "+91 00000 00555", "language": "mr"})
    assert requested.status_code == 202
    assert requested.json()["sent_to"] == "+91 ••••• 0555"
    body = client.post("/auth/otp/verify", json={"phone": NEW_PHONE, "code": "123456"}).json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 15 * 60
    assert body["needs_profile"] is True
    assert body["user"]["language"] == "mr"
    assert "0000000555" not in body["user"]["phone"]

    me = client.patch("/me", json={"name": "Asha Kulkarni", "city": "Pune"}, headers=bearer(body["access_token"]))
    assert me.status_code == 200
    assert (me.json()["name"], me.json()["city"], me.json()["language"]) == ("Asha Kulkarni", "Pune", "mr")
    again = sign_in(client, NEW_PHONE)
    assert again["needs_profile"] is False
    assert again["user"]["id"] == body["user"]["id"]


def test_the_seeded_rahul_signs_in_to_his_own_account(client: TestClient) -> None:
    rahul_id = client.post("/dev/seed/rahul").json()["users"]["rahul"]
    body = sign_in(client, RAHUL_PHONE)
    assert body["user"]["id"] == rahul_id
    assert body["needs_profile"] is False
    me = client.get("/me", headers=bearer(body["access_token"])).json()
    assert me["name"].startswith("Rahul")


def wrong_code(client: TestClient, phone: str = NEW_PHONE) -> Any:
    return client.post("/auth/otp/verify", json={"phone": phone, "code": "000000"})


def test_a_code_request_says_when_to_offer_resend(client: TestClient) -> None:
    body = client.post("/auth/otp/request", json={"phone": NEW_PHONE}).json()
    assert body["resend_after_seconds"] == 30


def test_a_wrong_code_says_how_many_tries_are_left(client: TestClient) -> None:
    client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    wrong = wrong_code(client)
    assert wrong.status_code == 400
    assert wrong.json()["detail"] == {
        "code": "otp_wrong",
        "message": "That code didn't match. Check the SMS and try again.",
        "attempts_left": 4,
    }


def test_five_wrong_codes_lock_the_number_for_ten_minutes(client: TestClient, session: Session) -> None:
    client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    assert [wrong_code(client).json()["detail"]["attempts_left"] for _ in range(4)] == [4, 3, 2, 1]
    fifth = wrong_code(client)
    assert fifth.status_code == 429
    assert fifth.headers["Retry-After"] == "600"
    assert fifth.json()["detail"] == {
        "code": "otp_locked",
        "message": "Too many attempts. Try again in 10 minutes.",
        "retry_after": 600,
    }
    assert session.execute(select(AuditLog).where(AuditLog.action == "auth.sign_in_locked")).scalar_one()

    # Neither the right code nor a fresh one gets through while locked.
    right = client.post("/auth/otp/verify", json={"phone": NEW_PHONE, "code": "123456"})
    assert right.status_code == 429
    assert right.json()["detail"]["code"] == "otp_locked"
    again = client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    assert again.status_code == 429
    assert int(again.headers["Retry-After"]) <= 600

    get_clock().travel_to(datetime.now(UTC) + timedelta(minutes=10, seconds=5))
    sign_in(client, NEW_PHONE)


def test_asking_for_a_new_code_does_not_reset_wrong_attempts(client: TestClient) -> None:
    client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    for _ in range(3):
        wrong_code(client)
    assert client.post("/auth/otp/request", json={"phone": NEW_PHONE}).status_code == 202
    assert wrong_code(client).json()["detail"]["attempts_left"] == 1
    assert wrong_code(client).json()["detail"]["code"] == "otp_locked"


def test_a_right_code_starts_the_count_again(client: TestClient) -> None:
    client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    for _ in range(4):
        wrong_code(client)
    assert client.post("/auth/otp/verify", json={"phone": NEW_PHONE, "code": "123456"}).status_code == 200
    client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    assert wrong_code(client).json()["detail"]["attempts_left"] == 4


@pytest.mark.parametrize("phone", ["12345", "+14155550100", "+91123"])
def test_only_indian_mobile_numbers_are_accepted(client: TestClient, phone: str) -> None:
    assert client.post("/auth/otp/request", json={"phone": phone}).status_code == 422


def test_unknown_numbers_cannot_verify(client: TestClient) -> None:
    response = client.post("/auth/otp/verify", json={"phone": "+910000000999", "code": "123456"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "otp_missing"


def test_refresh_rotates_and_a_reused_token_signs_out_everywhere(client: TestClient, session: Session) -> None:
    first = sign_in(client, NEW_PHONE)
    second = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200
    rotated = second.json()
    assert rotated["refresh_token"] != first["refresh_token"]
    assert client.get("/me", headers=bearer(rotated["access_token"])).status_code == 200

    replay = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert replay.status_code == 401
    # The replay revoked the rotated session too: whoever copied the token cannot keep it alive.
    assert client.post("/auth/refresh", json={"refresh_token": rotated["refresh_token"]}).status_code == 401
    open_sessions = session.execute(select(AuthSession).where(AuthSession.revoked_at.is_(None))).scalars().all()
    assert open_sessions == []


def test_logout_ends_the_session(client: TestClient) -> None:
    body = sign_in(client, NEW_PHONE)
    assert client.post("/auth/logout", json={"refresh_token": body["refresh_token"]}).status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]}).status_code == 401


def test_refresh_tokens_are_stored_only_as_hashes(client: TestClient, session: Session) -> None:
    body = sign_in(client, NEW_PHONE)
    secret = body["refresh_token"].split(".", 1)[1]
    row = session.execute(select(AuthSession)).scalar_one()
    assert secret not in row.refresh_hash
    assert row.device == "Android test"


def test_bad_and_expired_access_tokens_are_refused(client: TestClient) -> None:
    body = sign_in(client, NEW_PHONE)
    user_id = uuid.UUID(body["user"]["id"])
    expired, _ = tokens.issue_access(user_id, uuid.uuid4(), datetime.now(UTC) - timedelta(hours=1))
    response = client.get("/me", headers=bearer(expired))
    assert response.status_code == 401
    assert "expired" in response.json()["detail"]
    assert client.get("/me", headers=bearer("not-a-token")).status_code == 401
    assert client.get("/me", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.get("/me").status_code == 401


WEB = {"X-Saathi-Client": "web"}
TRAVEL = [(-5, False), (-5, True), (12, False), (40, True)]


def claims(token: str) -> dict[str, Any]:
    found: dict[str, Any] = jwt.decode(token, options={"verify_signature": False})
    return found


@pytest.mark.parametrize(("days", "freeze"), TRAVEL)
def test_the_demo_clock_does_not_sign_anyone_out(client: TestClient, days: int, freeze: bool) -> None:
    """Sessions run on real time on every side (API, refresh rows, the website's own expiry check), so moving the
    demo clock back or forward, before or after signing in, keeps people signed in."""
    signed_in_before = sign_in(client, NEW_PHONE)
    get_clock().travel_to(datetime.now(UTC) + timedelta(days=days), freeze=freeze)
    assert client.get("/me", headers=bearer(signed_in_before["access_token"])).status_code == 200
    body = sign_in(client, NEW_PHONE)
    issued = claims(body["access_token"])
    assert abs(issued["iat"] - datetime.now(UTC).timestamp()) < 60
    assert issued["exp"] - issued["iat"] == 15 * 60
    assert client.get("/me", headers=bearer(body["access_token"])).status_code == 200
    rotated = client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert rotated.status_code == 200, rotated.text
    assert client.get("/alerts", headers=bearer(rotated.json()["access_token"])).status_code == 200
    # The website: refresh cookie only, a refresh on every page load.
    client.post("/auth/otp/request", json={"phone": NEW_PHONE})
    assert client.post("/auth/otp/verify", json={"phone": NEW_PHONE, "code": "123456"}, headers=WEB).status_code == 200
    for _ in range(3):
        page = client.post("/auth/refresh", headers=WEB)
        assert page.status_code == 200, page.text
        assert client.get("/me", headers={**WEB, **bearer(page.json()["access_token"])}).status_code == 200


def test_expired_sessions_stay_expired_whatever_the_demo_clock_says(client: TestClient, session: Session) -> None:
    body = sign_in(client, NEW_PHONE)
    user_id = uuid.UUID(body["user"]["id"])
    expired, _ = tokens.issue_access(user_id, uuid.uuid4(), datetime.now(UTC) - timedelta(hours=1))
    row = session.execute(select(AuthSession)).scalar_one()
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    session.commit()
    # Travelling back to when they were valid does not revive them.
    get_clock().travel_to(datetime.now(UTC) - timedelta(days=2), freeze=True)
    response = client.get("/me", headers=bearer(expired))
    assert response.status_code == 401 and "expired" in response.json()["detail"]
    refreshed = client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert refreshed.status_code == 401 and "expired" in refreshed.json()["detail"]


def test_production_ignores_the_dev_header(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    rahul_id = client.post("/dev/seed/rahul").json()["users"]["rahul"]
    assert client.get("/me", headers={"X-Saathi-User": rahul_id}).status_code == 200
    production = Settings.model_validate({"SAATHI_ENV": "production", "SAATHI_JWT_SECRET": "x" * 32})
    monkeypatch.setattr("saathi_api.auth.get_settings", lambda: production)
    assert client.get("/me", headers={"X-Saathi-User": rahul_id}).status_code == 401


def test_production_needs_a_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    production = Settings.model_validate({"SAATHI_ENV": "production"})
    monkeypatch.setattr(tokens, "get_settings", lambda: production)
    with pytest.raises(tokens.TokenError):
        tokens.issue_access(uuid.uuid4(), uuid.uuid4())


def test_outside_production_sign_in_has_no_code_limits_or_lockout(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.config import get_settings
    from core.security.rate_limit import limiter

    monkeypatch.setenv("SIGN_IN_LIMITS_ENABLED", "false")
    get_settings.cache_clear()
    try:
        limiter.reset()
        statuses = [client.post("/auth/otp/request", json={"phone": NEW_PHONE}).status_code for _ in range(8)]
        assert statuses == [202] * 8
        for _ in range(6):
            assert wrong_code(client).status_code == 400
        assert client.post("/auth/otp/request", json={"phone": NEW_PHONE}).status_code == 202
        sign_in(client, NEW_PHONE)
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
