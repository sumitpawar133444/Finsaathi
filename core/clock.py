"""Fixture clock: the single source of "now" for the 2.0 backend, so demos and tests can jump in time.

Real mode follows the system clock. `travel_to` either shifts the clock by an offset (time keeps moving from the
target) or freezes it at the target. Fixture times are Indian Standard Time; naive datetimes are read as IST.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from typing import Literal

# India has no daylight saving, so a fixed offset is exact and needs no tz database.
IST = timezone(timedelta(hours=5, minutes=30), "IST")
# A date-only travel target lands at this local time.
DEFAULT_TRAVEL_TIME = time(9, 0)

ClockMode = Literal["real", "offset", "frozen"]


@dataclass(frozen=True)
class ClockState:
    mode: ClockMode
    now: datetime
    offset_seconds: float


def _system_now() -> datetime:
    return datetime.now(UTC)


def parse_travel_target(value: str) -> datetime:
    """Parse "2026-12-02" (09:00 IST that day), "2026-12-09T02:10" (IST) or an ISO datetime with an offset."""
    text = value.strip()
    try:
        if len(text) == 10:
            return datetime.combine(date.fromisoformat(text), DEFAULT_TRAVEL_TIME, tzinfo=IST)
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"not an ISO date or datetime: {value!r}") from error
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=IST)


class FixtureClock:
    def __init__(self, source: Callable[[], datetime] = _system_now) -> None:
        self._source = source
        self._lock = threading.Lock()
        self._mode: ClockMode = "real"
        self._offset = timedelta(0)
        self._frozen_at: datetime | None = None

    def now(self) -> datetime:
        with self._lock:
            if self._mode == "frozen" and self._frozen_at is not None:
                return self._frozen_at
            return self._source().astimezone(UTC) + self._offset

    def today(self) -> date:
        """Today's date in India."""
        return self.now().astimezone(IST).date()

    def travel_to(self, target: datetime, *, freeze: bool = False) -> ClockState:
        if target.tzinfo is None:
            target = target.replace(tzinfo=IST)
        target = target.astimezone(UTC)
        with self._lock:
            if freeze:
                self._mode, self._frozen_at, self._offset = "frozen", target, timedelta(0)
            else:
                self._mode, self._frozen_at = "offset", None
                self._offset = target - self._source().astimezone(UTC)
        return self.state()

    def reset(self) -> ClockState:
        with self._lock:
            self._mode, self._frozen_at, self._offset = "real", None, timedelta(0)
        return self.state()

    def state(self) -> ClockState:
        now = self.now()
        with self._lock:
            return ClockState(mode=self._mode, now=now, offset_seconds=self._offset.total_seconds())


_clock = FixtureClock()


def get_clock() -> FixtureClock:
    return _clock


def utcnow() -> datetime:
    """Current fixture time, timezone-aware UTC. Use this instead of datetime.now() anywhere in the backend."""
    return _clock.now()
