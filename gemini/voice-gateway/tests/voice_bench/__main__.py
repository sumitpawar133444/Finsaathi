"""Entry point: python gemini/voice-gateway/tests/voice_bench <command> (see voice_bench/cli.py)."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO)]

from voice_bench.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
