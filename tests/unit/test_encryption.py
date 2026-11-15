from __future__ import annotations

import os

import pytest

from core.config import Settings
from core.security.encryption import (
    DEV_KEY_ID,
    EncryptionError,
    KeyRing,
    blind_index,
    decrypt,
    decrypt_json,
    decrypt_text,
    encrypt,
    encrypt_json,
    encrypt_text,
    key_id_of,
)
from core.security.lookups import normalise_phone, phone_lookup
from tests.helpers import b64key


def settings(**values: str) -> Settings:
    # model_validate skips the environment and .env, so only these values apply.
    return Settings.model_validate(values)


def ring(*key_ids: str, active: str | None = None, blind: bytes | None = None) -> KeyRing:
    return KeyRing({key_id: os.urandom(32) for key_id in key_ids}, active or key_ids[0], blind or os.urandom(32))


def test_round_trip_text_and_json() -> None:
    keys = ring("k1")
    assert (
        decrypt_text(
            encrypt_text("+910000000101", context="users.phone", keyring=keys), context="users.phone", keyring=keys
        )
        == "+910000000101"
    )
    value = {"balance": "11000.00", "txns": [1, 2]}
    assert decrypt_json(encrypt_json(value, context="fi", keyring=keys), context="fi", keyring=keys) == value


def test_each_encryption_uses_fresh_keys_and_nonces() -> None:
    keys = ring("k1")
    first, second = (encrypt(b"same", context="c", keyring=keys) for _ in range(2))
    assert first != second
    assert b"same" not in first


def test_context_binds_ciphertext_to_its_column() -> None:
    keys = ring("k1")
    blob = encrypt(b"Rahul", context="users.name", keyring=keys)
    with pytest.raises(EncryptionError, match="authentication"):
        decrypt(blob, context="users.phone", keyring=keys)


@pytest.mark.parametrize("position", [3, 10, 30, 70, -1])
def test_tampering_anywhere_is_detected(position: int) -> None:
    keys = ring("k1")
    blob = bytearray(encrypt(b"secret value", context="c", keyring=keys))
    blob[position] ^= 0x01
    with pytest.raises(EncryptionError):
        decrypt(bytes(blob), context="c", keyring=keys)


def test_rejects_garbage_and_truncation() -> None:
    keys = ring("k1")
    with pytest.raises(EncryptionError, match="not a Saathi ciphertext"):
        decrypt(b"plain", context="c", keyring=keys)
    with pytest.raises(EncryptionError, match="truncated"):
        decrypt(encrypt(b"x", context="c", keyring=keys)[:40], context="c", keyring=keys)


def test_key_rotation_keeps_old_data_readable() -> None:
    old = ring("2026a")
    blob = encrypt(b"before rotation", context="c", keyring=old)
    rotated = KeyRing({"2026a": old.kek("2026a"), "2026b": os.urandom(32)}, "2026b", os.urandom(32))
    assert decrypt(blob, context="c", keyring=rotated) == b"before rotation"
    assert key_id_of(encrypt(b"after", context="c", keyring=rotated)) == "2026b"
    assert key_id_of(blob) == "2026a"


def test_unknown_key_is_refused() -> None:
    blob = encrypt(b"x", context="c", keyring=ring("k1"))
    with pytest.raises(EncryptionError, match="unknown key id"):
        decrypt(blob, context="c", keyring=ring("k2"))


def test_production_requires_configured_keys() -> None:
    with pytest.raises(EncryptionError, match="must be set in production"):
        KeyRing.from_settings(settings(SAATHI_ENV="production", SAATHI_ENCRYPTION_KEYS=""))
    with pytest.raises(EncryptionError, match="SAATHI_BLIND_INDEX_KEY"):
        KeyRing.from_settings(settings(SAATHI_ENV="production", SAATHI_ENCRYPTION_KEYS=f"k1:{b64key()}"))
    configured = KeyRing.from_settings(
        settings(
            SAATHI_ENV="production",
            SAATHI_ENCRYPTION_KEYS=f"old:{b64key()},new:{b64key()}",
            SAATHI_ENCRYPTION_ACTIVE_KEY="new",
            SAATHI_BLIND_INDEX_KEY=b64key(),
        )
    )
    assert configured.active_key_id == "new"


def test_dev_falls_back_to_the_public_dev_key() -> None:
    assert KeyRing.from_settings(settings(SAATHI_ENV="dev", SAATHI_ENCRYPTION_KEYS="")).active_key_id == DEV_KEY_ID


def test_bad_key_material_is_rejected() -> None:
    with pytest.raises(EncryptionError, match="32 bytes"):
        KeyRing.from_settings(settings(SAATHI_ENV="dev", SAATHI_ENCRYPTION_KEYS="k1:c2hvcnQ="))
    with pytest.raises(EncryptionError, match="key_id:base64"):
        KeyRing.from_settings(settings(SAATHI_ENV="dev", SAATHI_ENCRYPTION_KEYS="no-separator"))


def test_blind_index_is_deterministic_keyed_and_context_separated() -> None:
    keys = ring("k1")
    assert blind_index("+910000000101", context="users.phone", keyring=keys) == blind_index(
        "+910000000101", context="users.phone", keyring=keys
    )
    assert blind_index("+910000000101", context="users.phone", keyring=keys) != blind_index(
        "+910000000101", context="other", keyring=keys
    )
    assert blind_index("+910000000101", context="users.phone", keyring=keys) != blind_index(
        "+910000000101", context="users.phone", keyring=ring("k1")
    )


def test_phone_lookup_normalises_formatting() -> None:
    assert normalise_phone("+91 00000-00101") == "+910000000101"
    assert phone_lookup("+91 00000 00101") == phone_lookup("+910000000101")
    with pytest.raises(ValueError, match=r"E\.164"):
        normalise_phone("00000 00101")
