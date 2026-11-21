from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest

from core.signals.renewal_guard import notice_text, renewal_notice, renewal_rules
from tests.builders import policy

RENEWS = date(2027, 3, 15)


@pytest.mark.parametrize(
    ("days_before", "key"),
    [
        (31, None),
        (30, "reminder_30"),
        (8, "reminder_30"),
        (7, "reminder_7"),
        (2, "reminder_7"),
        (1, "reminder_1"),
        (0, "reminder_1"),
        (-1, "grace"),
        (-30, "grace"),
        (-31, "lapsed"),
    ],
)
def test_reminders_grace_and_lapse(days_before: int, key: str | None) -> None:
    notice = renewal_notice(RENEWS, RENEWS - timedelta(days=days_before), "Any Insurer")
    assert (notice.key if notice else None) == key


def test_insurer_specific_grace_period() -> None:
    rules = replace(renewal_rules(), insurer_grace_period_days={"Strict Health": 15})
    late = RENEWS + timedelta(days=20)
    assert renewal_notice(RENEWS, late, "Strict Health", rules).stage == "lapsed"  # type: ignore[union-attr]
    assert renewal_notice(RENEWS, late, "Other", rules).stage == "grace"  # type: ignore[union-attr]


def test_reminder_wording() -> None:
    babas = policy(owner="Baba", renewal=RENEWS, insurer="Suraksha")
    title, body = notice_text(babas, renewal_notice(RENEWS, RENEWS - timedelta(days=7), "Suraksha"))  # type: ignore[arg-type]
    assert title == "Baba's health policy renews in 7 days"
    assert "15 Mar 2027" in body
    title, _ = notice_text(babas, renewal_notice(RENEWS, RENEWS - timedelta(days=1), "Suraksha"))  # type: ignore[arg-type]
    assert title == "Baba's health policy renews tomorrow"
    title, body = notice_text(babas, renewal_notice(RENEWS, RENEWS + timedelta(days=3), "Suraksha"))  # type: ignore[arg-type]
    assert title == "Baba's health policy is in its grace period" and "14 Apr 2027" in body
