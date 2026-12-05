"""Build config/fhir/nrces_profiles.json from the official NRCeS FHIR package (ndhm.in) in the FHIR registry.

    python scripts/build_nrces_profiles.py                    # downloads https://packages.fhir.org/ndhm.in/6.5.0
    python scripts/build_nrces_profiles.py --package pkg.tgz  # or reads a package already downloaded

The digest keeps, for each profile NHCX bundles use, the snapshot elements a structural check needs: cardinality,
prohibited elements, fixed and pattern values, the allowed types and target profiles, and the Bundle entry slices.
integrations/nhcx/profiles.py validates bundles against it. Terminology bindings and FHIRPath invariants are not in
the digest; a full FHIR validator (HAPI, see infra/docker-compose.gemini.yml) checks those.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import tarfile
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

PACKAGE = "ndhm.in"
VERSION = "6.5.0"
REGISTRY = f"https://packages.fhir.org/{PACKAGE}/{VERSION}"
OUT = Path(__file__).resolve().parents[1] / "config" / "fhir" / "nrces_profiles.json"
PROFILES = (
    "ClaimBundle",
    "ClaimResponseBundle",
    "CoverageEligibilityRequestBundle",
    "CoverageEligibilityResponseBundle",
    "Claim",
    "ClaimResponse",
    "CoverageEligibilityRequest",
    "CoverageEligibilityResponse",
    "Coverage",
    "Patient",
    "Organization",
    "Practitioner",
    "PractitionerRole",
)


def _element(raw: dict[str, Any]) -> dict[str, Any] | None:
    path: str = raw["path"]
    if "extension" in path.lower():
        return None
    fixed = {k: v for k, v in raw.items() if k.startswith(("fixed", "pattern"))}
    sliced = ":" in raw["id"]
    bundle_slice = path in ("Bundle.entry", "Bundle.entry.resource") and sliced
    if raw.get("min", 0) < 1 and raw.get("max") != "0" and not fixed and not bundle_slice:
        return None
    types = raw.get("type", [])
    kept: dict[str, Any] = {"id": raw["id"], "path": path, "min": raw.get("min", 0), "max": raw.get("max", "*")}
    if codes := [t["code"] for t in types if "code" in t]:
        kept["types"] = codes
    if targets := sorted({p for t in types for p in t.get("targetProfile", []) + t.get("profile", [])}):
        kept["profiles"] = targets
    if fixed:
        kept["fixed"] = fixed
    return kept


def build(package: bytes) -> dict[str, Any]:
    profiles: dict[str, Any] = {}
    with tarfile.open(fileobj=io.BytesIO(package), mode="r:gz") as tar:
        for name in PROFILES:
            member = tar.extractfile(f"package/StructureDefinition-{name}.json")
            if member is None:
                raise SystemExit(f"{name} is not in the package")
            definition = json.load(member)
            elements = [e for e in map(_element, definition["snapshot"]["element"]) if e is not None]
            profiles[definition["url"]] = {
                "name": name,
                "type": definition["type"],
                "version": definition.get("version"),
                "elements": elements,
            }
    return {
        "source": REGISTRY,
        "package": PACKAGE,
        "version": VERSION,
        "last_verified": date.today().isoformat(),
        "generated_by": "scripts/build_nrces_profiles.py",
        "profiles": profiles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--package", type=Path, help="a downloaded ndhm.in package (.tgz)")
    args = parser.parse_args()
    if args.package:
        data = args.package.read_bytes()
    else:
        with urllib.request.urlopen(REGISTRY, timeout=60) as response:
            data = response.read()
    digest = build(data)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(digest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    count = sum(len(p["elements"]) for p in digest["profiles"].values())
    print(f"Wrote {OUT} ({len(digest['profiles'])} profiles, {count} elements)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
