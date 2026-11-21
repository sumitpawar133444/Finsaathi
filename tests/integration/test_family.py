"""Family Circle API (spec §6.3): invite, owner OTP acceptance, scopes with expiry, revocation."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from db.models import AuditLog, FamilyScope, OtpChallenge

RAHUL_PHONE, BABA_PHONE = "+910000000101", "+910000000102"


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-02T10:00"), freeze=True)
    users = client.post("/dev/seed/rahul", params={"family_circle": "false"}).json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def invite(client: TestClient, who: dict[str, str], **overrides: Any) -> dict[str, Any]:
    body = {"owner_phone": BABA_PHONE, "relation": "son", "owner_alias": "Baba", **overrides}
    response = client.post("/family/invites", json=body, headers=who)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


def test_owner_accepts_on_their_own_phone(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    sent = invite(client, people["rahul"])
    assert (sent["status"], sent["requested_scopes"]) == ("invited", ["view_policy", "raise_claim", "track_case"])
    # The code went to Baba, not to Rahul.
    challenge = session.execute(select(OtpChallenge)).scalar_one()
    assert str(challenge.user_id) == people["baba"]["X-Saathi-User"]

    accepted = client.post(
        f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"]
    ).json()
    assert accepted["status"] == "active"
    assert {s["scope"] for s in accepted["scopes"]} == {"view_policy", "raise_claim", "track_case"}
    assert all(s["expires_at"].startswith("2027-12-02") for s in accepted["scopes"])  # 365 days

    babas = client.get("/family", headers=people["baba"]).json()
    assert [m["name"] for m in babas["my_circle"]["members"]] == ["Rahul Deshmukh"]
    rahuls = client.get("/family", headers=people["rahul"]).json()
    assert rahuls["my_circle"] is None
    assert rahuls["member_of"][0]["owner"]["name"] == "Vasant Deshmukh"
    assert session.execute(select(AuditLog).where(AuditLog.action == "family.invite_accepted")).scalar_one()


def test_assisted_acceptance_and_fewer_scopes(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    sent = invite(client, people["rahul"])
    # Baba reads the code out on a call; Rahul enters it. Baba chose to grant only view_policy.
    accepted = client.post(
        f"/family/invites/{sent['invite_id']}/accept",
        json={"otp": "123456", "scopes": ["view_policy"]},
        headers=people["rahul"],
    ).json()
    assert [s["scope"] for s in accepted["scopes"]] == ["view_policy"]


def test_wrong_codes_are_counted_even_though_the_request_fails(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    sent = invite(client, people["rahul"])
    for _ in range(5):
        response = client.post(
            f"/family/invites/{sent['invite_id']}/accept", json={"otp": "999999"}, headers=people["baba"]
        )
        assert response.status_code == 400
    session.expire_all()
    assert session.execute(select(OtpChallenge)).scalar_one().attempts == 5
    locked = client.post(f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"])
    assert locked.status_code == 400 and "Too many" in locked.json()["detail"]


def test_invites_expire(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    sent = invite(client, people["rahul"])
    get_clock().travel_to(parse_travel_target("2026-12-04T11:00"), freeze=True)
    response = client.post(
        f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"]
    )
    assert response.status_code == 410


def test_moving_the_owners_money_can_never_be_requested_or_granted(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    response = client.post(
        "/family/invites",
        headers=people["rahul"],
        json={"owner_phone": BABA_PHONE, "relation": "son", "scopes": ["move_owner_money"]},
    )
    assert response.status_code == 422
    sent = invite(client, people["rahul"])
    member = client.post(
        f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"]
    ).json()
    patched = client.patch(
        f"/family/members/{member['id']}/scopes", json={"scopes": {"move_owner_money": True}}, headers=people["baba"]
    )
    assert patched.status_code == 422
    assert "move_owner_money" not in set(session.execute(select(FamilyScope.scope)).scalars())


def test_only_the_owner_changes_scopes(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    sent = invite(client, people["rahul"])
    member = client.post(
        f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"]
    ).json()
    url = f"/family/members/{member['id']}/scopes"
    assert client.patch(url, json={"scopes": {"view_accounts": True}}, headers=people["rahul"]).status_code == 403
    changed = client.patch(
        url,
        json={"scopes": {"view_accounts": True, "track_case": False}, "expires_at": "2026-12-31T00:00:00+05:30"},
        headers=people["baba"],
    ).json()
    scopes = {s["scope"]: s["expires_at"] for s in changed["scopes"]}
    assert set(scopes) == {"view_policy", "raise_claim", "view_accounts"}
    assert scopes["view_accounts"].startswith("2026-12-30T18:30")


def test_owner_removes_or_member_leaves(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    sent = invite(client, people["rahul"])
    member = client.post(
        f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"]
    ).json()
    left = client.delete(f"/family/members/{member['id']}", headers=people["rahul"]).json()
    assert (left["status"], left["scopes"]) == ("revoked", [])
    assert session.execute(select(FamilyScope)).first() is None
    # Asking again starts a fresh invite.
    again = invite(client, people["rahul"])
    assert again["invite_id"] == member["id"] and again["status"] == "invited"


def test_invite_errors(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    unknown = client.post(
        "/family/invites", json={"owner_phone": "+910000009999", "relation": "son"}, headers=people["rahul"]
    )
    assert unknown.status_code == 404
    own = client.post("/family/invites", json={"owner_phone": RAHUL_PHONE, "relation": "self"}, headers=people["rahul"])
    assert own.status_code == 422
    sent = invite(client, people["rahul"])
    client.post(f"/family/invites/{sent['invite_id']}/accept", json={"otp": "123456"}, headers=people["baba"])
    duplicate = client.post(
        "/family/invites", json={"owner_phone": BABA_PHONE, "relation": "son"}, headers=people["rahul"]
    )
    assert duplicate.status_code == 409
    stranger = client.post(
        f"/family/invites/{sent['invite_id']}/accept",
        json={"otp": "123456"},
        headers={"X-Saathi-User": "00000000-0000-0000-0000-000000000000"},
    )
    assert stranger.status_code == 401
