from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from core.clock import IST, FixtureClock, parse_travel_target


class FakeSource:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 7, 7, 30, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def test_real_mode_follows_the_source() -> None:
    source = FakeSource()
    clock = FixtureClock(source)
    assert clock.now() == source.now
    assert clock.state().mode == "real"


def test_offset_travel_keeps_time_moving() -> None:
    source = FakeSource()
    clock = FixtureClock(source)
    clock.travel_to(datetime(2026, 12, 2, 9, 0, tzinfo=IST))
    assert clock.now() == datetime(2026, 12, 2, 3, 30, tzinfo=UTC)
    source.now += timedelta(minutes=5)
    assert clock.now() == datetime(2026, 12, 2, 3, 35, tzinfo=UTC)
    assert clock.today().isoformat() == "2026-12-02"


def test_frozen_travel_stops_the_clock() -> None:
    source = FakeSource()
    clock = FixtureClock(source)
    clock.travel_to(datetime(2026, 12, 9, 2, 10, tzinfo=IST), freeze=True)
    source.now += timedelta(hours=3)
    assert clock.now().astimezone(IST) == datetime(2026, 12, 9, 2, 10, tzinfo=IST)
    assert clock.state().mode == "frozen"


def test_today_is_the_indian_date() -> None:
    clock = FixtureClock(FakeSource())
    # 2:10 AM IST on the 9th is still the 8th in UTC.
    clock.travel_to(datetime(2026, 12, 9, 2, 10, tzinfo=IST), freeze=True)
    assert clock.now().date().isoformat() == "2026-12-08"
    assert clock.today().isoformat() == "2026-12-09"


def test_reset_returns_to_real_time() -> None:
    source = FakeSource()
    clock = FixtureClock(source)
    clock.travel_to(datetime(2027, 1, 1, tzinfo=UTC), freeze=True)
    assert clock.reset().mode == "real"
    assert clock.now() == source.now


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-02", datetime(2026, 12, 2, 9, 0, tzinfo=IST)),
        ("2026-12-09T02:10", datetime(2026, 12, 9, 2, 10, tzinfo=IST)),
        ("2026-12-09T02:10:00+05:30", datetime(2026, 12, 9, 2, 10, tzinfo=IST)),
        ("2026-12-08T20:40:00Z", datetime(2026, 12, 9, 2, 10, tzinfo=IST)),
    ],
)
def test_parse_travel_target(text: str, expected: datetime) -> None:
    assert parse_travel_target(text) == expected


def test_parse_travel_target_rejects_garbage() -> None:
    with pytest.raises(ValueError, match="not an ISO date"):
        parse_travel_target("next tuesday")
