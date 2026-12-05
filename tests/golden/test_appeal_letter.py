"""Golden: Baba's settlement letter -> cited appeal -> approval -> escalation ladder (spec §6.13)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target
from core.config import REPO_ROOT
from core.recover.drafting import check_draft
from db.models import Action, AuditLog, FamilyScope
from tests.golden.checks import assert_english, assert_rupees_traced

LETTER = (REPO_ROOT / "data" / "samples" / "settlement_letter_baba.txt").read_text(encoding="utf-8")


def travel(when: str) -> None:
    get_clock().travel_to(parse_travel_target(when), freeze=True)


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    travel("2026-12-23T10:00")
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def open_appeal(client: TestClient, people: dict[str, dict[str, str]], expect: int = 201) -> dict[str, Any]:
    response = client.post(
        "/appeals",
        headers=people["rahul"],
        json={"letter_text": LETTER, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    assert response.status_code == expect, response.text
    body: dict[str, Any] = response.json()
    return body


def alerts(client: TestClient, who: dict[str, str]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = [a for a in client.get("/alerts", headers=who).json() if a["type"] == "appeal"]
    return found


def test_fixture_letter_becomes_a_cited_appeal(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    appeal = open_appeal(client, people)
    assert (appeal["deducted_amount"], appeal["clause_refs"], appeal["stage"], appeal["status"]) == (
        "18000.00",
        ["4.2"],
        "insurer",
        "draft",
    )
    assert [g["key"] for g in appeal["grounds"]] == ["room_upgrade_not_by_choice"]
    cited = {c["key"] for c in appeal["citations"]}
    assert {"clause_4_2", "hospital_record", "deducted_amount", "claim_number", "letter_date"} <= cited
    draft = appeal["draft"]
    assert "₹18,000" in draft
    assert "Clause 4.2 of the policy" in draft
    assert "Requested room category unavailable on admission" in draft
    # The reminder to review and send is scheduled: two days later, 10:00 IST on 25 Dec.
    assert appeal["next_action_at"] == "2026-12-25T04:30:00Z"


def test_every_number_in_the_draft_is_cited_and_traced(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    appeal = open_appeal(client, people)
    facts = appeal["facts"]
    by_id = {fact["id"]: fact for fact in facts}
    numbered = [
        {"n": c["n"], "id": c["fact_id"], "key": c["key"], "value": by_id[c["fact_id"]]["value"]}
        for c in appeal["citations"]
    ]
    assert check_draft(appeal["draft"], numbered) == []
    assert_rupees_traced(appeal["draft"], facts)
    assert_english(appeal["draft"])
    sources = {fact["key"]: fact["source"] for fact in facts}
    assert sources["deducted_amount"] == "document:settlement_letter"
    assert sources["clause_4_2"] == "mcp:insurer"
    assert sources["hospital_record"] == "mcp:provider_tpa"
    assert "[F" not in appeal["draft_rendered"]


def test_send_needs_approval_then_the_ladder_runs(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    appeal = open_appeal(client, people)
    assert alerts(client, people["rahul"]) == []
    travel("2026-12-25T11:00")
    client.post("/dev/signals/run")
    [ready] = alerts(client, people["rahul"])
    assert ready["title"] == "Baba's appeal is ready to send"
    assert_rupees_traced(ready["body"], ready["data"]["facts"])

    started = client.post(f"/appeals/{appeal['id']}/approve-send", json={}, headers=people["rahul"]).json()
    assert started["status"] == "draft" and started["approval"]["amounts"] == ["18000.00"]
    sent = SoftDevice(client, people["rahul"]).approve(started["approval"])["result"]
    assert (sent["status"], sent["stage"]) == ("sent", "insurer")
    assert sent["grievance_ref"].startswith("SYN-GRV-")
    assert sent["next_action_at"] == "2027-01-08T05:30:00Z"  # 14 days for the insurer
    [action] = session.execute(select(Action)).scalars().all()
    assert (action.tool, action.idempotency_key) == ("grievance.submit_insurer_grievance", f"{appeal['id']}:insurer")
    assert "[F" not in action.args_redacted["letter"] and "₹18,000" in action.args_redacted["letter"]
    travel("2026-12-26T09:00")
    client.post("/dev/signals/run")
    assert alerts(client, people["rahul"]) == []  # nothing due while the insurer has time

    travel("2027-01-09T09:00")
    client.post("/dev/signals/run")
    [escalate] = alerts(client, people["rahul"])
    assert escalate["title"] == "No resolution yet: escalate Baba's appeal to IRDAI Bima Bharosa"
    assert escalate["data"]["portal"] == "https://bimabharosa.irdai.gov.in/"
    second = client.post(f"/appeals/{appeal['id']}/approve-send", json={}, headers=people["rahul"]).json()
    assert (second["stage"], second["status"], second["approval"]) == ("bima_bharosa", "sent", None)
    assert len(session.execute(select(Action)).scalars().all()) == 1  # Saathi does not file with the regulator

    babas = client.get(f"/cases/{appeal['case_id']}", headers=people["baba"]).json()
    titles = [event["title"] for event in babas["timeline"]]
    assert titles[0] == "Rahul (son) started an appeal against Baba's claim deduction"
    assert "Appeal sent: Insurer's Grievance Redressal Officer" in titles
    assert "No resolution in time: escalate to IRDAI Bima Bharosa" in titles


def test_an_invented_figure_from_the_llm_never_reaches_the_letter(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from integrations.llm.provider import MockLLMProvider

    def embellish(self: MockLLMProvider, task: str, facts: Any, context: Any) -> str:
        return "Please also pay ₹25,000 for our trouble [F3]."

    monkeypatch.setattr(MockLLMProvider, "draft", embellish)
    appeal = open_appeal(client, people)
    assert appeal["drafted_by"] == "template"
    assert "25,000" not in appeal["draft"]
    entry = session.execute(select(AuditLog).where(AuditLog.action == "appeal.drafted")).scalar_one()
    assert entry.payload_hash  # the rejection is recorded (payload holds the reasons)


def test_appealing_for_baba_needs_his_permission(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    appeal = open_appeal(client, people)
    session.execute(delete(FamilyScope).where(FamilyScope.scope == "raise_claim"))
    session.commit()
    denied = client.post(f"/appeals/{appeal['id']}/approve-send", json={}, headers=people["rahul"])
    assert denied.status_code == 403 and denied.json()["detail"]["code"] == "family_scope"
    open_appeal(client, people, expect=403)


def test_an_unreadable_letter_goes_to_a_human(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    response = client.post(
        "/appeals",
        headers=people["rahul"],
        json={
            "letter_text": "We regret that part of your claim could not be paid. Regards, the claims team.",
            "acting_for_user_id": people["baba"]["X-Saathi-User"],
        },
    )
    assert response.status_code == 422 and "specialist" in response.json()["detail"]
