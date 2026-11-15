from __future__ import annotations

import re

from core.security.encryption import blind_index

_PHONE_NOISE = re.compile(r"[\s\-().]")
_E164 = re.compile(r"^\+\d{8,15}$")


def normalise_phone(phone: str) -> str:
    cleaned = _PHONE_NOISE.sub("", phone)
    if not _E164.match(cleaned):
        raise ValueError("phone numbers must be in E.164 form, for example +91XXXXXXXXXX")
    return cleaned


def phone_lookup(phone: str) -> str:
    """Blind index for users.phone_lookup: find a user by phone without decrypting every row."""
    return blind_index(normalise_phone(phone), context="users.phone")
