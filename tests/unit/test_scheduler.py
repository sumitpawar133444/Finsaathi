from __future__ import annotations

import time
from datetime import datetime

from core.clock import IST, get_clock
from saathi_api.scheduler import SignalsScheduler


def test_runs_once_per_fixture_day_and_again_after_time_travel() -> None:
    calls: list[str] = []
    scheduler = SignalsScheduler(tick_seconds=60, job=lambda: calls.append(get_clock().today().isoformat()))
    get_clock().travel_to(datetime(2026, 12, 2, 9, 0, tzinfo=IST), freeze=True)
    assert scheduler.tick() is True
    assert scheduler.tick() is False  # same day
    get_clock().travel_to(datetime(2026, 12, 2, 23, 0, tzinfo=IST), freeze=True)
    assert scheduler.tick() is False  # still the same Indian date
    get_clock().travel_to(datetime(2026, 12, 9, 2, 10, tzinfo=IST), freeze=True)
    assert scheduler.tick() is True
    assert calls == ["2026-12-02", "2026-12-09"]


def test_a_failed_run_is_retried_on_the_next_tick() -> None:
    attempts = []

    def flaky() -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("database briefly unavailable")

    scheduler = SignalsScheduler(tick_seconds=60, job=flaky)
    assert scheduler.tick() is False
    assert scheduler.tick() is True
    assert scheduler.runs == 1


def test_background_thread_runs_and_stops() -> None:
    calls: list[int] = []
    scheduler = SignalsScheduler(tick_seconds=0.05, job=lambda: calls.append(1))
    scheduler.start()
    deadline = time.monotonic() + 2
    while not calls and time.monotonic() < deadline:
        time.sleep(0.01)
    scheduler.stop()
    assert calls == [1]
