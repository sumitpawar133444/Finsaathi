"""NHCX message security ("The JWE message format"): compact JWE, RSA-OAEP-256 key wrapping, A256GCM content.

Sealed with the recipient's public key from the participant registry, opened with our own private key (PKCS8, the
pair of the certificate on our participant record). The x-hcx- envelope travels in the protected header.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from cryptography import x509
from jwcrypto import jwe, jwk
from jwcrypto.common import JWException, base64url_decode, json_encode

ALG = "RSA-OAEP-256"
ENC = "A256GCM"


class JWEError(Exception):
    """The message could not be sealed or opened. The message is safe to log (no key or plaintext in it)."""


def public_key_from_pem(pem: str) -> jwk.JWK:
    """A recipient key from the registry: usually an X.509 certificate, sometimes a bare SPKI public key."""
    data = pem.strip().encode()
    try:
        if b"BEGIN CERTIFICATE" in data:
            return jwk.JWK.from_pyca(x509.load_pem_x509_certificate(data).public_key())
        return jwk.JWK.from_pem(data)
    except (ValueError, TypeError) as error:
        raise JWEError(f"not a usable public key or certificate: {type(error).__name__}") from None


def private_key_from_pem(pem: str) -> jwk.JWK:
    try:
        key = jwk.JWK.from_pem(pem.strip().encode())
    except (ValueError, TypeError) as error:
        raise JWEError(f"not a usable private key: {type(error).__name__}") from None
    if not key.has_private:
        raise JWEError("the key has no private part")
    return key


def _number(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"{type(value).__name__} is not JSON serialisable")


def seal(bundle: dict[str, Any], envelope: dict[str, Any], recipient_key: jwk.JWK) -> str:
    """The compact JWE for `bundle`, with `envelope` (the x-hcx- fields) in the protected header. Decimal amounts
    become JSON numbers here, on the wire only."""
    header = {"alg": ALG, "enc": ENC, **envelope}
    try:
        plaintext = json.dumps(bundle, separators=(",", ":"), default=_number).encode()
        token = jwe.JWE(plaintext, protected=json_encode(header))
        token.add_recipient(recipient_key)
        return str(token.serialize(compact=True))
    except JWException as error:
        raise JWEError(f"could not seal: {error}") from None


def read_header(compact: str) -> dict[str, Any]:
    """The protected header, readable without the key (the exchange routes on it)."""
    try:
        header = json.loads(base64url_decode(compact.split(".", 1)[0]))
    except (ValueError, IndexError) as error:
        raise JWEError(f"not a compact JWE: {type(error).__name__}") from None
    if not isinstance(header, dict):
        raise JWEError("the protected header is not an object")
    return header


def open_message(compact: str, private_key: jwk.JWK) -> tuple[dict[str, Any], dict[str, Any]]:
    """(protected header, FHIR bundle). Refuses anything not sealed with RSA-OAEP-256/A256GCM for our key."""
    header = read_header(compact)
    if header.get("alg") != ALG or header.get("enc") != ENC:
        raise JWEError(f"unexpected algorithms {header.get('alg')}/{header.get('enc')}")
    token = jwe.JWE()
    try:
        token.deserialize(compact, key=private_key)
        bundle = json.loads(token.payload, parse_float=Decimal)
    except (JWException, ValueError) as error:
        raise JWEError(f"could not open: {type(error).__name__}") from None
    if not isinstance(bundle, dict):
        raise JWEError("the payload is not a JSON object")
    return header, bundle
