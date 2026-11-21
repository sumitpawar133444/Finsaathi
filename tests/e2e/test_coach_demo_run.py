"""The FinSaathi Coach "Priya" story (docs/COACH_BUILD_PLAN.md section 5) runs offline and every figure matches."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from scripts.coach_demo_run import COACH_DEMO_LIMIT_SECONDS, run_coach_demo
from scripts.demo_run import offline


def test_the_priya_story_runs_offline(client: TestClient) -> None:
    started = time.perf_counter()
    with offline():
        transcript = run_coach_demo(client)
    assert time.perf_counter() - started < COACH_DEMO_LIMIT_SECONDS
    assert [line.split(".")[0] for line in transcript] == [str(n) for n in range(1, 9)]
    assert "Shopping is at 140% of its pace" in transcript[5]
    assert "Your November 2026 review is ready" in transcript[6]
    assert "no fund named" in transcript[7]
