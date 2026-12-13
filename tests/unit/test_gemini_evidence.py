from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any, cast

from google.adk.tools.tool_context import ToolContext
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.clock import get_clock, parse_travel_target
from db.models import AAConsent, AuditLog
from gemini.agents.finsaathi.tools import check_bank_balance
from gemini.integrations.aa.evidence import OWN_TOOL, OWNER_TOOL, bank_position
from saathi_api.seed.rahul import seed_rahul


def seeded(session: Session) -> dict[str, uuid.UUID]:
    users = seed_rahul(session).users
    session.commit()
    return users


def audit(session: Session, user_id: uuid.UUID) -> list[tuple[str, str | None]]:
    session.expire_all()
    rows = session.execute(
        select(AuditLog.action, AuditLog.tool).where(AuditLog.actor_user_id == user_id).order_by(AuditLog.seq)
    ).all()
    return [(action, tool) for action, tool in rows if action.startswith("gateway.")]


def test_own_balances_and_bills_come_with_their_sources(session: Session) -> None:
    get_clock().travel_to(parse_travel_target("2026-12-02T19:30"), freeze=True)
    rahul = seeded(session)["rahul"]
    result = bank_position(str(rahul))
    assert (result["status"], result["retryable"]) == ("ok", False)
    assert result["accounts"], "the seeded consent covers Rahul's salary account"
    for row in [*result["accounts"], *result["obligations"]]:
        assert {"source", "source_ref", "observed_at"} <= set(row)
    emi = next(item for item in result["obligations"] if item["category"] == "emi")
    # The weekday is never left to a model.
    assert (emi["date"], emi["due"]) == ("2026-12-05", "Saturday 5 December 2026")
    assert float(result["liquid_balance"]) > 0
    assert result["evidence"]["source_ref"].startswith(f"{OWN_TOOL}#")
    assert audit(session, rahul) == [("gateway.allow", OWN_TOOL)]


def test_a_parents_accounts_need_their_view_accounts_permission(session: Session) -> None:
    rahul = seeded(session)["rahul"]
    result = bank_position(str(rahul), person="baba")
    assert result["status"] == "family_scope"
    assert "permission" in result["message"]
    assert "accounts" not in result
    assert audit(session, rahul) == [("gateway.deny", OWNER_TOOL)], "the refusal is kept in the audit log"


def test_an_unknown_person_lists_who_they_can_ask_about(session: Session) -> None:
    rahul = seeded(session)["rahul"]
    result = bank_position(str(rahul), person="Aai")
    assert (result["status"], result["people"]) == ("unknown_person", ["Baba"])
    assert audit(session, rahul) == []


def test_without_an_active_consent_there_are_no_figures(session: Session) -> None:
    rahul = seeded(session)["rahul"]
    session.execute(update(AAConsent).where(AAConsent.user_id == rahul).values(status="REVOKED"))
    session.commit()
    result = bank_position(str(rahul))
    assert result["status"] == "consent_required"
    assert "link their bank" in result["message"]
    assert "liquid_balance" not in result


def test_the_agent_tool_acts_for_the_signed_in_user_from_session_state(session: Session) -> None:
    rahul = seeded(session)["rahul"]

    def context(state: dict[str, Any]) -> ToolContext:
        return cast(ToolContext, SimpleNamespace(state=state))

    assert check_bank_balance(context({}))["status"] == "not_signed_in"
    result = check_bank_balance(context({"user_id": str(rahul)}), window_days=7)
    assert result["status"] == "ok"
    assert result["window"].count("..") == 1
