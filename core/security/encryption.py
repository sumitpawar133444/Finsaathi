"""Application-level envelope encryption for sensitive columns and documents.

Each value gets a fresh 256-bit data key (DEK). The value is sealed with AES-256-GCM under the DEK, and the DEK is
wrapped with AES-256-GCM under a key-encryption key (KEK) from the key ring. Both layers bind `context` (for example
"users.phone") as associated data, so a ciphertext copied into another column fails to decrypt.

Blob layout:
    b"SE1" | key_id length (1 byte) | key_id | wrap nonce (12) | wrapped DEK (48) | data nonce (12) | sealed data

KEKs come from the environment today; a KMS-backed loader can build the same `KeyRing`.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import threading
from collections.abc import Mapping
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core.config import Settings, get_settings
from core.security.canonical import canonical_json

logger = logging.getLogger(__name__)

MAGIC = b"SE1"
KEY_BYTES = 32
NONCE_BYTES = 12
WRAPPED_DEK_BYTES = KEY_BYTES + 16
DEV_KEY_ID = "dev-insecure"


class EncryptionError(Exception):
    """Raised when a value cannot be encrypted or decrypted. Never includes plaintext or key material."""


def _decode_key(raw: str, what: str) -> bytes:
    try:
        key = base64.b64decode(raw.strip(), validate=True)
    except (binascii.Error, ValueError) as error:
        raise EncryptionError(f"{what} is not valid base64") from error
    if len(key) != KEY_BYTES:
        raise EncryptionError(f"{what} must decode to {KEY_BYTES} bytes")
    return key


def _dev_key(purpose: str) -> bytes:
    # Public, deterministic, and refused in production: only for local dev and tests with no keys configured.
    return hashlib.sha256(f"saathi-dev-only-not-secret:{purpose}".encode()).digest()


class KeyRing:
    def __init__(self, keys: Mapping[str, bytes], active_key_id: str, blind_index_key: bytes) -> None:
        if not keys:
            raise EncryptionError("the key ring is empty")
        if active_key_id not in keys:
            raise EncryptionError(f"active key {active_key_id!r} is not in the key ring")
        for key_id, key in keys.items():
            if not key_id or len(key_id.encode()) > 255 or ":" in key_id or "," in key_id:
                raise EncryptionError(f"invalid key id {key_id!r}")
            if len(key) != KEY_BYTES:
                raise EncryptionError(f"key {key_id!r} must be {KEY_BYTES} bytes")
        if len(blind_index_key) != KEY_BYTES:
            raise EncryptionError(f"the blind index key must be {KEY_BYTES} bytes")
        self._keys = dict(keys)
        self.active_key_id = active_key_id
        self._blind_index_key = blind_index_key

    @classmethod
    def from_settings(cls, settings: Settings) -> KeyRing:
        if not settings.encryption_keys:
            if settings.is_production:
                raise EncryptionError("SAATHI_ENCRYPTION_KEYS must be set in production")
            logger.warning("SAATHI_ENCRYPTION_KEYS is unset; using the public dev key (never use real data).")
            blind = (
                _decode_key(settings.blind_index_key, "SAATHI_BLIND_INDEX_KEY")
                if settings.blind_index_key
                else _dev_key("blind-index")
            )
            return cls({DEV_KEY_ID: _dev_key("kek")}, DEV_KEY_ID, blind)
        keys: dict[str, bytes] = {}
        for pair in settings.encryption_keys.split(","):
            key_id, separator, raw = pair.strip().partition(":")
            if not separator:
                raise EncryptionError("SAATHI_ENCRYPTION_KEYS entries must look like key_id:base64")
            keys[key_id] = _decode_key(raw, f"key {key_id!r}")
        active = settings.encryption_active_key or next(iter(keys))
        if not settings.blind_index_key:
            if settings.is_production:
                raise EncryptionError("SAATHI_BLIND_INDEX_KEY must be set in production")
            blind = _dev_key("blind-index")
        else:
            blind = _decode_key(settings.blind_index_key, "SAATHI_BLIND_INDEX_KEY")
        return cls(keys, active, blind)

    def kek(self, key_id: str) -> bytes:
        try:
            return self._keys[key_id]
        except KeyError:
            raise EncryptionError(f"unknown key id {key_id!r}") from None

    def blind_index(self, value: str, *, context: str) -> str:
        message = f"{context}\x00{value}".encode()
        return hmac.new(self._blind_index_key, message, hashlib.sha256).hexdigest()


_keyring: KeyRing | None = None
_keyring_lock = threading.Lock()


def get_keyring() -> KeyRing:
    global _keyring
    with _keyring_lock:
        if _keyring is None:
            _keyring = KeyRing.from_settings(get_settings())
        return _keyring


def set_keyring(keyring: KeyRing | None) -> None:
    """Install a key ring (or reset to lazy loading from settings with None)."""
    global _keyring
    with _keyring_lock:
        _keyring = keyring


def _check_context(context: str) -> bytes:
    if not context:
        raise EncryptionError("an encryption context is required")
    return context.encode()


def encrypt(plaintext: bytes, *, context: str, keyring: KeyRing | None = None) -> bytes:
    ring = keyring or get_keyring()
    aad = _check_context(context)
    key_id = ring.active_key_id.encode()
    dek = AESGCM.generate_key(bit_length=256)
    data_nonce = os.urandom(NONCE_BYTES)
    sealed = AESGCM(dek).encrypt(data_nonce, plaintext, aad)
    wrap_nonce = os.urandom(NONCE_BYTES)
    wrapped = AESGCM(ring.kek(ring.active_key_id)).encrypt(wrap_nonce, dek, MAGIC + key_id + b"\x00" + aad)
    return MAGIC + bytes([len(key_id)]) + key_id + wrap_nonce + wrapped + data_nonce + sealed


def decrypt(blob: bytes, *, context: str, keyring: KeyRing | None = None) -> bytes:
    ring = keyring or get_keyring()
    aad = _check_context(context)
    if len(blob) < len(MAGIC) + 1 or not blob.startswith(MAGIC):
        raise EncryptionError("not a Saathi ciphertext")
    position = len(MAGIC)
    key_id_length = blob[position]
    position += 1
    key_id = blob[position : position + key_id_length]
    position += key_id_length
    header_end = position + NONCE_BYTES + WRAPPED_DEK_BYTES + NONCE_BYTES
    if len(blob) < header_end + 16:
        raise EncryptionError("ciphertext is truncated")
    wrap_nonce = blob[position : position + NONCE_BYTES]
    position += NONCE_BYTES
    wrapped = blob[position : position + WRAPPED_DEK_BYTES]
    position += WRAPPED_DEK_BYTES
    data_nonce = blob[position : position + NONCE_BYTES]
    sealed = blob[position + NONCE_BYTES :]
    try:
        kek = ring.kek(key_id.decode())
        dek = AESGCM(kek).decrypt(wrap_nonce, wrapped, MAGIC + key_id + b"\x00" + aad)
        return AESGCM(dek).decrypt(data_nonce, sealed, aad)
    except (InvalidTag, UnicodeDecodeError) as error:
        raise EncryptionError("ciphertext failed authentication (wrong key, context, or tampered data)") from error


def key_id_of(blob: bytes) -> str:
    """The key id a ciphertext was sealed with, for re-encryption after key rotation."""
    if not blob.startswith(MAGIC) or len(blob) <= len(MAGIC):
        raise EncryptionError("not a Saathi ciphertext")
    length = blob[len(MAGIC)]
    return blob[len(MAGIC) + 1 : len(MAGIC) + 1 + length].decode()


def encrypt_text(value: str, *, context: str, keyring: KeyRing | None = None) -> bytes:
    return encrypt(value.encode("utf-8"), context=context, keyring=keyring)


def decrypt_text(blob: bytes, *, context: str, keyring: KeyRing | None = None) -> str:
    return decrypt(blob, context=context, keyring=keyring).decode("utf-8")


def encrypt_json(value: Any, *, context: str, keyring: KeyRing | None = None) -> bytes:
    return encrypt(canonical_json(value).encode("utf-8"), context=context, keyring=keyring)


def decrypt_json(blob: bytes, *, context: str, keyring: KeyRing | None = None) -> Any:
    return json.loads(decrypt(blob, context=context, keyring=keyring))


def blind_index(value: str, *, context: str, keyring: KeyRing | None = None) -> str:
    """Deterministic HMAC for equality lookups on encrypted columns. Normalise `value` before calling."""
    return (keyring or get_keyring()).blind_index(value, context=context)
