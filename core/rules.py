"""Loads config/rules/*.yaml. Every rule file must say where its numbers come from (AGENTS rule 8)."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from core.config import REPO_ROOT

RULES_DIR = REPO_ROOT / "config" / "rules"
BENCHMARKS_DIR = REPO_ROOT / "config" / "benchmarks"


class RuleFileError(ValueError):
    pass


@lru_cache
def load_rule_file(name: str, rules_dir: Path = RULES_DIR) -> dict[str, Any]:
    path = rules_dir / f"{name}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuleFileError(f"{path.name} must be a mapping")
    if not str(data.get("source") or "").strip():
        raise RuleFileError(f"{path.name} needs a non-empty `source`")
    try:
        date.fromisoformat(str(data.get("last_verified")))
    except ValueError as error:
        raise RuleFileError(f"{path.name} needs `last_verified` as YYYY-MM-DD") from error
    return data
