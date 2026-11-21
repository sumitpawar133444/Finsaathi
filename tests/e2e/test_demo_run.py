"""The §13 demo (docs/DEMO_SCRIPT.md) runs offline, every figure matches, and it fits in six minutes."""

from __future__ import annotations

import socket
import time

import pytest
from fastapi.testclient import TestClient

from scripts.demo_run import DEMO_LIMIT_SECONDS, NetworkBlocked, offline, run_demo


def test_the_full_demo_runs_offline_in_under_six_minutes(client: TestClient) -> None:
    started = time.perf_counter()
    with offline():
        scenes = run_demo(client)
    elapsed = time.perf_counter() - started
    assert [s.title.split(".")[0] for s in scenes] == [str(n) for n in range(1, 10)]
    assert elapsed < DEMO_LIMIT_SECONDS
    assert sum(s.budget_seconds for s in scenes) <= DEMO_LIMIT_SECONDS
    assert all(s.shows for s in scenes)


def test_the_offline_guard_refuses_the_internet_but_not_this_machine() -> None:
    with offline():
        with pytest.raises(NetworkBlocked):
            socket.create_connection(("203.0.113.10", 443), timeout=1)
        with pytest.raises(NetworkBlocked):
            socket.getaddrinfo("api.openai.com", 443)
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        try:
            socket.create_connection(listener.getsockname(), timeout=1).close()
        finally:
            listener.close()
    socket.getaddrinfo("localhost", 80)
