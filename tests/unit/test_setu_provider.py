"""SandboxAAProvider against recorded shapes from Setu's docs (no network)."""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from core.consent.templates import get_template
from integrations.aa.provider import AAError, SessionRef, WebhookRejected
from integrations.aa.setu import (
    WEBHOOK_TOKEN_HEADER,
    SandboxAAProvider,
    SetuConfig,
    parse_session_data,
    verify_detached_jws,
)

Handler = Callable[[httpx.Request], httpx.Response]

# Sample from docs.setu.co/data/account-aggregator/api-integration/data-apis (trimmed), plus one failed FIP.
SESSION_SAMPLE: dict[str, Any] = {
    "status": "PARTIAL",
    "format": "json",
    "id": "378ec65c-f558-49fc-89ea-e880c2cf88b3",
    "consentId": "d4f40bd9-a22f-4408-a622-4e8a1e4fbda6",
    "fips": [
        {
            "fipID": "setu-fip",
            "accounts": [
                {
                    "linkRefNumber": "b2329f47-0a6f-4131-adb5-9ef7b4c1ca6a",
                    "maskedAccNumber": "XXXXXX4373",
                    "FIstatus": "READY",
                    "data": {
                        "account": {
                            "type": "deposit",
                            "maskedAccNumber": "XXXXXX4373",
                            "summary": {
                                "currentBalance": "101666.33",
                                "balanceDateTime": "2020-06-22T07:50:00+00:00",
                                "type": "SAVINGS",
                            },
                            "transactions": {
                                "transaction": [
                                    {
                                        "amount": "33834.65",
                                        "mode": "UPI",
                                        "narration": "UPI/CR/457233689286/Gatik Yohannan/CZBR/64321752",
                                        "reference": "966712146",
                                        "transactionTimestamp": "2020-05-08T11:05:29+00:00",
                                        "txnId": "EUCE23840883221703",
                                        "type": "CREDIT",
                                        "valueDate": "2020-05-09T11:05:29+00:00",
                                    },
                                    {
                                        "amount": "500",
                                        "mode": "ATM",
                                        "narration": "ATM WDL",
                                        "transactionTimestamp": "2020-05-08T20:00:00+00:00",
                                        "txnId": "T2",
                                        "type": "DEBIT",
                                    },
                                ]
                            },
                        }
                    },
                }
            ],
        },
        {"fipID": "ACME-FIP", "accounts": [{"maskedAccNumber": "XXXXXX4373", "FIstatus": "FAILED", "data": None}]},
    ],
}


TOKEN_PATH = "/users/login"


