"""Canonical JSON and hashing shared by the audit chain and payload hashes.

The output matches v1's `canonicalJson` (services/api/src/hashing.ts): keys sorted recursively, no whitespace,
non-ASCII kept as-is. Money is never a float here: pass `Decimal` (rendered as its exact string) or `int`.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID


def _default(value: object) -> str:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("canonical_json needs timezone-aware datetimes")
        return value.astimezone(UTC).isoformat(timespec="microseconds")
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"canonical_json cannot encode {type(value).__name__}")


def canonical_json(value: Any) -> str:
    if _contains_float(value):
        raise TypeError("canonical_json refuses floats; use Decimal or int for amounts")
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=_default)


def _contains_float(value: Any) -> bool:
    if isinstance(value, float):
        return True
    if isinstance(value, dict):
        return any(_contains_float(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_contains_float(item) for item in value)
    return False


def sha256_hex(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def payload_hash(value: Any) -> str:
    return sha256_hex(canonical_json(value))
