"""MockAAProvider: a stand-in Account Aggregator serving the synthetic Rahul/Baba fixture.

It behaves like an AA asynchronously: `create_consent` returns PENDING and a URL to a consent screen
(saathi_api.routers.mock_aa); approval happens later, on that screen or after `auto_approve_seconds`. Status
changes and data readiness arrive as signed webhooks shaped like Setu's notifications (CONSENT_STATUS_UPDATE,
SESSION_STATUS_UPDATE). Webhooks are POSTed to `webhook_url` after `delay_seconds`, or, with no URL, queued in an
outbox that tests deliver explicitly with `drain_webhooks()`.

State is in memory. Consents from the fixture (the seeded cashflow consent) are pre-registered as ACTIVE.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any, Literal

import httpx

from core.clock import IST, utcnow
from core.demo.phones import fixture_phone
from core.fixtures.rahul_scenario import (
    RahulScenario,
    daily_closing_balances,
    expand_transactions,
    load_scenario,
)
from integrations.aa.provider import (
    AAError,
    ConsentHandle,
    ConsentRequest,
    ConsentState,
    ConsentStatus,
    FIAccountData,
    FIData,
    FIHoldingData,
    FIPolicyData,
    FITransaction,
    SessionRef,
    WebhookEvent,
    WebhookRejected,
)

logger = logging.getLogger(__name__)

ALL_CONSENT_TYPES: tuple[str, ...] = ("SUMMARY", "TRANSACTIONS")

SIGNATURE_HEADER = "x-mock-aa-signature"
_WEBHOOK_KINDS: dict[str, Literal["consent_status", "session_status", "ignored"]] = {
    "CONSENT_STATUS_UPDATE": "consent_status",
    "SESSION_STATUS_UPDATE": "session_status",
}


@dataclass
class MockConsent:
    handle: str
    user_ref: str
    request: ConsentRequest
    status: ConsentState = "PENDING"
    consent_id: str | None = None
    created_at: datetime = field(default_factory=utcnow)


@dataclass(frozen=True)
class OutboundWebhook:
    headers: dict[str, str]
    body: bytes


class MockAAProvider:
    name = "mock"

    def __init__(
        self,
        *,
        webhook_secret: bytes,
        consent_screen_base_url: str,
        webhook_url: str | None = None,
        delay_seconds: float = 1.0,
        auto_approve_seconds: float | None = None,
        scenario: RahulScenario | None = None,
        post: Callable[[str, dict[str, str], bytes], None] | None = None,
    ) -> None:
        self._secret = webhook_secret
        self._screen_base = consent_screen_base_url.rstrip("/")
        self._webhook_url = webhook_url
        self._delay = delay_seconds
        self._auto_approve = auto_approve_seconds
        self._scenario = scenario or load_scenario()
        self._post = post or _http_post
        self._lock = threading.RLock()
        self._consents: dict[str, MockConsent] = {}
        self._sessions: dict[str, SessionRef] = {}
        self._ranges: dict[str, tuple[date, date]] = {}
        self._outbox: list[OutboundWebhook] = []
        self._register_fixture_consents()

    # --- AAProvider --------------------------------------------------------------------------------------------

    def create_consent(self, user_ref: str, request: ConsentRequest) -> ConsentHandle:
        handle = f"MOCK-CH-{secrets.token_hex(6).upper()}"
        with self._lock:
            self._consents[handle] = MockConsent(handle=handle, user_ref=user_ref, request=request)
        if self._auto_approve is not None:
            timer = threading.Timer(self._auto_approve, self._auto_approve_now, args=(handle,))
            timer.daemon = True
            timer.start()
        return ConsentHandle(handle=handle, status="PENDING", redirect_url=self.consent_screen_url(handle))

    def get_consent_status(self, handle: str) -> ConsentStatus:
        consent = self._find(handle)
        return ConsentStatus(handle=consent.handle, status=consent.status, consent_id=consent.consent_id)

    def revoke_consent(self, consent_id: str) -> None:
        with self._lock:
            consent = self._find(consent_id)
            if consent.status not in ("ACTIVE", "PAUSED"):
                raise AAError(f"Consent {consent_id!r} is not ready", code="InvalidRequest")
            consent.status = "REVOKED"
        self._notify_consent(consent)

    def request_data(self, consent_id: str, date_from: date, date_to: date) -> SessionRef:
        with self._lock:
            consent = self._find(consent_id)
            if consent.status != "ACTIVE":
                raise AAError(f"Consent {consent_id!r} is {consent.status}", code="InvalidConsentStatus")
            if date_from < consent.request.data_from or date_to > consent.request.data_to:
                raise AAError("Requested range is outside the consented data range", code="InvalidRequest")
            session = SessionRef(session_id=f"MOCK-SESSION-{secrets.token_hex(6).upper()}", consent_id=consent_id)
            self._sessions[session.session_id] = session
            self._ranges[session.session_id] = (date_from, date_to)
        self._enqueue(
            {
                "type": "SESSION_STATUS_UPDATE",
                "consentId": consent.consent_id,
                "consentHandle": consent.handle,
                "dataSessionId": session.session_id,
                "success": True,
                "data": {"status": "COMPLETED", "format": "json"},
                "error": None,
            }
        )
        return session

    def fetch_data(self, session: SessionRef) -> list[FIData]:
        with self._lock:
            known = self._sessions.get(session.session_id)
            if known is None or known.consent_id != session.consent_id:
                raise AAError("Session not found", code="NotFound")
            consent = self._find(session.consent_id)
            if consent.status != "ACTIVE":
                raise AAError(f"Consent {session.consent_id!r} is {consent.status}", code="ConsentRevoked")
            date_from, date_to = self._ranges[session.session_id]
        return self.fi_data_for(
            consent.user_ref, consent.request.fi_types, date_from, date_to, consent.request.consent_types
        )

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        lowered = {key.lower(): value for key, value in headers.items()}
        expected = "sha256=" + hmac.new(self._secret, body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(lowered.get(SIGNATURE_HEADER, ""), expected):
            raise WebhookRejected("bad or missing mock AA signature")
        try:
            payload = json.loads(body)
        except ValueError as error:
            raise WebhookRejected("webhook body is not JSON") from error
        consent_ref = payload.get("consentHandle") or payload.get("consentId")
        if not consent_ref:
            raise WebhookRejected("webhook has no consent reference")
        data = payload.get("data") or {}
        problem = payload.get("error") or {}
        kind = _WEBHOOK_KINDS.get(payload.get("type", ""), "ignored")
        return WebhookEvent(
            kind=kind,
            consent_ref=consent_ref,
            status=data.get("status"),
            session_id=payload.get("dataSessionId"),
            notification_id=payload.get("notificationId"),
            error_code=problem.get("code"),
        )

    # --- Consent screen actions (what the user does on the AA's app) ------------------------------------------

    def consent_screen_url(self, handle: str) -> str:
        return f"{self._screen_base}/consents/{handle}"

    def describe(self, handle: str) -> MockConsent:
        return self._find(handle)

    def approve(self, handle: str) -> MockConsent:
        with self._lock:
            consent = self._find(handle)
            if consent.status != "PENDING":
                raise AAError(f"Consent is {consent.status}, not PENDING", code="InvalidRequest")
            consent.status = "ACTIVE"
            consent.consent_id = f"MOCK-CONSENT-{secrets.token_hex(6).upper()}"
        self._notify_consent(consent)
        return consent

    def reject(self, handle: str) -> MockConsent:
        with self._lock:
            consent = self._find(handle)
            if consent.status != "PENDING":
                raise AAError(f"Consent is {consent.status}, not PENDING", code="InvalidRequest")
            consent.status = "REJECTED"
        self._notify_consent(consent, error={"code": "UserRejected", "message": "reject_not_want_to_share"})
        return consent

    def drain_webhooks(self) -> list[OutboundWebhook]:
        with self._lock:
            pending, self._outbox = self._outbox, []
        return pending

    def sign(self, body: bytes) -> dict[str, str]:
        return {
            "content-type": "application/json",
            SIGNATURE_HEADER: "sha256=" + hmac.new(self._secret, body, hashlib.sha256).hexdigest(),
        }

    # --- Fixture data ------------------------------------------------------------------------------------------

    def fi_data_for(
        self,
        user_ref: str,
        fi_types: tuple[str, ...],
        date_from: date,
        date_to: date,
        consent_types: tuple[str, ...] = ALL_CONSENT_TYPES,
    ) -> list[FIData]:
        return fixture_fi_data(self._scenario, user_ref, fi_types, date_from, date_to, consent_types)

    # --- internals ---------------------------------------------------------------------------------------------

    def _register_fixture_consents(self) -> None:
        for spec in self._scenario.aa_consents:
            request = ConsentRequest(
                purpose_code=spec.purpose_code,
                purpose_text=spec.template,
                fi_types=tuple(spec.fi_types),
                consent_types=tuple(spec.consent_types),
                data_from=spec.data_range_from,
                data_to=spec.data_range_to,
                fetch_type="PERIODIC",
                frequency_seconds=86_400,
                consent_validity_seconds=spec.expires_in_days * 86_400,
                data_life_seconds=90 * 86_400,
            )
            self._consents[spec.consent_handle] = MockConsent(
                handle=spec.consent_handle,
                user_ref=self._scenario.users[spec.user].phone,
                request=request,
                status="ACTIVE",
                consent_id=spec.consent_id,
                created_at=spec.approved_at,
            )

    def _find(self, ref: str) -> MockConsent:
        with self._lock:
            if ref in self._consents:
                return self._consents[ref]
            for consent in self._consents.values():
                if consent.consent_id == ref:
                    return consent
        raise AAError("Consent not found", code="NotFound")

    def _auto_approve_now(self, handle: str) -> None:
        try:
            self.approve(handle)
        except AAError:
            logger.info("mock AA auto-approve skipped for %s (no longer pending)", handle)

    def _notify_consent(self, consent: MockConsent, error: dict[str, str] | None = None) -> None:
        self._enqueue(
            {
                "type": "CONSENT_STATUS_UPDATE",
                "consentId": consent.consent_id or consent.handle,
                "consentHandle": consent.handle,
                "success": error is None,
                "data": None if error else {"status": consent.status},
                "error": error,
            }
        )

    def _enqueue(self, payload: dict[str, Any]) -> None:
        payload = {**payload, "notificationId": secrets.token_hex(8), "timestamp": utcnow().isoformat()}
        body = json.dumps(payload, separators=(",", ":")).encode()
        webhook = OutboundWebhook(headers=self.sign(body), body=body)
        if self._webhook_url is None:
            with self._lock:
                self._outbox.append(webhook)
            return
        url = self._webhook_url
        timer = threading.Timer(self._delay, self._deliver, args=(url, webhook))
        timer.daemon = True
        timer.start()

    def _deliver(self, url: str, webhook: OutboundWebhook) -> None:
        try:
            self._post(url, webhook.headers, webhook.body)
        except Exception:  # a webhook sender must never crash its thread
            logger.exception("mock AA webhook delivery to %s failed", url)


def fixture_fi_data(
    scenario: RahulScenario,
    user_ref: str,
    fi_types: tuple[str, ...],
    date_from: date,
    date_to: date,
    consent_types: tuple[str, ...] = ALL_CONSENT_TYPES,
) -> list[FIData]:
    """The fixture data an AA would return for this user (by phone), FI types, date range and consent types (no
    transactions for a SUMMARY-only consent)."""
    # A demo family's numbers stand for the fixture people they copy (core/demo/phones.py).
    user_key = next(
        (key for key, user in scenario.users.items() if fixture_phone(user.phone) == fixture_phone(user_ref)), None
    )
    if user_key is None:
        return []
    results: list[FIData] = []
    with_transactions = "TRANSACTIONS" in consent_types
    if "DEPOSIT" in fi_types:
        rows = expand_transactions(scenario)
        for account in (a for a in scenario.accounts if a.user == user_key):
            balances = daily_closing_balances(scenario, rows, account.key)
            as_of_day = min(date_to, scenario.transactions.history_end)
            balance = balances.get(as_of_day, Decimal(0))
            as_of = datetime.combine(as_of_day, time(23, 59), tzinfo=IST)
            txns = tuple(
                FITransaction(
                    txn_id=row.ref,
                    txn_date=row.txn_date,
                    amount=row.amount,
                    type=row.type,
                    mode=row.mode,
                    narration=row.narration,
                    counterparty=row.counterparty,
                )
                for row in rows
                if with_transactions and row.account == account.key and date_from <= row.txn_date <= date_to
            )
            results.append(
                FIData(
                    fip_id=account.fip_id,
                    fip_name=account.fip_name,
                    fi_type="DEPOSIT",
                    link_ref=f"MOCK-LINK-{account.key.upper()}",
                    account=FIAccountData(
                        masked_number=account.masked_number,
                        account_type="SAVINGS",
                        current_balance=balance,
                        balance_as_of=as_of,
                        transactions=txns,
                    ),
                    raw=_deposit_raw(account.masked_number, balance, as_of, date_from, date_to, txns),
                )
            )
    if "INSURANCE_POLICIES" in fi_types:
        for policy in (p for p in scenario.policies if p.user == user_key):
            data = FIPolicyData(
                insurer=policy.insurer,
                policy_number_masked=policy.policy_number_masked,
                policy_type=policy.type,
                sum_insured=policy.sum_insured,
                room_rent_cap_type=policy.room_rent_cap_type,
                room_rent_cap_value=policy.room_rent_cap_value,
                copay_pct=policy.copay_pct,
                waiting_periods=dict(policy.waiting_periods),
                renewal_date=policy.renewal_date,
                clauses=tuple((clause.clause_ref, clause.text) for clause in policy.clauses),
            )
            results.append(
                FIData(
                    fip_id="MOCK-FIP-INSURER",
                    fip_name=policy.insurer,
                    fi_type="INSURANCE_POLICIES",
                    link_ref=f"MOCK-LINK-{policy.key.upper()}",
                    policy=data,
                    raw={"synthetic": True, "policy": data.model_dump(mode="json")},
                )
            )
    for spec in scenario.holdings:
        if spec.user != user_key or spec.fi_type not in fi_types:
            continue
        holding = FIHoldingData(
            asset_class=spec.asset_class,
            name=spec.name,
            institution=spec.fip_name,
            masked_ref=spec.masked_ref,
            units=spec.units,
            current_value=spec.current_value,
            cost_value=spec.cost_value,
            valued_on=min(spec.valued_on, date_to),
            details=dict(spec.details),
        )
        results.append(
            FIData(
                fip_id=spec.fip_id,
                fip_name=spec.fip_name,
                fi_type=spec.fi_type,
                link_ref=f"MOCK-LINK-{spec.key.upper()}",
                holding=holding,
                raw={"synthetic": True, "fiType": spec.fi_type, "holding": holding.model_dump(mode="json")},
            )
        )
    return results


def _http_post(url: str, headers: dict[str, str], body: bytes) -> None:
    httpx.post(url, headers=headers, content=body, timeout=10).raise_for_status()


def _deposit_raw(
    masked: str, balance: Decimal, as_of: datetime, date_from: date, date_to: date, txns: tuple[FITransaction, ...]
) -> dict[str, Any]:
    """A ReBIT-style deposit account, as Setu returns it inside `data.account` (synthetic)."""
    return {
        "synthetic": True,
        "account": {
            "type": "deposit",
            "maskedAccNumber": masked,
            "summary": {
                "currentBalance": str(balance),
                "currency": "INR",
                "balanceDateTime": as_of.astimezone(UTC).isoformat(),
                "type": "SAVINGS",
            },
            "transactions": {
                "startDate": date_from.isoformat(),
                "endDate": date_to.isoformat(),
                "transaction": [
                    {
                        "txnId": txn.txn_id,
                        "type": txn.type,
                        "mode": txn.mode,
                        "amount": str(txn.amount),
                        "narration": txn.narration,
                        "transactionTimestamp": datetime.combine(txn.txn_date, time(12), tzinfo=IST).isoformat(),
                        "valueDate": txn.txn_date.isoformat(),
                    }
                    for txn in txns
                ],
            },
        },
    }
