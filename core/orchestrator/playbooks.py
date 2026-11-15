"""Saathi 2.0 playbooks (spec §7), from playbooks/v2/*.yaml. The tools a playbook lists are the only ones the
gateway lets a case under it use."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.config import REPO_ROOT
from core.consent.templates import load_templates
from core.family.scopes import GRANTABLE_SCOPES

PLAYBOOKS_DIR = REPO_ROOT / "playbooks" / "v2"


class Playbook(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    playbook: str = Field(pattern=r"^[a-z0-9_]+$")
    version: int
    title: str
    triggers: tuple[str, ...]
    intent_keywords: tuple[str, ...] = ()
    acting_for: Literal["allowed", "forbidden"] = "forbidden"
    family_scopes_required: tuple[str, ...] = ()
    aa_consent_template: str | None = None
    # Consent purposes (template `used_by` names) whose data this playbook may use. Defaults to its own name.
    consent_purposes: tuple[str, ...] = ()
    context: tuple[str, ...]
    rules: tuple[str, ...] = ()
    options: tuple[str, ...] = ()
    actions: tuple[str, ...] = ()
    exit: str

    @model_validator(mode="after")
    def _references_exist(self) -> Playbook:
        unknown = [scope for scope in self.family_scopes_required if scope not in GRANTABLE_SCOPES]
        if unknown:
            raise ValueError(f"{self.playbook}: unknown family scopes {unknown}")
        if self.aa_consent_template and self.aa_consent_template not in load_templates():
            raise ValueError(f"{self.playbook}: unknown consent template {self.aa_consent_template}")
        declared = {use for template in load_templates().values() for use in template.used_by}
        if unknown_purposes := [p for p in self.consent_purposes if p not in declared]:
            raise ValueError(f"{self.playbook}: no consent template is for {unknown_purposes}")
        return self

    @property
    def allowed_tools(self) -> frozenset[str]:
        return frozenset((*self.context, *self.actions))

    @property
    def purposes(self) -> frozenset[str]:
        return frozenset(self.consent_purposes or (self.playbook,))

    def matches(self, text: str) -> bool:
        lowered = text.lower()
        return any(keyword.lower() in lowered for keyword in self.intent_keywords)


@lru_cache
def load_playbooks(directory: Path = PLAYBOOKS_DIR) -> dict[str, Playbook]:
    books = {}
    for path in sorted(directory.glob("*.yaml")):
        book = Playbook.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        books[book.playbook] = book
    return books


def match_playbook(text: str) -> Playbook | None:
    return next((book for book in load_playbooks().values() if book.matches(text)), None)
