"""Consent templates (spec §5.3), loaded from config/rules/aa_consents.yaml."""

from __future__ import annotations

import calendar
from datetime import date
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.durations import parse_duration
from core.rules import load_rule_file
from integrations.aa.provider import ConsentRequest


class UnknownTemplate(KeyError):
    pass


class ConsentTemplate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    title: str
    purpose_text: str
    purpose_code: Literal["101", "102", "103", "104", "105"]
    fi_types: tuple[str, ...] = Field(min_length=1)
    consent_types: tuple[Literal["PROFILE", "SUMMARY", "TRANSACTIONS"], ...] = Field(min_length=1)
    data_range_months: int = Field(ge=1, le=120)
    fetch_type: Literal["ONETIME", "PERIODIC"]
    frequency: str
    consent_validity: str
    data_life: str
    used_by: tuple[str, ...]

    @field_validator("frequency", "consent_validity", "data_life")
    @classmethod
    def _is_duration(cls, value: str) -> str:
        parse_duration(value)
        return value

    def data_range(self, today: date) -> tuple[date, date]:
        return months_before(today, self.data_range_months), today

    def build_request(
        self, today: date, redirect_url: str | None = None, fip_ids: tuple[str, ...] = ()
    ) -> ConsentRequest:
        date_from, date_to = self.data_range(today)
        return ConsentRequest(
            purpose_code=self.purpose_code,
            purpose_text=self.purpose_text,
            fi_types=self.fi_types,
            consent_types=self.consent_types,
            data_from=date_from,
            data_to=date_to,
            fetch_type=self.fetch_type,
            frequency_seconds=int(parse_duration(self.frequency).total_seconds()),
            consent_validity_seconds=int(parse_duration(self.consent_validity).total_seconds()),
            data_life_seconds=int(parse_duration(self.data_life).total_seconds()),
            redirect_url=redirect_url,
            fip_ids=fip_ids,
        )


def months_before(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


@lru_cache
def load_templates() -> dict[str, ConsentTemplate]:
    data = load_rule_file("aa_consents")
    return {name: ConsentTemplate(name=name, **spec) for name, spec in data["templates"].items()}


def get_template(name: str) -> ConsentTemplate:
    try:
        return load_templates()[name]
    except KeyError:
        raise UnknownTemplate(name) from None
