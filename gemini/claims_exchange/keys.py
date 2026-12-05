"""Key material for the local claim exchange, generated on first start into a folder kept out of git.

- provider.key.pem / provider.cert.pem: the hospital participant's RSA key and certificate. The 2.0 API reads the key
  (NHCX_PRIVATE_KEY_FILE); the exchange's registry hands out the certificate, as NHCX's /fetch/certs does.
- payer.key.pem / payer.cert.pem: the synthetic payer participant's.
- exchange-signing.key.pem / exchange-signing.pub.pem: the exchange signs its calls to participants' callbacks with
  an RS256 JWT; the 2.0 API checks it with the public half (NHCX_CALLBACK_PUBLIC_KEY_FILE).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


@dataclass(frozen=True)
class KeySet:
    provider_key: str
    provider_cert: str
    payer_key: str
    payer_cert: str
    signing_key: str
    signing_public: str


def _private_pem(key: rsa.RSAPrivateKey) -> str:
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()


def _certificate(key: rsa.RSAPrivateKey, code: str) -> str:
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, code),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Local claim exchange (synthetic)"),
        ]
    )
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=365))
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def _write(path: Path, text: str, *, secret: bool) -> None:
    path.write_text(text, encoding="ascii")
    if secret:
        os.chmod(path, 0o600)


def ensure_keys(folder: Path, provider_code: str, payer_code: str) -> KeySet:
    """Load the key set, creating whatever is missing. Never overwrites existing keys."""
    folder.mkdir(parents=True, exist_ok=True)
    for role, code in (("provider", provider_code), ("payer", payer_code)):
        key_path, cert_path = folder / f"{role}.key.pem", folder / f"{role}.cert.pem"
        if not key_path.exists():
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            _write(key_path, _private_pem(key), secret=True)
            _write(cert_path, _certificate(key, code), secret=False)
    signing_path = folder / "exchange-signing.key.pem"
    if not signing_path.exists():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        _write(signing_path, _private_pem(key), secret=True)
        public = key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        _write(folder / "exchange-signing.pub.pem", public.decode(), secret=False)

    def read(name: str) -> str:
        return (folder / name).read_text(encoding="ascii")

    return KeySet(
        provider_key=read("provider.key.pem"),
        provider_cert=read("provider.cert.pem"),
        payer_key=read("payer.key.pem"),
        payer_cert=read("payer.cert.pem"),
        signing_key=read("exchange-signing.key.pem"),
        signing_public=read("exchange-signing.pub.pem"),
    )
