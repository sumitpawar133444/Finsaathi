"""Runs the signals job once per day of the fixture clock (IST).

The thread wakes every `tick_seconds` and runs the job when the fixture date differs from the date it last ran,
so a time-travel jump runs it at the next tick. One API process runs one scheduler; with several workers, give
the job its own process instead (M8).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import date

from core.clock import get_clock
from core.signals.jobs import run_signals
from db.session import session_scope

logger = logging.getLogger(__name__)


def run_signals_now() -> None:
    with session_scope() as session:
        summary = run_signals(session)
    logger.info("signals job ran: %s", summary.as_dict())


class SignalsScheduler:
    def __init__(self, tick_seconds: float, job: Callable[[], None] = run_signals_now) -> None:
        self._tick = tick_seconds
        self._job = job
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_run_on: date | None = None
        self.runs = 0

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="signals-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=self._tick + 5)
            self._thread = None

    def tick(self) -> bool:
        """Run the job if the fixture date has changed since the last run. Returns True if it ran."""
        today = get_clock().today()
        if today == self.last_run_on:
            return False
        try:
            self._job()
        except Exception:  # a failed run is retried on the next tick
            logger.exception("signals job failed; will retry")
            return False
        self.last_run_on = today
        self.runs += 1
        return True

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.tick()
            self._stop.wait(self._tick)
