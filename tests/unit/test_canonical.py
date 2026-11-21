from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from core.security.canonical import canonical_json, payload_hash


def test_matches_v1_canonical_json_shape() -> None:
    # Same output as v1's canonicalJson (hashing.ts): sorted keys at every level, no whitespace, unicode kept.
    value = {"b": 1, "a": {"z": [3, {"y": "₹", "x": True}], "m": None}}
    assert canonical_json(value) == '{"a":{"m":null,"z":[3,{"x":true,"y":"₹"}]},"b":1}'


def test_encodes_money_dates_and_ids_exactly() -> None:
    value = {
        "amount": Decimal("14200.00"),
        "on": date(2026, 12, 5),
        "at": datetime(2026, 12, 2, 13, 30, tzinfo=UTC),
        "id": UUID("00000000-0000-0000-0000-000000000001"),
    }
    assert canonical_json(value) == (
        '{"amount":"14200.00","at":"2026-12-02T13:30:00.000000+00:00",'
        '"id":"00000000-0000-0000-0000-000000000001","on":"2026-12-05"}'
    )


def test_refuses_floats_and_naive_datetimes() -> None:
    with pytest.raises(TypeError, match="floats"):
        canonical_json({"amount": 14200.0})
    with pytest.raises(ValueError, match="timezone-aware"):
        canonical_json({"at": datetime(2026, 12, 2, 13, 30)})


def test_payload_hash_ignores_key_order() -> None:
    assert payload_hash({"a": 1, "b": 2}) == payload_hash({"b": 2, "a": 1})
    assert payload_hash({"a": 1}) != payload_hash({"a": 2})
