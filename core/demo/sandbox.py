"""Which Account Aggregator sandbox test account a synthetic person is linked to (config/rules/demo.yaml).

Fixture and demo people have numbers in the invalid +91 0 range, which no AA accepts. With the Setu sandbox
connected, their consents go to their linked sandbox mobile instead, with the test bank pre-selected (fipId), and
the visitor approves on Setu's own screens with the test bank's static OTP.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from core.demo.phones import fixture_phone, is_synthetic
from core.fixtures.rahul_scenario import load_scenario
from core.rules import load_rule_file


@dataclass(frozen=True)
class SandboxAccount:
    provider: str
    mobile: str
    fip: str
    fip_ids: tuple[str, ...]
    otp: str

    def view(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "mobile": self.mobile,
            "fip": self.fip,
            "fip_id": ",".join(self.fip_ids),
            "otp": self.otp,
        }


@lru_cache
def demo_rules() -> dict[str, Any]:
    return load_rule_file("demo")


def persona_of(phone: str) -> str | None:
    """The scenario person a fixture or demo number belongs to."""
    canonical = fixture_phone(phone)
    return next((key for key, user in load_scenario().users.items() if user.phone == canonical), None)


def sandbox_account(phone: str) -> SandboxAccount | None:
    if not is_synthetic(phone):
        return None
    persona = persona_of(phone)
    spec = demo_rules()["aa_sandbox"]
    mobile = spec["mobiles"].get(persona) if persona else None
    if not mobile:
        return None
    return SandboxAccount(
        provider=str(spec["provider"]),
        mobile=str(mobile),
        fip=str(spec["fip"]),
        fip_ids=tuple(str(fip) for fip in spec["fip_ids"]),
        otp=str(spec["otp"]),
    )
