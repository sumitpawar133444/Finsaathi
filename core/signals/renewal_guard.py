"""Renewal guard (spec §6.8): reminders 30, 7 and 1 day before renewal, then a grace-period warning, then lapsed.
Config: config/rules/renewal.yaml (grace periods are TODO(verify) per insurer)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import Literal

from core.money import format_day
from core.rules import load_rule_file
from core.signals.context import PolicyView

Stage = Literal["reminder", "grace", "lapsed"]


@dataclass(frozen=True)
class RenewalRules:
    reminder_days: tuple[int, ...]
    grace_period_days: int
    insurer_grace_period_days: dict[str, int]

    def grace_for(self, insurer: str) -> int:
        return self.insurer_grace_period_days.get(insurer, self.grace_period_days)


@lru_cache
def renewal_rules() -> RenewalRules:
    data = load_rule_file("renewal")
    return RenewalRules(
        reminder_days=tuple(sorted(int(day) for day in data["reminder_days"])),
        grace_period_days=int(data["grace_period_days"]),
        insurer_grace_period_days={str(k): int(v) for k, v in (data.get("insurer_grace_period_days") or {}).items()},
    )


@dataclass(frozen=True)
class RenewalNotice:
    stage: Stage
    # The reminder bucket (30, 7 or 1) for reminders; None after the renewal date.
    bucket: int | None
    days_left: int
    renewal_date: date
    grace_ends: date

    @property
    def key(self) -> str:
        return f"reminder_{self.bucket}" if self.stage == "reminder" else self.stage


def renewal_notice(
    renewal_date: date, today: date, insurer: str, rules: RenewalRules | None = None
) -> RenewalNotice | None:
    config = rules or renewal_rules()
    days_left = (renewal_date - today).days
    grace_ends = renewal_date + timedelta(days=config.grace_for(insurer))
    if days_left >= 0:
        bucket = next((days for days in config.reminder_days if days_left <= days), None)
        if bucket is None:
            return None
        return RenewalNotice("reminder", bucket, days_left, renewal_date, grace_ends)
    if today <= grace_ends:
        return RenewalNotice("grace", None, days_left, renewal_date, grace_ends)
    return RenewalNotice("lapsed", None, days_left, renewal_date, grace_ends)


def notice_text(policy: PolicyView, notice: RenewalNotice) -> tuple[str, str]:
    owner = policy.possessive
    if notice.stage == "reminder":
        when = (
            "today"
            if notice.days_left == 0
            else ("tomorrow" if notice.days_left == 1 else f"in {notice.days_left} days")
        )
        return (
            f"{owner} health policy renews {when}",
            f"{policy.insurer} policy renews on {format_day(notice.renewal_date)}. Renew on time to keep "
            "waiting periods and no-claim benefits.",
        )
    if notice.stage == "grace":
        return (
            f"{owner} health policy is in its grace period",
            f"It was due on {format_day(notice.renewal_date)}. Renew by {format_day(notice.grace_ends)}; claims "
            "during the grace period may not be paid.",
        )
    return (
        f"{owner} health policy has lapsed",
        f"The grace period ended on {format_day(notice.grace_ends)}. Talk to {policy.insurer} about revival, "
        "or buy new cover (waiting periods may restart).",
    )