def make_provider(
    handler: Handler, *, token: Callable[[int], str] = lambda n: f"tok-{n}", **overrides: Any
) -> tuple[SandboxAAProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == TOKEN_PATH:
            return httpx.Response(200, json={"access_token": token(len(seen))})
        return handler(request)

    config = SetuConfig(
        client_id="cid",
        client_secret="secret",
        product_instance_id="pid",
        redirect_url="saathi://back",
        webhook_token="hook-token",
        **overrides,
    )
    return SandboxAAProvider(config, http=httpx.Client(transport=httpx.MockTransport(record))), seen


def api_calls(seen: list[httpx.Request]) -> list[httpx.Request]:
    return [request for request in seen if request.url.path != TOKEN_PATH]


def token_calls(seen: list[httpx.Request]) -> list[httpx.Request]:
    return [request for request in seen if request.url.path == TOKEN_PATH]


def jwt(exp: int) -> str:
    def part(data: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    return f"{part({'alg': 'HS256'})}.{part({'exp': exp})}.c2ln"


def test_create_consent_sends_the_documented_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            201, json={"id": "c-1", "url": "https://fiu-sandbox.setu.co/v2/consents/webview/c-1", "status": "PENDING"}
        )

    provider, seen = make_provider(handler)
    handle = provider.create_consent("+919876543210", get_template("cashflow_alerts").build_request(date(2026, 12, 2)))
    assert (handle.handle, handle.consent_id, handle.status) == ("c-1", "c-1", "PENDING")
    [call] = api_calls(seen)
    assert (call.method, str(call.url)) == ("POST", "https://fiu-sandbox.setu.co/v2/consents")
    assert call.headers["authorization"] == "Bearer tok-1"
    assert call.headers["x-product-instance-id"] == "pid"
    body = json.loads(call.content)
    assert body["vua"] == "9876543210"
    assert body["fiTypes"] == ["DEPOSIT"]
    assert body["fetchType"] == "PERIODIC"
    assert body["consentTypes"] == ["SUMMARY", "TRANSACTIONS"]
    assert body["consentDuration"] == {"unit": "DAY", "value": "90"}
    assert body["dataLife"] == {"unit": "DAY", "value": 90}
    assert body["dataRange"] == {"from": "2025-12-01T18:30:00.000Z", "to": "2026-12-02T18:29:59.000Z"}
    assert {"key": "purposeCode", "value": "104"} in body["context"]
    assert not any(item["key"] == "fipId" for item in body["context"])
    assert body["redirectUrl"] == "saathi://back"


def test_a_consent_can_pre_select_the_test_bank_by_fip_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"id": "c-2", "url": "https://fiu-sandbox.setu.co/x", "status": "PENDING"})

    provider, seen = make_provider(handler)
    request = get_template("cashflow_alerts").build_request(date(2026, 12, 2), fip_ids=("setu-fip-2", "setu-fip"))
    provider.create_consent("9999999999", request)
    body = json.loads(api_calls(seen)[0].content)
    assert {"key": "fipId", "value": "setu-fip-2,setu-fip"} in body["context"]
    assert {"key": "purposeCode", "value": "104"} in body["context"]


def test_token_is_cached_and_refreshed_after_a_401() -> None:
    responses = iter(
        [
            httpx.Response(200, json={"id": "c-1", "status": "ACTIVE"}),
            httpx.Response(401, json={}),
            httpx.Response(200, json={"id": "c-1", "status": "REVOKED"}),
        ]
    )
    provider, seen = make_provider(lambda request: next(responses))
    assert provider.get_consent_status("c-1").status == "ACTIVE"
    assert provider.get_consent_status("c-1").status == "REVOKED"
    tokens = token_calls(seen)
    assert len(tokens) == 2  # once at start, once after the 401
    assert api_calls(seen)[-1].headers["authorization"] == "Bearer tok-4"


def test_token_comes_from_users_login_with_the_bridge_credentials() -> None:
    provider, seen = make_provider(lambda request: httpx.Response(200, json={"id": "c-1", "status": "ACTIVE"}))
    provider.get_consent_status("c-1")
    [login] = token_calls(seen)
    assert (login.method, str(login.url)) == ("POST", "https://fiu-sandbox.setu.co/users/login")
    assert login.headers["client"] == "bridge"
    assert json.loads(login.content) == {"clientID": "cid", "secret": "secret", "grant_type": "client_credentials"}
    assert "authorization" not in login.headers


def test_a_jwt_token_is_reused_until_shortly_before_it_expires() -> None:
    now = int(time.time())
    provider, seen = make_provider(
        lambda request: httpx.Response(200, json={"id": "c-1", "status": "ACTIVE"}), token=lambda n: jwt(now + 3600)
    )
    for _ in range(3):
        provider.get_consent_status("c-1")
    assert len(token_calls(seen)) == 1

    soon, seen_soon = make_provider(
        lambda request: httpx.Response(200, json={"id": "c-1", "status": "ACTIVE"}), token=lambda n: jwt(now + 30)
    )
    for _ in range(2):
        soon.get_consent_status("c-1")
    assert len(token_calls(seen_soon)) == 2, "a token within a minute of expiry is replaced before use"


def test_refused_credentials_are_a_clear_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "Unauthorized"})

    provider = SandboxAAProvider(
        SetuConfig(client_id="c", client_secret="s", product_instance_id="p", redirect_url="r", webhook_token="t"),
        http=httpx.Client(transport=httpx.MockTransport(refuse)),
    )
    with pytest.raises(AAError, match="refused the Bridge credentials") as refused:
        provider.authenticate()
    assert refused.value.code == "Unauthorized"


