"""Cashless navigator (spec §6.10): network hospitals for a visible policy, scopes at the gateway, pre-auth status."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from core.security.lookups import phone_lookup
from db.models import AuditLog, FamilyScope, User

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def babas_policy(client: TestClient, who: dict[str, str]) -> str:
    [policy] = client.get("/policies", headers=who).json()
    policy_id: str = policy["id"]
    return policy_id


def search(client: TestClient, who: dict[str, str], policy_id: str, **params: Any) -> Any:
    return client.get("/hospitals/network", headers=who, params={"policy_id": policy_id, **params})


def test_rahul_sees_babas_policy_to_search_with(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    [policy] = client.get("/policies", headers=people["rahul"]).json()
    assert (policy["owner_label"], policy["mine"], policy["policy_number_masked"]) == ("Baba", False, "XXXX-XX-7781")
    [own] = client.get("/policies", headers=people["baba"]).json()
    assert own["mine"] is True


def test_cashless_network_hospitals_come_first_nearest_first(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    body = search(client, people["rahul"], babas_policy(client, people["rahul"]), lat=18.5913, lng=73.7389).json()
    assert body["origin"] == {"lat": "18.591", "lng": "73.739", "source": "device"}
    hospitals = body["hospitals"]
    assert hospitals[0]["name"] == "Demo Multispeciality Hospital, Pune (synthetic)"
    assert hospitals[0]["distance_km"] < 1
    cashless = [h["cashless"] for h in hospitals]
    assert cashless == sorted(cashless, reverse=True)
    distances = [h["distance_km"] for h in hospitals if h["cashless"]]
    assert distances == sorted(distances)
    by_id = {h["id"]: h for h in hospitals}
    assert by_id["SYN-HOSP-PUNE-004"]["in_network"] and not by_id["SYN-HOSP-PUNE-004"]["cashless"]
    assert not by_id["SYN-HOSP-PUNE-003"]["in_network"]
    assert "SYN-HOSP-MUM-001" not in by_id
    assert body["evidence"]["source"] == "mcp:provider_tpa"


def test_without_a_location_it_searches_from_the_city_centre(
    client: TestClient, people: dict[str, dict[str, str]]
) -> None:
    body = search(client, people["rahul"], babas_policy(client, people["rahul"])).json()
    assert body["origin"]["source"] == "city:Pune"
    assert body["hospitals"][0]["name"] == "Demo Riverside Hospital (synthetic)"


def test_a_search_with_babas_policy_is_audited_on_his_behalf(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    search(client, people["rahul"], babas_policy(client, people["rahul"]), lat=18.591349, lng=73.738912)
    entry = (
        session.execute(
            select(AuditLog).where(AuditLog.tool == "provider.search_network_hospitals").order_by(AuditLog.seq.desc())
        )
        .scalars()
        .first()
    )
    assert entry is not None and str(entry.on_behalf_of_user_id) == people["baba"]["X-Saathi-User"]


def test_view_policy_is_checked_at_the_gateway(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    policy_id = babas_policy(client, people["rahul"])
    session.execute(delete(FamilyScope).where(FamilyScope.scope == "view_policy"))
    session.commit()
    refused = search(client, people["rahul"], policy_id)
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "family_scope"
    assert client.get("/policies", headers=people["rahul"]).json() == []


def test_strangers_cannot_search_with_someone_elses_policy(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    policy_id = babas_policy(client, people["baba"])
    stranger = User(phone="+910000000103", phone_lookup=phone_lookup("+910000000103"), name="Priya Deshmukh")
    session.add(stranger)
    session.commit()
    assert search(client, {"X-Saathi-User": str(stranger.id)}, policy_id).status_code == 404


def test_preauth_status_follows_the_story(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    case = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    ).json()
    url = f"/cases/{case['id']}/preauth"
    first = client.get(url, headers=people["rahul"]).json()
    assert (first["status"], first["approved_amount"]) == ("approved", "110000.00")
    get_clock().travel_to(parse_travel_target("2026-12-17T10:00"), freeze=True)
    assert client.get(url, headers=people["baba"]).json()["status"] == "final_bill_submitted"
    get_clock().travel_to(parse_travel_target("2026-12-22T10:00"), freeze=True)
    settled = client.get(url, headers=people["rahul"]).json()
    assert (settled["status"], settled["approved_amount"], settled["deducted_amount"]) == (
        "settled",
        "154000.00",
        "18000.00",
    )
    assert settled["evidence"]["source"] == "mcp:provider_tpa"
