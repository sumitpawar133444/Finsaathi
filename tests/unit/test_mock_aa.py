from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pytest

from core.consent.templates import get_template
from integrations.aa.mock import MockAAProvider
from integrations.aa.provider import AAError, SessionRef, WebhookRejected

RAHUL = "+910000000101"
BABA = "+910000000102"


@pytest.fixture
def aa() -> MockAAProvider:
    return MockAAProvider(webhook_secret=b"unit-secret", consent_screen_base_url="http://aa.test/mock-aa")


def request(template: str = "emergency_once", today: date = date(2026, 12, 9)):  # type: ignore[no-untyped-def]
    return get_template(template).build_request(today)


def test_consent_starts_pending_with_a_screen_url(aa: MockAAProvider) -> None:
    handle = aa.create_consent(RAHUL, request())
    assert handle.status == "PENDING"
    assert handle.redirect_url == f"http://aa.test/mock-aa/consents/{handle.handle}"
    assert aa.get_consent_status(handle.handle).status == "PENDING"
    assert aa.drain_webhooks() == []  # no notification for PENDING, like Setu


def test_approval_is_asynchronous_and_signed(aa: MockAAProvider) -> None:
    handle = aa.create_consent(RAHUL, request())
    consent = aa.approve(handle.handle)
    assert consent.consent_id and consent.consent_id != handle.handle
    [webhook] = aa.drain_webhooks()
    event = aa.verify_webhook(webhook.headers, webhook.body)
    assert (event.kind, event.consent_ref, event.status) == ("consent_status", handle.handle, "ACTIVE")


def test_tampered_or_unsigned_webhooks_are_rejected(aa: MockAAProvider) -> None:
    aa.approve(aa.create_consent(RAHUL, request()).handle)
    [webhook] = aa.drain_webhooks()
    forged = webhook.body.replace(b"ACTIVE", b"REVOKED")
    with pytest.raises(WebhookRejected):
        aa.verify_webhook(webhook.headers, forged)
    with pytest.raises(WebhookRejected):
        aa.verify_webhook({}, webhook.body)


def test_rejection_notifies_with_an_error(aa: MockAAProvider) -> None:
    handle = aa.create_consent(RAHUL, request())
    aa.reject(handle.handle)
    [webhook] = aa.drain_webhooks()
    payload = json.loads(webhook.body)
    assert (payload["success"], payload["error"]["code"]) == (False, "UserRejected")
    with pytest.raises(AAError):
        aa.approve(handle.handle)


def test_data_needs_an_active_consent_and_stays_in_range(aa: MockAAProvider) -> None:
    handle = aa.create_consent(RAHUL, request())
    with pytest.raises(AAError, match="PENDING"):
        aa.request_data(handle.handle, date(2026, 6, 9), date(2026, 12, 9))
    consent_id = aa.approve(handle.handle).consent_id
    assert consent_id
    with pytest.raises(AAError, match="outside the consented"):
        aa.request_data(consent_id, date(2025, 1, 1), date(2026, 12, 9))
    session = aa.request_data(consent_id, date(2026, 6, 9), date(2026, 12, 9))
    aa.drain_webhooks()
    fi = aa.fetch_data(session)
    deposits = [item for item in fi if item.fi_type == "DEPOSIT"]
    assert {item.account.masked_number for item in deposits if item.account} == {"XXXXXXXX4521", "XXXXXXXX7710"}
    for item in deposits:
        assert item.account and all(
            date(2026, 6, 9) <= t.txn_date <= date(2026, 12, 9) for t in item.account.transactions
        )


def test_fetching_after_revocation_fails(aa: MockAAProvider) -> None:
    consent_id = aa.approve(aa.create_consent(RAHUL, request()).handle).consent_id
    assert consent_id
    session = aa.request_data(consent_id, date(2026, 6, 9), date(2026, 12, 9))
    aa.revoke_consent(consent_id)
    with pytest.raises(AAError, match="REVOKED"):
        aa.fetch_data(session)
    with pytest.raises(AAError, match="not ready"):
        aa.revoke_consent(consent_id)


def test_unknown_session_is_refused(aa: MockAAProvider) -> None:
    with pytest.raises(AAError, match="Session not found"):
        aa.fetch_data(SessionRef(session_id="nope", consent_id="MOCK-CONSENT-RAHUL-0001"))


def test_fixture_consents_are_preregistered(aa: MockAAProvider) -> None:
    status = aa.get_consent_status("MOCK-CH-RAHUL-0001")
    assert (status.status, status.consent_id) == ("ACTIVE", "MOCK-CONSENT-RAHUL-0001")


def test_baba_shares_his_policy_not_bank_data(aa: MockAAProvider) -> None:
    fi = aa.fi_data_for(BABA, ("INSURANCE_POLICIES", "DEPOSIT"), date(2026, 11, 9), date(2026, 12, 9))
    assert [item.fi_type for item in fi] == ["INSURANCE_POLICIES"]
    policy = fi[0].policy
    assert policy and (policy.sum_insured, policy.room_rent_cap_value) == (Decimal("300000.00"), Decimal("1.00"))
    assert "4.2" in dict(policy.clauses)


def test_unknown_people_have_no_accounts(aa: MockAAProvider) -> None:
    assert aa.fi_data_for("+910000009999", ("DEPOSIT",), date(2026, 1, 1), date(2026, 12, 1)) == []
