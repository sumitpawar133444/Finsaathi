"""NHCX JWE and envelope (G3): RSA-OAEP-256/A256GCM compact JWE, the x-hcx- header, timestamps, callbacks, receipts."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from jwcrypto import jwe as jwcrypto_jwe
from jwcrypto import jwk
from jwcrypto.common import json_encode

from integrations.nhcx.jwe import (
    JWEError,
    open_message,
    private_key_from_pem,
    public_key_from_pem,
    read_header,
    seal,
)
from integrations.nhcx.protocol import (
    entity_type_for,
    exchange_timestamp,
    gateway_timestamp,
    new_request,
    parse_callback,
    receipt,
    receipt_timestamp,
)

NOW = datetime(2026, 12, 9, 2, 10, 30, 123456, tzinfo=UTC)
BUNDLE = {"resourceType": "Bundle", "type": "collection", "entry": []}


def _pair() -> tuple[rsa.RSAPrivateKey, str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    public_pem = (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return key, private_pem, public_pem


def _certificate(key: rsa.RSAPrivateKey) -> str:
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic-payer@hcx")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(NOW - timedelta(days=1))
        .not_valid_after(NOW + timedelta(days=365))
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def test_sealed_message_round_trips_with_the_envelope_in_the_protected_header() -> None:
    _, private_pem, public_pem = _pair()
    envelope = new_request("1000004446@hcx", "1000003538@hcx", NOW, workflow_id="12", use_case="New")
    compact = seal(BUNDLE, envelope.header(), public_key_from_pem(public_pem))

    assert compact.count(".") == 4
    header = read_header(compact)
    assert header["alg"] == "RSA-OAEP-256" and header["enc"] == "A256GCM"
    assert header["x-hcx-sender_code"] == "1000004446@hcx"
    assert header["x-hcx-recipient_code"] == "1000003538@hcx"
    assert header["x-hcx-workflow_id"] == "12" and header["x-hcx-use_case"] == "New"
    assert header["x-hcx-status"] == "request.initiated"
    opened_header, bundle = open_message(compact, private_key_from_pem(private_pem))
    assert bundle == BUNDLE and opened_header == header


def test_a_recipient_certificate_and_a_bare_public_key_both_work() -> None:
    key, private_pem, public_pem = _pair()
    for pem in (_certificate(key), public_pem):
        compact = seal(BUNDLE, {"x-hcx-sender_code": "a@hcx"}, public_key_from_pem(pem))
        assert open_message(compact, private_key_from_pem(private_pem))[1] == BUNDLE


def test_the_wrong_key_or_algorithms_are_refused() -> None:
    _, _, public_pem = _pair()
    _, other_private, _ = _pair()
    compact = seal(BUNDLE, {}, public_key_from_pem(public_pem))
    with pytest.raises(JWEError):
        open_message(compact, private_key_from_pem(other_private))

    key = jwk.JWK.generate(kty="RSA", size=2048)
    weak = jwcrypto_jwe.JWE(b"{}", protected=json_encode({"alg": "RSA-OAEP", "enc": "A128GCM"}))
    weak.add_recipient(key)
    with pytest.raises(JWEError, match="unexpected algorithms"):
        open_message(weak.serialize(compact=True), key)


def test_bad_key_material_is_reported_without_echoing_it() -> None:
    with pytest.raises(JWEError) as raised:
        public_key_from_pem("-----BEGIN CERTIFICATE-----\nnot-a-cert\n-----END CERTIFICATE-----")
    assert "not-a-cert" not in str(raised.value)
    _, _, public_pem = _pair()
    with pytest.raises(JWEError, match="private"):
        private_key_from_pem(public_pem)


def test_timestamps_follow_each_documented_format() -> None:
    assert exchange_timestamp(NOW) == "2026-12-09T07:40:30+05:30"
    assert gateway_timestamp(NOW) == "2026-12-09T02:10:30.123Z"
    assert receipt_timestamp(NOW) == "09/12/2026 07:40:30:123"


def test_a_new_request_correlates_on_its_own_api_call_id_and_ids_are_fresh() -> None:
    first = new_request("p@hcx", "q@hcx", NOW, ben_abha_id="91711234567890")
    second = new_request("p@hcx", "q@hcx", NOW)
    assert first.correlation_id == first.api_call_id
    assert len({first.api_call_id, first.request_id, second.api_call_id, second.request_id}) == 4
    assert first.header()["x-hcx-ben-abha-id"] == "91711234567890"
    assert "x-hcx-workflow_id" not in first.header() and "x-hcx-ben-abha-id" not in second.header()


def test_entity_types_come_from_the_callback_path() -> None:
    assert entity_type_for("/v1/preauth/on_submit") == "preauth"
    assert entity_type_for("/v1/coverageeligibility/on_check") == "coverageeligibility"
    assert entity_type_for("/v1/error") == "error"


def test_callbacks_are_classified_and_receipted() -> None:
    _, _, public_pem = _pair()
    header = {
        "x-hcx-sender_code": "1000003538@hcx",
        "x-hcx-recipient_code": "1000004446@hcx",
        "x-hcx-api_call_id": "a1",
        "x-hcx-correlation_id": "c1",
        "x-hcx-status": "response.complete",
    }
    sealed = seal(BUNDLE, header, public_key_from_pem(public_pem))
    jwe_callback = parse_callback({"type": "JWEPayload", "payload": sealed}, "/v1/preauth/on_submit", read_header)
    assert jwe_callback.kind == "jwe" and jwe_callback.api_call_id == "a1" and jwe_callback.payload == sealed

    protocol = parse_callback(
        {"type": "ProtocolResponse", **header, "x-hcx-status": "response.error", "x-hcx-error_details": {}},
        "/v1/preauth/on_submit",
        read_header,
    )
    assert protocol.kind == "protocol_response" and protocol.status == "response.error"

    report = parse_callback({"anything": "goes", "correlationId": "c9"}, "/v1/error", read_header)
    assert report.kind == "error_report" and report.correlation_id == "c9"

    body = receipt(jwe_callback, NOW)
    assert body == {
        "timestamp": "09/12/2026 07:40:30:123",
        "api_call_id": "a1",
        "correlation_id": "c1",
        "result": {
            "sender_code": "1000003538@hcx",
            "recipient_code": "1000004446@hcx",
            "entity_type": "preauth",
            "protocol_status": "request.queued",
        },
        "error": {"code": "", "message": ""},
    }
    json.dumps(body)

    with pytest.raises(ValueError):
        parse_callback({"type": "JWEPayload"}, "/v1/preauth/on_submit", read_header)
