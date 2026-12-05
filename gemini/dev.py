"""Run the Gemini services locally without Docker.

python -m gemini.dev            # run them all until Ctrl+C
python -m gemini.dev --check    # start them, check every /health, stop; exit 1 on any failure
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass

from gemini.settings import REPO_ROOT


@dataclass(frozen=True)
class Service:
    name: str
    app: str
    port: int


SERVICES = (
    Service("voice-gateway", "voice_gateway.main:app", int(os.environ.get("VOICE_GATEWAY_PORT", "8400"))),
    Service("agents", "gemini.agents.main:app", int(os.environ.get("AGENTS_PORT", "8401"))),
    Service("claims-exchange", "gemini.claims_exchange.main:app", int(os.environ.get("CLAIMS_EXCHANGE_PORT", "8404"))),
)
STARTUP_TIMEOUT_SECONDS = 60


def _env() -> dict[str, str]:
    paths = [str(REPO_ROOT), str(REPO_ROOT / "services"), str(REPO_ROOT / "gemini" / "voice-gateway")]
    existing = os.environ.get("PYTHONPATH")
    return {**os.environ, "PYTHONPATH": os.pathsep.join([*paths, *([existing] if existing else [])])}


def _start(service: Service) -> subprocess.Popen[bytes]:
    command = [sys.executable, "-m", "uvicorn", service.app, "--host", "127.0.0.1", "--port", str(service.port)]
    return subprocess.Popen(command, cwd=REPO_ROOT, env=_env())


def _health(service: Service) -> dict[str, object] | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{service.port}/health", timeout=2) as response:
            body: dict[str, object] = json.loads(response.read())
            return body
    except OSError:
        return None


def _stop(processes: list[subprocess.Popen[bytes]]) -> None:
    for process in processes:
        process.terminate()
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def check() -> int:
    processes = [_start(service) for service in SERVICES]
    failed = False
    try:
        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        for service, process in zip(SERVICES, processes, strict=True):
            body = None
            while body is None and process.poll() is None and time.monotonic() < deadline:
                body = _health(service)
                if body is None:
                    time.sleep(0.5)
            ok = body is not None and body.get("status") == "ok"
            failed = failed or not ok
            print(f"{'OK  ' if ok else 'FAIL'} {service.name:<14} :{service.port}  {json.dumps(body)}", flush=True)
    finally:
        _stop(processes)
    return 1 if failed else 0


def run() -> int:
    processes = [_start(service) for service in SERVICES]
    for service in SERVICES:
        print(f"{service.name:<14} http://127.0.0.1:{service.port}/health", flush=True)
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        _stop(processes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="start every service, check /health, then stop")
    return check() if parser.parse_args().check else run()


if __name__ == "__main__":
    sys.exit(main())
