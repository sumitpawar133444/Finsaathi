"""The G3 fallback end to end: Saathi's unchanged NHCX client against the local standards-compliant claim exchange,
with signed callbacks verified and every fact labelled "sandbox access pending"."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import get_settings
from db.models import NHCXMessage
from gemini.claims_exchange.main import ExchangeSettings, build_exchange, create_app, get_exchange
from gemini.claims_exchange.service import LocalExchange
from integrations.nhcx.exchange import LOCAL_LABEL, set_exchange
from integrations.nhcx.exchange import build_exchange as build_client_exchange
from tests.integration.test_nhcx_flow import approve, open_sos, people, save_details

__all__ = ["people"]
SECRET = "local-exchange-test-secret"


@pytest.fixture
def local(tmp_path: Path) -> Iterator[tuple[LocalExchange, TestClient]]:
    settings = ExchangeSettings(
        NHCX_LOCAL_KEYS_DIR=tmp_path / "keys",
        ABDM_CLIENT_ID="saathi-local",
        ABDM_CLIENT_SECRET=SECRET,
        NHCX_LOCAL_PROVIDER_CALLBACK_URL="http://testserver/nhcx",
        NHCX_LOCAL_DECISION_DELAY_SECONDS=0,
    )
    exchange = build_exchange(settings)
    exchange.post = None
    app = create_app()
    app.dependency_overrides[get_exchange] = lambda: exchange
    with TestClient(app) as http:
        client_settings = get_settings().model_copy(
            update={
                "integrations_mode": "sandbox",
                "nhcx_target": "local",
                "abdm_client_id": "",
                "abdm_client_secret": SecretStr(SECRET),
                "nhcx_local_url": "http://exchange.local",
                "nhcx_local_keys_dir": settings.keys_dir,
                # The sandbox settings stay as they are and are ignored.
                "nhcx_payer_code": "1000003538@hcx",
            }
        )
        set_exchange(build_client_exchange(client_settings, http=http))
        yield exchange, http
    set_exchange(None, reset=True)


def deliver(client: TestClient, exchange: LocalExchange) -> list[dict[str, Any]]:
    receipts = []
    for delivery in exchange.drain():
        response = client.post(
            delivery.url.removeprefix("http://testserver"), json=delivery.body, headers=delivery.headers
        )
        assert response.status_code == 202, response.text
        receipts.append(response.json())
    return receipts


def test_the_unchanged_client_round_trips_through_the_local_exchange(
    client: TestClient,
    people: dict[str, dict[str, str]],
    local: tuple[LocalExchange, TestClient],
    session: Session,
) -> None:
    exchange, _ = local
    case = save_details(client, people, open_sos(client, people)["id"])
    assert "nhcx.submit_preauth" in next(o for o in case["options"] if o["recommended"])["writes"]

    eligibility = client.post(f"/cases/{case['id']}/nhcx/eligibility", headers=people["rahul"], json={})
    assert eligibility.status_code == 202, eligibility.text
    assert eligibility.json()["exchange"] == LOCAL_LABEL
    deliver(client, exchange)

    approve(client, people, client.get(f"/cases/{case['id']}", headers=people["rahul"]).json())
    acknowledged, _ = deliver(client, exchange)
    assert acknowledged["result"]["entity_type"] == "preauth"

    view = client.get(f"/cases/{case['id']}", headers=people["rahul"]).json()
    assert view["plan"]["preauth"]["status"] == "approved"
    assert view["plan"]["preauth"]["source_label"] == LOCAL_LABEL
    # The exchange signs its callbacks, so here (unlike the offline exchange) the caller is verified.
    assert view["plan"]["preauth"]["caller_verified"] is True
    cover = next(f for f in view["facts"] if f["key"] == "cashless_approved" and not f["superseded"])
    assert cover["source"] == "nhcx-local" and cover["value"]["amount"] == "110000.00"

    messages = session.execute(select(NHCXMessage).order_by(NHCXMessage.created_at)).scalars().all()
    assert [(m.direction, m.outcome) for m in messages] == [
        ("outbound", "request.queued"),
        ("inbound", "in_force"),
        ("outbound", "request.queued"),
        ("inbound", "acknowledged"),
        ("inbound", "approved"),
    ]
    assert all(m.authenticated for m in messages if m.direction == "inbound")
    assert all(m.exchange == "nhcx-local" for m in messages)
    assert [e["event"] for e in exchange.log] == ["received", "delivered"] * 1 + ["received", "delivered", "delivered"]


def test_callbacks_not_signed_by_the_exchange_are_refused(
    client: TestClient,
    people: dict[str, dict[str, str]],
    local: tuple[LocalExchange, TestClient],
) -> None:
    exchange, _ = local
    case = save_details(client, people, open_sos(client, people)["id"])
    client.post(f"/cases/{case['id']}/nhcx/eligibility", headers=people["rahul"], json={})
    (delivery,) = exchange.drain()
    stranger = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode(
        {"exp": 4102444800},
        stranger.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ),
        algorithm="RS256",
    )
    path = delivery.url.removeprefix("http://testserver")
    assert client.post(path, json=delivery.body, headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    assert client.post(path, json=delivery.body).status_code == 401
    assert client.post(path, json=delivery.body, headers=delivery.headers).status_code == 202


def test_the_exchange_enforces_the_protocol(local: tuple[LocalExchange, TestClient]) -> None:
    exchange, http = local
    headers = {"REQUEST-ID": "r-1", "TIMESTAMP": "2026-12-02T09:00:00.000Z", "X-CM-ID": "sbx"}
    body = {"clientId": "saathi-local", "clientSecret": SECRET, "grantType": "client_credentials"}
    assert http.post("/api/hiecm/gateway/v3/sessions", json=body, headers={"X-CM-ID": "sbx"}).status_code == 400
    assert (
        http.post("/api/hiecm/gateway/v3/sessions", json={**body, "clientSecret": "x"}, headers=headers).status_code
        == 401
    )
    token = http.post("/api/hiecm/gateway/v3/sessions", json=body, headers=headers).json()["accessToken"]
    auth = {"bearer_auth": f"Bearer {token}"}

    assert (
        http.post("/participanthcxservice/fetch/certs", json={"participantid": exchange.payer_code}).status_code == 401
    )
    cert = http.post("/participanthcxservice/fetch/certs", json={"participantid": exchange.payer_code}, headers=auth)
    assert cert.json()["_body"].startswith("-----BEGIN CERTIFICATE-----")

    refused = http.post("/hcx/v1/preauth/submit", json={"payload": "not-a-jwe"}, headers=auth)
    assert refused.status_code == 400 and refused.json()["error"]["code"] == "LOCAL-INVALID-JWE"
    listed = http.get("/participanthcxservice/participants").json()
    assert listed["label"] == LOCAL_LABEL and {p["role"] for p in listed["participants"]} == {"provider", "payer"}
    assert json.dumps(listed).count("BEGIN") == 0