def test_a_configured_token_url_wins() -> None:
    provider, seen = make_provider(
        lambda request: httpx.Response(200, json={"id": "c-1", "status": "ACTIVE"}),
        token_url="https://auth.example.test/users/login",
    )
    provider.get_consent_status("c-1")
    assert seen[0].url.host == "auth.example.test"


def test_initiated_status_is_accepted() -> None:
    provider, _ = make_provider(lambda request: httpx.Response(200, json={"id": "c-1", "status": "INITIATED"}))
    assert provider.get_consent_status("c-1").status == "INITIATED"


def test_errors_carry_setu_codes_and_retryability() -> None:
    provider, _ = make_provider(
        lambda request: httpx.Response(404, json={"errorCode": "NotFound", "errorMsg": "Consent not found"})
    )
    with pytest.raises(AAError) as missing:
        provider.revoke_consent("nope")
    assert (missing.value.code, missing.value.retryable) == ("NotFound", False)
    provider, _ = make_provider(lambda request: httpx.Response(500, json={"errorCode": "InternalServerError"}))
    with pytest.raises(AAError) as down:
        provider.get_consent_status("c-1")
    assert down.value.retryable


def test_revoke_and_session_paths() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/revoke"):
            return httpx.Response(200, json={"status": "REVOKED"})
        if request.url.path == "/v2/sessions":
            return httpx.Response(201, json={"id": "s-1", "status": "PENDING", "consentId": "c-1"})
        return httpx.Response(200, json=SESSION_SAMPLE)

    provider, seen = make_provider(handler)
    provider.revoke_consent("c-1")
    session = provider.request_data("c-1", date(2026, 6, 9), date(2026, 12, 9))
    assert session == SessionRef(session_id="s-1", consent_id="c-1", status="PENDING")
    assert json.loads(api_calls(seen)[1].content)["format"] == "json"
    fi = provider.fetch_data(session)
    assert [str(call.url.path) for call in api_calls(seen)] == [
        "/v2/consents/c-1/revoke",
        "/v2/sessions",
        "/v2/sessions/s-1",
    ]
    assert len(fi) == 1


def test_parse_session_data_maps_deposits_and_skips_failed_fips() -> None:
    [item] = parse_session_data(SESSION_SAMPLE)
    assert (item.fip_id, item.fi_type, item.link_ref) == ("setu-fip", "DEPOSIT", "b2329f47-0a6f-4131-adb5-9ef7b4c1ca6a")
    assert item.account is not None
    assert item.account.current_balance == Decimal("101666.33")
    first, second = item.account.transactions
    assert (first.txn_id, first.amount, first.type, first.txn_date) == (
        "EUCE23840883221703",
        Decimal("33834.65"),
        "CREDIT",
        date(2020, 5, 8),
    )
    assert first.counterparty is None  # not in the ReBIT schema; normalisation derives it from the narration
    assert second.txn_date == date(2020, 5, 9)  # 20:00 UTC is 01:30 the next day in India
    assert item.raw["account"]["type"] == "deposit"


def test_fetch_refuses_sessions_that_are_not_ready() -> None:
    provider, _ = make_provider(lambda request: httpx.Response(200, json={"status": "PENDING", "fips": []}))
    with pytest.raises(AAError, match="PENDING"):
        provider.fetch_data(SessionRef(session_id="s-1", consent_id="c-1"))


CONSENT_NOTIFICATION = {
    "data": {"status": "ACTIVE", "detail": {"accounts": []}},
    "timestamp": "2023-04-03T09:14:43.323Z",
    "success": True,
    "type": "CONSENT_STATUS_UPDATE",
    "error": None,
    "consentId": "c16cc10e-eae3-4277-96e1-64c0ed21c53e",
}
SESSION_NOTIFICATION = {
    "data": {"status": "COMPLETED", "fips": [], "format": "json"},
    "dataSessionId": "32d40afc-4795-495d-8ca4-d817d730e5b5",
    "success": True,
    "type": "SESSION_STATUS_UPDATE",
    "consentId": "c16cc10e-eae3-4277-96e1-64c0ed21c53e",
}


