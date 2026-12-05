"""MockBureauProvider: serves the synthetic credit report in data/fixtures/rahul/credit_report.json.

Every report there is invented and marked `synthetic`; none comes from CIBIL, Experian, Equifax or CRIF. Reports are
keyed by the fixture user's phone number (the invalid +91 0 prefix, so never a real subscriber).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from core.config import get_settings
from core.demo.phones import fixture_phone
from integrations.bureau.provider import BureauSubject, CreditReportData


def fixture_path() -> Path:
    return get_settings().fixtures_dir / "rahul" / "credit_report.json"


@lru_cache
def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if data.get("synthetic") is not True:
        raise ValueError(f"{path.name} must be marked synthetic")
    return data


class MockBureauProvider:
    name = "mock"

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or fixture_path()

    def fetch_report(self, subject: BureauSubject, *, purpose: str) -> CreditReportData | None:
        data = _load(self._path)
        raw = data["reports"].get(fixture_phone(subject.phone))
        if raw is None:
            return None
        return CreditReportData.model_validate({**raw, "bureau": data["bureau"], "synthetic": True})
