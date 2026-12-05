"""Family Money SOS (spec §6.3, §6.9): exact fixture plan, approvals, owner timeline, and every scope's 403 path."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from core.approvals.softdevice import SoftDevice
from core.clock import get_clock, parse_travel_target, utcnow
from core.gateway.gateway import CallContext, GatewayDenied
from core.gateway.registry import default_gateway
from core.security.lookups import phone_lookup
from db.models import Action, Approval, AuditLog, Case, CaseOption, FamilyCircle, FamilyMember, FamilyScope, User

SOS_TEXT = "Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain."


@pytest.fixture
def people(client: TestClient) -> dict[str, dict[str, str]]:
    get_clock().travel_to(parse_travel_target("2026-12-09T02:10"), freeze=True)
    users = client.post("/dev/seed/rahul").json()["users"]
    return {name: {"X-Saathi-User": user_id} for name, user_id in users.items()}


def sos(client: TestClient, people: dict[str, dict[str, str]], expect: int = 201) -> dict[str, Any]:
    response = client.post(
        "/cases",
        headers=people["rahul"],
        json={"text": SOS_TEXT, "acting_for_user_id": people["baba"]["X-Saathi-User"]},
    )
    assert response.status_code == expect, response.text
    body: dict[str, Any] = response.json()
    return body


def set_scope(session: Session, scope: str, *, present: bool = True, expires_in: timedelta | None = None) -> None:
    member = session.execute(select(FamilyMember)).scalar_one()
    session.execute(delete(FamilyScope).where(FamilyScope.member_id == member.id, FamilyScope.scope == scope))
    if present:
        session.add(
            FamilyScope(
                member_id=member.id,
                scope=scope,
                granted_at=utcnow(),
                expires_at=utcnow() + expires_in if expires_in else None,
            )
        )
    session.commit()


# --- the fixture plan -----------------------------------------------------------------------------------------


def test_family_sos_produces_the_fixture_plan(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    case = sos(client, people)
    plan = case["plan"]
    assert (plan["cashless_approved"], plan["pay_now"], plan["gap"]) == ("110000.00", "20000.00", "30000.00")
    assert plan["estimate"] == "160000.00"
    assert plan["recommended"] == "Claim + ₹30K plan"
    assert plan["less_borrowed"] == "₹1.3 lakh less borrowed than a full loan"
    assert case["acting_for"]["label"] == "Baba"
    assert case["status"] == "awaiting_approval"


def test_every_figure_has_evidence(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    case = sos(client, people)
    facts = {fact["key"]: fact for fact in case["facts"]}
    for key in (
        "estimate",
        "cashless_approved",
        "liquid_balance",
        "obligations_next_14_days",
        "safety_buffer",
        "pay_now_cap",
        "pay_now",
        "gap",
        "sum_insured",
    ):
        assert facts[key]["source"] and facts[key]["source_ref"] and facts[key]["observed_at"], key
    assert facts["estimate"]["source_ref"] == "provider.get_estimate#SYN-EST-2026-0001"
    assert facts["cashless_approved"]["source_ref"] == "insurer.get_coverage#SYN-PREAUTH-2026-0001"
    assert (facts["liquid_balance"]["value"]["amount"], facts["obligations_next_14_days"]["value"]["amount"]) == (
        "71000.00",
        "40498.00",
    )
    obligations = facts["obligations_next_14_days"]["value"]["items"]
    assert all(item["source_ref"].startswith("fi_snapshot:") for item in obligations)
    assert facts["pay_now"]["value"]["uncapped"] == "25502.00"
    recommended = next(o for o in case["options"] if o["recommended"])
    fact_ids = {fact["id"] for fact in case["facts"]}
    assert recommended["evidence_refs"] and set(recommended["evidence_refs"]) <= fact_ids


def test_only_feasible_options_can_be_recommended(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    options = {o["key"]: o for o in sos(client, people)["options"]}
    assert set(options) == {"claim_only", "claim_plus_plan", "full_loan", "redeem_investments", "pay_later"}
    assert [k for k, o in options.items() if o["recommended"]] == ["claim_plus_plan"]
    assert options["claim_only"]["flags"] == ["gap_funded"]
    assert options["full_loan"]["data"]["amount"] == "160000.00"
    assert "not advice" in options["redeem_investments"]["data"]["note"]


# --- approval, actions and the owner's timeline ---------------------------------------------------------------


def approve(
    client: TestClient,
    people: dict[str, dict[str, str]],
    case: dict[str, Any],
    expect: int = 200,
    option_id: str | None = None,
) -> dict[str, Any]:
    """Approve the G4 way (spoken confirmation, then a device signature). A refusal can come when the approval starts
    (an infeasible option) or when the signed tokens reach the gateway (a scope withdrawn meanwhile)."""
    response = client.post(
        f"/cases/{case['id']}/approve",
        headers=people["rahul"],
        json={"option_id": option_id or case["plan"]["recommended_option_id"]},
    )
    if response.status_code != 200:
        assert response.status_code == expect, response.text
        refused: dict[str, Any] = response.json()
        return refused
    approval = response.json()["approval"]
    device = SoftDevice(client, people["rahul"])
    assert device.confirm(approval)["matched"]
    body: dict[str, Any] = device.signature(approval["id"], device.challenge(approval["id"]), expect=expect)
    return body["result"] if expect == 200 else body


def test_approval_runs_the_plan_and_baba_sees_everything(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = approve(client, people, sos(client, people))
    assert case["status"] == "actions_submitted"
    actions = session.execute(select(Action).order_by(Action.created_at)).scalars().all()
    assert [a.tool for a in actions] == ["insurer.submit_cashless_request", "paytm.create_link", "lender.create_plan"]
    assert all(a.status == "completed" and a.idempotency_key.startswith(case["id"]) for a in actions)
    assert {a.args_redacted["amount"] for a in actions} == {"160000.00", "20000.00", "30000.00"}

    babas_view = client.get(f"/cases/{case['id']}", headers=people["baba"]).json()
    titles = [event["title"] for event in babas_view["timeline"]]
    assert titles[:3] == [
        "Rahul (son) raised a hospital SOS for Baba",
        "Plan ready",
        "Rahul (son) approved: Claim + ₹30K plan",
    ]
    assert "Cashless request sent to the insurer" in titles
    cashless = next(e for e in babas_view["timeline"] if e["title"] == "Cashless request sent to the insurer")
    assert cashless["detail"].startswith("Rahul (son) for Baba")
    assert babas_view["acting_for"]["label"] == "you"
    assert [c["id"] for c in client.get("/cases", headers=people["baba"]).json()] == [case["id"]]

    # Every gateway call in the case is audited as done on Baba's behalf.
    entries = (
        session.execute(
            select(AuditLog).where(AuditLog.case_id == uuid.UUID(case["id"]), AuditLog.action == "gateway.allow")
        )
        .scalars()
        .all()
    )
    assert len(entries) == 8
    assert {str(e.on_behalf_of_user_id) for e in entries} == {people["baba"]["X-Saathi-User"]}
    assert {str(e.actor_user_id) for e in entries} == {people["rahul"]["X-Saathi-User"]}


def test_approving_twice_does_not_act_twice(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    approve(client, people, case)
    approve(client, people, case)
    assert session.execute(select(func.count()).select_from(Action)).scalar_one() == 3
    assert session.execute(select(func.count()).select_from(Approval)).scalar_one() == 2


def test_infeasible_options_cannot_be_approved(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    case = sos(client, people)
    claim_only = next(o for o in case["options"] if o["key"] == "claim_only")
    approve(client, people, case, expect=409, option_id=claim_only["id"])


def test_only_the_person_who_raised_it_approves(client: TestClient, people: dict[str, dict[str, str]]) -> None:
    case = sos(client, people)
    response = client.post(
        f"/cases/{case['id']}/approve",
        headers=people["baba"],
        json={"option_id": case["plan"]["recommended_option_id"]},
    )
    assert response.status_code == 404


# --- 403 paths, one per scope ---------------------------------------------------------------------------------


@pytest.mark.parametrize("scope", ["view_policy", "raise_claim"])
def test_raising_an_sos_for_baba_needs_both_scopes(
    client: TestClient, people: dict[str, dict[str, str]], session: Session, scope: str
) -> None:
    set_scope(session, scope, present=False)
    denied = sos(client, people, expect=403)
    assert denied["detail"]["code"] == "family_scope" and scope in denied["detail"]["message"]
    session.expire_all()
    assert session.execute(select(func.count()).select_from(Case)).scalar_one() == 0  # nothing half-built
    entry = session.execute(select(AuditLog).where(AuditLog.action == "gateway.deny")).scalar_one()
    assert str(entry.on_behalf_of_user_id) == people["baba"]["X-Saathi-User"]


def test_raise_claim_is_checked_again_at_the_write(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    set_scope(session, "raise_claim", present=False)  # Baba withdrew it after the plan was made
    denied = approve(client, people, case, expect=403)
    assert denied["detail"]["code"] == "family_scope"
    session.expire_all()
    assert session.execute(select(func.count()).select_from(Action)).scalar_one() == 0
    assert session.execute(select(func.count()).select_from(Approval)).scalar_one() == 0
    denial = session.execute(select(AuditLog).where(AuditLog.action == "gateway.deny")).scalar_one()
    assert denial.tool == "insurer.submit_cashless_request"


def test_expired_scopes_are_refused(client: TestClient, people: dict[str, dict[str, str]], session: Session) -> None:
    set_scope(session, "view_policy", expires_in=timedelta(hours=1))
    sos(client, people)
    get_clock().travel_to(utcnow() + timedelta(hours=2), freeze=True)
    sos(client, people, expect=403)


def test_removing_a_member_takes_effect_immediately(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    member = session.execute(select(FamilyMember)).scalar_one()
    assert client.delete(f"/family/members/{member.id}", headers=people["baba"]).status_code == 200
    assert approve(client, people, case, expect=403)["detail"]["code"] == "family_scope"
    sos(client, people, expect=403)


def test_track_case_lets_another_member_follow_babas_case(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    cousin = User(phone="+910000000103", phone_lookup=phone_lookup("+910000000103"), name="Priya Deshmukh")
    session.add(cousin)
    circle = session.execute(select(FamilyCircle)).scalar_one()
    member = FamilyMember(circle_id=circle.id, member_user_id=cousin.id, relation="niece", status="active")
    session.add(member)
    session.commit()
    headers = {"X-Saathi-User": str(cousin.id)}
    assert client.get(f"/cases/{case['id']}", headers=headers).status_code == 403
    assert client.get("/cases", headers=headers).json() == []
    session.add(FamilyScope(member_id=member.id, scope="track_case", granted_at=utcnow()))
    session.commit()
    assert client.get(f"/cases/{case['id']}", headers=headers).json()["plan"]["gap"] == "30000.00"
    # A stranger outside the circle is not even told the case exists.
    assert client.get(f"/cases/{case['id']}", headers={"X-Saathi-User": str(uuid.uuid4())}).status_code == 401


def _gateway_ctx(session: Session, people: dict[str, dict[str, str]], case_id: str, *tools: str) -> CallContext:
    rahul = session.get(User, uuid.UUID(people["rahul"]["X-Saathi-User"]))
    case = session.get(Case, uuid.UUID(case_id))
    assert rahul is not None and case is not None
    return CallContext(session, rahul, case, frozenset(tools))


def test_view_accounts_and_the_owners_own_consent(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    ctx = _gateway_ctx(session, people, case["id"], "aa.fetch_owner_fi_data")
    with pytest.raises(GatewayDenied) as missing_scope:
        default_gateway().invoke("aa.fetch_owner_fi_data", {"window_days": 14}, ctx)
    assert (missing_scope.value.code, missing_scope.value.status) == ("family_scope", 403)
    set_scope(session, "view_accounts")
    # The scope alone is not enough: Baba must also have consented to share his bank data.
    with pytest.raises(GatewayDenied) as no_consent:
        default_gateway().invoke("aa.fetch_owner_fi_data", {"window_days": 14}, ctx)
    assert no_consent.value.code == "consent_required"


def test_move_owner_money_is_refused_for_members_but_not_for_the_owner(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    args = {"amount": "1000", "payee": "hospital", "purpose": "deposit"}
    ctx = _gateway_ctx(session, people, case["id"], "paytm.debit_owner_account")
    with pytest.raises(GatewayDenied) as member:
        default_gateway().invoke("paytm.debit_owner_account", args, ctx)
    assert (member.value.code, member.value.status) == ("family_scope", 403)
    assert "only the owner" in str(member.value)
    # Baba acting on his own case clears the family check and stops at the approval check instead.
    baba = session.get(User, uuid.UUID(people["baba"]["X-Saathi-User"]))
    assert baba is not None
    own_case = Case(user_id=baba.id, playbook="family_hospital_sos", urgency="high")
    session.add(own_case)
    session.flush()
    with pytest.raises(GatewayDenied) as owner:
        default_gateway().invoke(
            "paytm.debit_owner_account",
            args,
            CallContext(session, baba, own_case, frozenset({"paytm.debit_owner_account"})),
        )
    assert owner.value.code == "approval_required"


def test_writes_need_an_approval_token_not_just_an_approval_record(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    write = "lender.create_plan"
    args = {"offer_id": "SYN-GAP-3M", "amount": "30000", "disburse_to": "hospital"}
    ctx = _gateway_ctx(session, people, case["id"], write)
    with pytest.raises(GatewayDenied) as unapproved:
        default_gateway().invoke(write, args, ctx)
    assert unapproved.value.code == "approval_required"
    option = session.get(CaseOption, uuid.UUID(case["plan"]["recommended_option_id"]))
    assert option is not None
    # An approval row on its own (the pre-G4 tap) authorises nothing any more.
    tapped = Approval(
        case_id=option.case_id,
        option_id=option.id,
        approved_by_user_id=ctx.actor.id,
        method="tap",
        signature="test",
        approved_at=utcnow(),
    )
    session.add(tapped)
    session.flush()
    with pytest.raises(GatewayDenied) as tap_only:
        default_gateway().invoke(write, args, replace(ctx, approval=tapped, idempotency_key="k-1"))
    assert tap_only.value.code == "approval_required"
    with pytest.raises(GatewayDenied) as invented:
        default_gateway().invoke(write, args, replace(ctx, idempotency_key="k-1", approval_token="made-up"))
    assert invented.value.code == "approval_token_invalid"
    with pytest.raises(GatewayDenied) as no_key:
        default_gateway().invoke(write, args, replace(ctx, approval=tapped, approval_token="made-up"))
    assert no_key.value.code == "idempotency_key_required"


def test_tools_outside_the_playbook_are_refused(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    case = sos(client, people)
    ctx = _gateway_ctx(session, people, case["id"], "insurer.get_policy")
    with pytest.raises(GatewayDenied) as outside:
        default_gateway().invoke("paytm.create_link", {"amount": "1", "payee": "hospital", "purpose": "x x"}, ctx)
    assert outside.value.code == "playbook_scope"
    with pytest.raises(GatewayDenied) as unknown:
        default_gateway().invoke("bank.transfer_everything", {}, ctx)
    assert unknown.value.code == "unknown_tool"


def test_money_sos_works_without_a_linked_bank_account(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    # Baba raising his own SOS: his policy is fine, but he never linked his bank via the AA (design system §8: Money
    # SOS must work if linking was skipped). Nothing is fetched; Saathi assumes nothing is paid now.
    response = client.post("/cases", json={"text": SOS_TEXT}, headers=people["baba"])
    assert response.status_code == 201, response.text
    case = response.json()
    plan = case["plan"]
    assert (plan["estimate"], plan["cashless_approved"], plan["pay_now"], plan["gap"]) == (
        "160000.00",
        "110000.00",
        "0.00",
        "50000.00",
    )
    facts = {fact["key"]: fact for fact in case["facts"]}
    assert "liquid_balance" not in facts and "obligations_next_14_days" not in facts
    assert facts["pay_now"]["source_ref"].startswith("0: no bank account is linked for Money SOS")
    assert any(step["title"] == "No bank account linked" for step in case["timeline"])

    options = {o["key"]: o for o in case["options"]}
    [check] = [g for g in options["claim_plus_plan"]["guardrails"] if g["rule"] == "affordability"]
    assert (check["passed"], check["blocking"]) == (False, False)
    assert check["detail"].startswith("Not checked")
    assert options["claim_plus_plan"]["recommended"]

    # The read was refused by the gateway, and the refusal is on the record.
    denial = session.execute(
        select(AuditLog).where(AuditLog.action == "gateway.deny", AuditLog.tool == "aa.fetch_fi_data")
    ).scalar_one()
    assert denial.actor_user_id == uuid.UUID(people["baba"]["X-Saathi-User"])


def test_unrelated_people_cannot_act_for_baba(
    client: TestClient, people: dict[str, dict[str, str]], session: Session
) -> None:
    session.execute(update(FamilyMember).values(status="revoked"))
    session.commit()
    assert sos(client, people, expect=403)["detail"]["code"] == "family_scope"