def test_webhooks_need_the_shared_token() -> None:
    provider, _ = make_provider(lambda request: httpx.Response(500))
    body = json.dumps(CONSENT_NOTIFICATION).encode()
    with pytest.raises(WebhookRejected, match="token"):
        provider.verify_webhook({}, body)
    with pytest.raises(WebhookRejected, match="token"):
        provider.verify_webhook({WEBHOOK_TOKEN_HEADER: "guess"}, body)
    event = provider.verify_webhook({WEBHOOK_TOKEN_HEADER: "hook-token"}, body)
    assert (event.kind, event.status, event.consent_ref) == (
        "consent_status",
        "ACTIVE",
        CONSENT_NOTIFICATION["consentId"],
    )
    session_event = provider.verify_webhook(
        {WEBHOOK_TOKEN_HEADER: "hook-token"}, json.dumps(SESSION_NOTIFICATION).encode()
    )
    assert (session_event.kind, session_event.status, session_event.session_id) == (
        "session_status",
        "COMPLETED",
        "32d40afc-4795-495d-8ca4-d817d730e5b5",
    )
    ignored = provider.verify_webhook(
        {WEBHOOK_TOKEN_HEADER: "hook-token"}, json.dumps({"type": "FI_DATA_READY", "consentId": "c"}).encode()
    )
    assert ignored.kind == "ignored"


def _detached_jws(body: bytes, key: rsa.RSAPrivateKey, alg: str = "RS256") -> str:
    def b64(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    header = b64(json.dumps({"alg": alg, "typ": "JWT"}).encode())
    signature = key.sign(f"{header}.{b64(body)}".encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{header}..{b64(signature)}"


def test_detached_jws_verification() -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    body = b'{"type":"CONSENT_STATUS_UPDATE"}'
    signature = _detached_jws(body, key)
    assert verify_detached_jws(signature, body, key.public_key())
    assert not verify_detached_jws(signature, body + b" ", key.public_key())
    assert not verify_detached_jws(signature, body, other.public_key())
    assert not verify_detached_jws(_detached_jws(body, key, alg="HS256"), body, key.public_key())
    assert not verify_detached_jws("not-a-jws", body, key.public_key())


def test_webhooks_need_a_valid_jws_when_a_key_is_configured() -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    provider, _ = make_provider(lambda request: httpx.Response(500), jws_public_key_pem=pem)
    body = json.dumps(CONSENT_NOTIFICATION).encode()
    with pytest.raises(WebhookRejected, match="jws"):
        provider.verify_webhook({WEBHOOK_TOKEN_HEADER: "hook-token"}, body)
    headers = {WEBHOOK_TOKEN_HEADER: "hook-token", "x-jws-signature": _detached_jws(body, key)}
    assert provider.verify_webhook(headers, body).status == "ACTIVE"


@pytest.mark.parametrize(("phone", "vua"), [("+919876543210", "9876543210"), ("9876543210", "9876543210")])
def test_vua_is_the_bare_mobile(phone: str, vua: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["vua"] == vua
        return httpx.Response(201, json={"id": "c", "url": "u", "status": "PENDING"})

    provider, _ = make_provider(handler)
    provider.create_consent(phone, get_template("emergency_once").build_request(date(2026, 12, 9)))


def test_rejects_non_indian_numbers_and_missing_webhook_token() -> None:
    provider, _ = make_provider(lambda request: httpx.Response(500))
    with pytest.raises(AAError, match="Indian mobile"):
        provider.create_consent("+14155550100", get_template("emergency_once").build_request(date(2026, 12, 9)))
    with pytest.raises(AAError, match="SETU_WEBHOOK_TOKEN"):
        SandboxAAProvider(
            SetuConfig(client_id="c", client_secret="s", product_instance_id="p", redirect_url="r", webhook_token="")
        )
