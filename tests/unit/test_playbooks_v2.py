from __future__ import annotations

import pytest
from pydantic import ValidationError

from core.gateway.registry import all_tools
from core.orchestrator.playbooks import Playbook, load_playbooks, match_playbook


def test_family_hospital_sos_matches_the_spec() -> None:
    book = load_playbooks()["family_hospital_sos"]
    assert book.acting_for == "allowed"
    assert book.family_scopes_required == ("view_policy", "raise_claim")
    assert book.aa_consent_template == "family_policy"
    assert {"insurer.get_policy", "insurer.get_coverage", "provider.get_estimate", "aa.fetch_fi_data"} <= set(
        book.context
    )
    assert book.actions == (
        "insurer.submit_cashless_request",
        "nhcx.submit_preauth",
        "lender.create_plan",
        "paytm.create_link",
    )


def test_every_playbook_tool_exists_and_writes_are_only_in_actions() -> None:
    tools = all_tools()
    for book in load_playbooks().values():
        for name in book.context:
            assert tools[name].kind == "read", name
        for name in book.actions:
            assert tools[name].kind == "write", name


def test_intent_matching() -> None:
    assert match_playbook("Baba ko hospital le gaye, surgery hai").playbook == "family_hospital_sos"  # type: ignore[union-attr]
    assert match_playbook("पापा अस्पताल में हैं") is not None
    assert match_playbook("my UPI payment failed") is None


def test_invalid_playbooks_are_rejected() -> None:
    base = {"playbook": "x", "version": 1, "title": "X", "triggers": [], "context": [], "exit": "done"}
    with pytest.raises(ValidationError, match="unknown family scopes"):
        Playbook.model_validate({**base, "family_scopes_required": ["move_owner_money"]})
    with pytest.raises(ValidationError, match="unknown consent template"):
        Playbook.model_validate({**base, "aa_consent_template": "everything"})


def test_tools_on_the_owners_data_always_name_a_scope() -> None:
    for spec in all_tools().values():
        if spec.subject == "owner":
            assert spec.family_scope, spec.name
    assert all_tools()["paytm.debit_owner_account"].family_scope == "move_owner_money"
