"""Demo phone numbers. Fixture people have numbers in the invalid +91 0 range (+910000000NNN); a demo workspace W
gives each of them +9109WWWWWNNN, in the same invalid range, so no number can reach a real subscriber. The mock
partners, the mock AA and the mock bureau recognise people by phone, so they map a demo number back to its persona."""

from __future__ import annotations

import re

_DEMO = re.compile(r"\+9109(\d{5})(\d{3})")
_FIXTURE = re.compile(r"\+910000000(\d{3})")
MAX_WORKSPACE = 99_999


def demo_phone(fixture: str, workspace: int) -> str:
    match = _FIXTURE.fullmatch(fixture)
    if match is None or not 1 <= workspace <= MAX_WORKSPACE:
        raise ValueError(f"no demo number for {fixture!r} in workspace {workspace}")
    return f"+9109{workspace:05d}{match.group(1)}"


def fixture_phone(phone: str) -> str:
    """The fixture number a demo number stands for; any other number unchanged."""
    match = _DEMO.fullmatch(phone)
    return f"+910000000{match.group(2)}" if match else phone


def workspace_of(phone: str) -> int | None:
    match = _DEMO.fullmatch(phone)
    return int(match.group(1)) if match else None


def is_synthetic(phone: str) -> bool:
    """Numbers in the invalid +91 0 range belong to fixture and demo people only."""
    return phone.startswith("+910")
