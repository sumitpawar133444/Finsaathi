"""NHCX sandbox client (G3) against a mock transport: session token, certificates, exchange calls, callback JWT."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jwcrypto import jwk

from integrations.nhcx.client import NHCXClient, NHCXConfig, NHCXError
from integrations.nhcx.exchange import SandboxExchange
from integrations.nhcx.jwe import open_message, private_key_from_pem
from integrations.nhcx.protocol import PREAUTH_SUBMIT, new_request

GATEWAY = "https://dev.abdm.gov.in"
EXCHANGE = "https://apisbx.abdm.gov.in/hcx"
REGISTRY = "https://apisbx.abdm.gov.in/pmjay/sbxhcx/participanthcxservice"


def _key() -> tuple[rsa.RSAPrivateKey, str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    public = (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return key, private, public


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 9, 2, 10, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


class FakeNHCX:
    """Records requests; answers like the sandbox pages show."""

    def __init__(self, payer_public_pem: str) -> None:
        self.requests: list[httpx.Request] = []
        self.tokens = 0
        self.reject_next_with_401 = 0
        self.payer_public_pem = payer_public_pem
        self.registry_body: dict[str, Any] | None = None
        self.exchange_status = 202
        self.exchange_body: dict[str, Any] = {
            "timestamp": "09/12/2026 07:40:30:123",
            "result": {"protocol_status": "request.queued", "entity_type": "preauth"},
            "error": {"code": "", "message": ""},
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        if url == f"{GATEWAY}/api/hiecm/gateway/v3/sessions":
            self.tokens += 1
            return httpx.Response(200, json={"accessToken": f"token-{self.tokens}", "expiresIn": 1200})
        if self.reject_next_with_401:
            self.reject_next_with_401 -= 1
            return httpx.Response(401, json={"error": {"code": "Unauthorized"}})
        if url == f"{REGISTRY}/fetch/certs":
            body = self.registry_body or {"_contentType": "string", "_body": self.payer_public_pem}
            return httpx.Response(200, json=body)
        if url.startswith(EXCHANGE):
            return httpx.Response(self.exchange_status, json=self.exchange_body)
        return httpx.Response(404)

    def of(self, suffix: str) -> list[httpx.Request]:
        return [r for r in self.requests if str(r.url).endswith(suffix)]


def _client(fake: FakeNHCX, clock: Clock, **config: Any) -> NHCXClient:
    return NHCXClient(
        NHCXConfig(
            gateway_url=GATEWAY,
            exchange_url=EXCHANGE,
            participant_service_url=REGISTRY,
            cm_id="sbx",
            client_id="SBX_SYNTHETIC",
            client_secret="synthetic-secret",
            **config,
        ),
        http=httpx.Client(transport=httpx.MockTransport(fake.handler)),
        clock=clock,
    )


@pytest.fixture
def payer() -> tuple[str, str]:
    _, private, public = _key()
    return private, public


def test_the_session_call_matches_the_abdm_gateway_contract(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    assert _client(fake, clock).authenticate() == "token-1"
    (call,) = fake.of("/sessions")
    assert call.method == "POST"
    assert json.loads(call.content) == {
        "clientId": "SBX_SYNTHETIC",
        "clientSecret": "synthetic-secret",
        "grantType": "client_credentials",
    }
    assert call.headers["X-CM-ID"] == "sbx"
    assert re.fullmatch(r"[0-9a-f-]{36}", call.headers["REQUEST-ID"])
    assert call.headers["TIMESTAMP"] == "2026-12-09T02:10:00.000Z"


def test_the_token_is_reused_then_refreshed_two_minutes_before_expiry(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    client = _client(fake, clock)
    client.authenticate()
    clock.now += timedelta(minutes=17, seconds=59)
    assert client.authenticate() == "token-1"
    clock.now += timedelta(seconds=2)
    assert client.authenticate() == "token-2"


def test_calls_carry_bearer_auth_and_retry_once_on_401(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    client = _client(fake, clock)
    fake.reject_next_with_401 = 1
    ack = client.send(PREAUTH_SUBMIT, "a.b.c.d.e")
    assert ack.http_status == 202 and ack.protocol_status == "request.queued"
    first, second = fake.of("/v1/preauth/submit")
    assert first.headers["bearer_auth"] == "Bearer token-1" and second.headers["bearer_auth"] == "Bearer token-2"
    assert "authorization" not in second.headers
    assert json.loads(second.content) == {"payload": "a.b.c.d.e"}

    fake.reject_next_with_401 = 2
    with pytest.raises(NHCXError, match="twice"):
        client.send(PREAUTH_SUBMIT, "a.b.c.d.e")


def test_refused_credentials_name_the_settings_to_check(payer: tuple[str, str]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    client = NHCXClient(
        NHCXConfig(
            gateway_url=GATEWAY,
            exchange_url=EXCHANGE,
            participant_service_url=REGISTRY,
            cm_id="sbx",
            client_id="x",
            client_secret="y",
        ),
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(NHCXError, match="ABDM_CLIENT_ID"):
        client.authenticate()


def test_exchange_errors_keep_the_nhcx_code(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    fake.exchange_status = 400
    fake.exchange_body = {"error": {"code": "PAYR-1027", "message": "Item element id missing"}}
    with pytest.raises(NHCXError) as raised:
        _client(fake, clock).send(PREAUTH_SUBMIT, "a.b.c.d.e")
    assert raised.value.code == "PAYR-1027" and not raised.value.retryable
    fake.exchange_status = 503
    with pytest.raises(NHCXError) as raised:
        _client(fake, clock).send(PREAUTH_SUBMIT, "a.b.c.d.e")
    assert raised.value.retryable


def test_certificates_are_fetched_by_participant_code_and_cached_a_day(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    client = _client(fake, clock)
    client.public_key("1000003538@hcx")
    client.public_key("1000003538@hcx")
    (call,) = fake.of("/fetch/certs")
    assert json.loads(call.content) == {"participantid": "1000003538@hcx"}
    assert call.headers["Accept"] == "application/json"
    clock.now += timedelta(hours=24, seconds=1)
    client.public_key("1000003538@hcx")
    assert len(fake.of("/fetch/certs")) == 2


def test_the_sandbox_registry_answer_with_crlf_line_breaks_gives_the_key(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    fake.registry_body = {
        "encryption_cert": payer[1].replace("\n", "\r\n"),
        "participant_name": "Sandbox payer",
        "participant_id": "1518@hcx",
    }
    key = _client(fake, clock).public_key("1518@hcx")
    assert key.thumbprint() == jwk.JWK.from_pem(payer[1].encode()).thumbprint()


def test_a_registry_answer_without_a_key_is_an_error(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX("nothing here"), Clock()
    with pytest.raises(NHCXError, match="no certificate"):
        _client(fake, clock).public_key("1000003538@hcx")


def test_the_sandbox_exchange_seals_to_the_registry_key(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    _, ours, _ = _key()
    exchange = SandboxExchange(_client(fake, clock), private_key_from_pem(ours), "1000004446@hcx", "1000003538@hcx")
    envelope = new_request("1000004446@hcx", "1000003538@hcx", clock.now, workflow_id="12", use_case="New")
    sent = exchange.submit(PREAUTH_SUBMIT, {"resourceType": "Bundle"}, envelope)
    assert sent.envelope is envelope
    (call,) = fake.of("/v1/preauth/submit")
    header, bundle = open_message(json.loads(call.content)["payload"], private_key_from_pem(payer[0]))
    assert bundle == {"resourceType": "Bundle"} and header["x-hcx-api_call_id"] == envelope.api_call_id


def test_a_rotated_payer_key_is_refetched_once(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    _, ours, _ = _key()
    exchange = SandboxExchange(_client(fake, clock), private_key_from_pem(ours), "p@hcx", "1000003538@hcx")
    fake.exchange_status = 400
    fake.exchange_body = {"error": {"code": "PAYR-1001", "message": "cannot decrypt"}}
    with pytest.raises(NHCXError):
        exchange.submit(PREAUTH_SUBMIT, {}, new_request("p@hcx", "1000003538@hcx", clock.now))
    assert len(fake.of("/fetch/certs")) == 2 and len(fake.of("/v1/preauth/submit")) == 2


def test_the_exchange_is_built_from_settings_only_when_it_can_work(payer: tuple[str, str]) -> None:
    from pydantic import SecretStr

    from core.config import get_settings
    from integrations.nhcx.exchange import build_exchange
    from integrations.nhcx.offline import OfflineExchange

    base = get_settings().model_copy(update={"integrations_mode": "sandbox"})
    assert build_exchange(base) is None
    configured = base.model_copy(
        update={
            "abdm_client_id": "SBX_SYNTHETIC",
            "abdm_client_secret": SecretStr("synthetic-secret"),
            "nhcx_participant_code": "1000004446@hcx",
            "nhcx_private_key_pem": SecretStr(payer[0].replace("\n", "\\n")),
        }
    )
    sandbox = build_exchange(configured)
    assert isinstance(sandbox, SandboxExchange) and not sandbox.verifies_callbacks
    with pytest.raises(NHCXError, match="NHCX_CALLBACK_PUBLIC_KEY_PEM"):
        build_exchange(configured.model_copy(update={"env": "production"}))
    _, _, signer_public = _key()
    verified = configured.model_copy(update={"env": "production", "nhcx_callback_public_key_pem": signer_public})
    built = build_exchange(verified)
    assert built is not None and built.verifies_callbacks
    assert isinstance(build_exchange(base.model_copy(update={"integrations_mode": "offline"})), OfflineExchange)
    with pytest.raises(NHCXError, match="offline"):
        build_exchange(base.model_copy(update={"integrations_mode": "offline", "env": "production"}))


def test_callback_tokens_are_checked_once_a_key_is_configured(payer: tuple[str, str]) -> None:
    fake, clock = FakeNHCX(payer[1]), Clock()
    assert _client(fake, clock).verify_callback({}) is True

    signer, _, signer_public = _key()
    client = _client(fake, clock, callback_public_key_pem=signer_public)
    assert client.verifies_callbacks
    good = jwt.encode({"exp": datetime.now(UTC) + timedelta(minutes=5)}, signer, algorithm="RS256")
    expired = jwt.encode({"exp": datetime.now(UTC) - timedelta(minutes=5)}, signer, algorithm="RS256")
    stranger, _, _ = _key()
    forged = jwt.encode({"exp": datetime.now(UTC) + timedelta(minutes=5)}, stranger, algorithm="RS256")
    assert client.verify_callback({"Authorization": f"Bearer {good}"}) is True
    assert client.verify_callback({"authorization": good}) is True
    assert client.verify_callback({"Authorization": f"Bearer {expired}"}) is False
    assert client.verify_callback({"Authorization": f"Bearer {forged}"}) is False
    assert client.verify_callback({}) is False
