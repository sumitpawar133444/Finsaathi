"""Golden: the 2:10 AM Family SOS for Baba, and Rahul's honest own-SOS refusal (spec §6.3, §12, §13)."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from core.clock import get_clock, parse_travel_target
from tests.golden.checks import assert_english, assert_rupees_traced

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


def seed(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def shown_text(case: dict[str, Any]) -> str:
    plan = case["plan"]
    parts = [plan["recommended"], plan["less_borrowed"]]
    for option in case["options"]:
        parts += [option.get("title") or "", option.get("summary") or ""]
    parts += [f"{e['title']} {e.get('detail') or ''}" for e in case["timeline"]]
    return "\n".join(parts)


def test_family_sos_plan_is_exact_and_every_rupee_is_traced(client: TestClient) -> None:
    people = seed(client)
    case = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    ).json()
    plan = case["plan"]
    assert (plan["estimate"], plan["cashless_approved"], plan["pay_now"], plan["gap"]) == (
        "160000.00",
        "110000.00",
        "20000.00",
        "30000.00",
    )
    assert plan["recommended"] == "Claim + ₹30K plan"
    facts = {f["key"]: f["value"] for f in case["facts"]}
    assert facts["liquid_balance"]["amount"] == "71000.00"
    assert facts["obligations_next_14_days"]["amount"] == "40498.00"
    assert facts["pay_now"]["uncapped"] == "25502.00"

    approved = client.post(
        f"/cases/{case['id']}/approve",
        headers=people["rahul"],
        json={"option_id": plan["recommended_option_id"], "method": "biometric"},
    ).json()
    text = shown_text(approved)
    assert_rupees_traced(text, approved["facts"])
    assert_english(text)


def test_rahuls_own_sos_says_honestly_that_there_is_no_admission(client: TestClient) -> None:
    people = seed(client)
    response = client.post("/cases", headers=people["rahul"], json={"text": "Hospital mein hoon, deposit chahiye."})
    assert response.status_code == 404
    assert response.json()["detail"] == "No current hospital admission was found for you."
    assert client.get("/cases", headers=people["rahul"]).json() == []
