"""Shared synthetic data for the mock partner servers: they recognise customers by phone, like real partners. A
"Try the demo" family's numbers stand for the fixture people they copy (core/demo/phones.py)."""

from __future__ import annotations

from typing import Any

from core.demo.phones import fixture_phone
from core.fixtures.rahul_scenario import FixturePolicy, load_scenario


def person_key(phone: str) -> str | None:
    phone = fixture_phone(phone)
    return next((key for key, user in load_scenario().users.items() if user.phone == phone), None)


def policy_of(phone: str) -> FixturePolicy | None:
    key = person_key(phone)
    return next((policy for policy in load_scenario().policies if policy.user == key), None) if key else None


def hospital_case_for(phone: str) -> dict[str, Any] | None:
    case: dict[str, Any] = load_scenario().later["hospital_case"]
    return case if person_key(phone) == case["patient"] else None
