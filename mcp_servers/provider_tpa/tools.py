"""Mock hospital / TPA (spec §8). Exposed to playbooks as `provider.*`. Synthetic data only."""

from __future__ import annotations

import json
import math
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any

from pydantic import Field

from core.config import get_settings
from core.fixtures.rahul_scenario import load_scenario
from core.gateway.tools import ToolCall, ToolInput, ToolOutput, ToolSpec
from mcp_servers.fixture import hospital_case_for, person_key, policy_of

SERVER = "provider_tpa"
EARTH_RADIUS_KM = 6371.0


class NoInput(ToolInput):
    pass


class SearchInput(ToolInput):
    policy_number: str = Field(min_length=4, max_length=40)
    # Decimals, so the audit log can hash them; callers round to 3 places (about 100 m).
    lat: Decimal = Field(ge=-90, le=90, decimal_places=4)
    lng: Decimal = Field(ge=-180, le=180, decimal_places=4)
    radius_km: Decimal = Field(default=Decimal(15), gt=0, le=100, decimal_places=1)


class PreauthInput(ToolInput):
    preauth_ref: str = Field(min_length=6, max_length=60)


def get_estimate(call: ToolCall, _: NoInput) -> ToolOutput:
    case = hospital_case_for(call.subject.phone)
    if case is None:
        return ToolOutput({"found": False}, "no-admission")
    return ToolOutput(
        {
            "found": True,
            "hospital": case["hospital"],
            "procedure": case["procedure"],
            "estimate": case["estimate"],
            "estimate_ref": "SYN-EST-2026-0001",
        },
        "SYN-EST-2026-0001",
    )


def get_discharge_records(call: ToolCall, _: NoInput) -> ToolOutput:
    case = hospital_case_for(call.subject.phone)
    if case is None:
        return ToolOutput({"found": False}, "no-discharge")
    discharge = load_scenario().later["discharge"]
    return ToolOutput(
        {
            "found": True,
            "hospital": case["hospital"],
            "final_bill": discharge["final_bill"],
            "record_ref": "SYN-HOSP-REC-0001",
            "notes": [{"ref": "SYN-HOSP-REC-0001#room", "text": discharge["hospital_record_note"]}],
        },
        "SYN-HOSP-REC-0001",
    )


@lru_cache
def _hospitals() -> list[dict[str, Any]]:
    path = get_settings().fixtures_dir / "rahul" / "network_hospitals.json"
    hospitals: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["hospitals"]
    return hospitals


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def search_network_hospitals(call: ToolCall, args: SearchInput) -> ToolOutput:
    policy = policy_of(call.subject.phone)
    if policy is None or policy.policy_number_masked != args.policy_number:
        return ToolOutput({"found": False, "hospitals": []}, f"no-policy:{args.policy_number}")
    found = []
    for hospital in _hospitals():
        km = distance_km(float(args.lat), float(args.lng), hospital["lat"], hospital["lng"])
        if km > float(args.radius_km):
            continue
        in_network = policy.insurer in hospital["networks"]
        found.append(
            {
                "id": hospital["id"],
                "name": hospital["name"],
                "area": hospital["area"],
                "city": hospital["city"],
                "lat": hospital["lat"],
                "lng": hospital["lng"],
                "distance_km": round(km, 1),
                "in_network": in_network,
                "cashless": in_network and bool(hospital["cashless"]),
                "emergency_24x7": hospital["emergency_24x7"],
                "specialities": hospital["specialities"],
            }
        )
    found.sort(key=lambda h: (not h["cashless"], h["distance_km"]))
    return ToolOutput(
        {"found": True, "insurer": policy.insurer, "hospitals": found, "synthetic": True},
        f"network:{args.policy_number}:{args.lat},{args.lng}",
    )


def get_preauth_status(call: ToolCall, args: PreauthInput) -> ToolOutput:
    preauth = load_scenario().later["preauth"]
    if args.preauth_ref != preauth["ref"] or person_key(call.subject.phone) != preauth["patient"]:
        return ToolOutput({"found": False}, f"unknown:{args.preauth_ref}")
    reached = [stage for stage in preauth["stages"] if datetime.fromisoformat(stage["from"]) <= call.now]
    if not reached:
        return ToolOutput({"found": False}, f"not-yet:{args.preauth_ref}")
    stage = reached[-1]
    return ToolOutput(
        {
            "found": True,
            "preauth_ref": preauth["ref"],
            **{k: v for k, v in stage.items() if k != "from"},
            "since": stage["from"],
        },
        f"{preauth['ref']}:{stage['status']}",
    )


TOOLS = [
    # The patient's admission and discharge are part of raising a claim for them.
    ToolSpec(
        "provider.get_estimate",
        SERVER,
        "read",
        "owner",
        NoInput,
        get_estimate,
        "The hospital's estimate for the patient's current admission.",
        family_scope="raise_claim",
    ),
    ToolSpec(
        "provider.get_discharge_records",
        SERVER,
        "read",
        "owner",
        NoInput,
        get_discharge_records,
        "The final bill and the hospital's notes for the patient's admission.",
        family_scope="raise_claim",
    ),
    ToolSpec(
        "provider.search_network_hospitals",
        SERVER,
        "read",
        "owner",
        SearchInput,
        search_network_hospitals,
        "Network hospitals near a point for the policyholder's policy, with cashless availability.",
        family_scope="view_policy",
    ),
    ToolSpec(
        "provider.get_preauth_status",
        SERVER,
        "read",
        "owner",
        PreauthInput,
        get_preauth_status,
        "Where the patient's cashless pre-authorisation stands.",
        family_scope="track_case",
    ),
]
