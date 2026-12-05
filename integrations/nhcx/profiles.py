"""Structural validation against the NRCeS profiles (config/fhir/nrces_profiles.json, built from the official ndhm.in
package by scripts/build_nrces_profiles.py).

Checks what the profile snapshots say about structure: required and prohibited elements wherever their parent is
present, fixed and pattern values, the Bundle's entry slices, and that every declared NRCeS profile exists. It does
not check terminology bindings or FHIRPath invariants; a full FHIR validator does that (optional HAPI `$validate`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

DIGEST = Path(__file__).resolve().parents[2] / "config" / "fhir" / "nrces_profiles.json"
NRCES_PREFIX = "https://nrces.in/ndhm/fhir/r4/StructureDefinition/"


@dataclass(frozen=True)
class Issue:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


@lru_cache
def digest() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(DIGEST.read_text(encoding="utf-8"))
    return data


def profile_label() -> str:
    data = digest()
    return f"{data['package']} {data['version']}"


def _profile(url: str) -> dict[str, Any] | None:
    found: dict[str, Any] | None = digest()["profiles"].get(url)
    return found


def _children(nodes: list[Any], key: str) -> list[Any]:
    found: list[Any] = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        value = node.get(key)
        if isinstance(value, list):
            found.extend(value)
        elif value is not None:
            found.append(value)
    return found


def _present(node: dict[str, Any], key: str) -> bool:
    if key.endswith("[x]"):
        stem = key[:-3]
        return any(k.startswith(stem) and k[len(stem) : len(stem) + 1].isupper() for k in node)
    value = node.get(key)
    return value not in (None, [], {}, "")


def _matches(pattern: Any, value: Any) -> bool:
    if isinstance(pattern, dict):
        return isinstance(value, dict) and all(_matches(v, value.get(k)) for k, v in pattern.items())
    if isinstance(pattern, list):
        return isinstance(value, list) and all(any(_matches(p, v) for v in value) for p in pattern)
    return bool(pattern == value)


def _check_elements(resource: dict[str, Any], profile: dict[str, Any], where: str) -> list[Issue]:
    issues: list[Issue] = []
    for element in profile["elements"]:
        if ":" in element["id"]:
            continue
        parts = element["path"].split(".")[1:]
        if not parts or any(part.endswith("[x]") for part in parts[:-1]):
            continue
        parents: list[Any] = [resource]
        for part in parts[:-1]:
            parents = _children(parents, part)
        key = parts[-1]
        for index, parent in enumerate(p for p in parents if isinstance(p, dict)):
            at = f"{where}.{'.'.join(parts[:-1])}[{index}]" if len(parts) > 1 else where
            present = _present(parent, key)
            if element["min"] >= 1 and not present:
                issues.append(Issue(f"{at}.{key}", f"required by {profile['name']} ({element['min']}..)"))
            if element["max"] == "0" and present:
                issues.append(Issue(f"{at}.{key}", f"not allowed by {profile['name']}"))
            if present and "fixed" in element:
                for kind, expected in element["fixed"].items():
                    value = parent.get(key)
                    values = value if isinstance(value, list) else [value]
                    ok = (
                        any(_matches(expected, v) for v in values) if kind.startswith("pattern") else expected in values
                    )
                    if not ok:
                        issues.append(Issue(f"{at}.{key}", f"must be {json.dumps(expected)} ({profile['name']})"))
    return issues


def validate_resource(resource: dict[str, Any], where: str = "") -> list[Issue]:
    where = where or str(resource.get("resourceType", "resource"))
    declared = (resource.get("meta") or {}).get("profile") or []
    issues: list[Issue] = []
    for url in declared:
        profile = _profile(url)
        if profile is None:
            if str(url).startswith(NRCES_PREFIX):
                issues.append(Issue(where, f"declares {url}, which the NRCeS package does not define"))
            continue
        if profile["type"] != resource.get("resourceType"):
            issues.append(
                Issue(where, f"{profile['name']} is for {profile['type']}, not {resource.get('resourceType')}")
            )
            continue
        issues.extend(_check_elements(resource, profile, where))
    return issues


def validate_bundle(bundle: dict[str, Any], expected_profile: str | None = None) -> list[Issue]:
    """Issues in a collection bundle and every entry, against the profiles it declares (or `expected_profile`)."""
    if bundle.get("resourceType") != "Bundle":
        return [Issue("Bundle", "not a FHIR Bundle")]
    declared = (bundle.get("meta") or {}).get("profile") or []
    if expected_profile and expected_profile not in declared:
        return [Issue("Bundle.meta.profile", f"must declare {expected_profile}")]
    issues = validate_resource(bundle, "Bundle")
    entries = [e for e in bundle.get("entry") or [] if isinstance(e, dict)]
    for url in declared:
        profile = _profile(url)
        if profile is None:
            continue
        for element in profile["elements"]:
            if element["path"] != "Bundle.entry" or ":" not in element["id"]:
                continue
            target = next(
                (
                    e.get("profiles", [None])[0]
                    for e in profile["elements"]
                    if e["id"] == f"{element['id']}.resource" and e.get("profiles")
                ),
                None,
            )
            target_profile = _profile(target) if target else None
            if target_profile is None:
                continue
            kind = target_profile["type"]
            count = sum(1 for e in entries if (e.get("resource") or {}).get("resourceType") == kind)
            slice_name = element["id"].split(":", 1)[1]
            if count < element["min"]:
                issues.append(Issue(f"Bundle.entry:{slice_name}", f"needs at least {element['min']} {kind}"))
            if element["max"] not in ("*",) and count > int(element["max"]):
                issues.append(Issue(f"Bundle.entry:{slice_name}", f"allows at most {element['max']} {kind}"))
    full_urls = [e.get("fullUrl") for e in entries]
    if len(set(full_urls)) != len(full_urls):
        issues.append(Issue("Bundle.entry.fullUrl", "must be unique"))
    for index, entry in enumerate(entries):
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            issues.append(Issue(f"Bundle.entry[{index}]", "has no resource"))
            continue
        issues.extend(validate_resource(resource, f"Bundle.entry[{index}].{resource.get('resourceType')}"))
    return issues
