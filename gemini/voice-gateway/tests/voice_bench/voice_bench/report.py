"""Per-run CSV, summary CSV and the Markdown report, grouped by language and noise level, plus the stressed set."""

from __future__ import annotations

import csv
import math
import platform
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path

from voice_bench.dataset import LANGUAGES, STRESSED


@dataclass
class Row:
    run_id: str
    item_id: str
    speaker: str
    synthetic: bool
    language: str
    style: str
    condition: str
    noise: str
    level: str
    snr_db: float | None
    status: str
    latency_ms: float | None
    cut_in: bool
    server_latency_ms: float | None
    server_speech_end_source: str | None
    heard_amount: bool | None
    heard_relation: bool | None
    heard_hospital: bool | None
    heard_intent: bool | None
    readback_amount: bool | None
    readback_relation: bool | None
    readback_hospital: bool | None
    readback_correct: bool | None
    readback_other: str
    barge_interrupted: bool | None
    barge_in_ms: float | None
    second_latency_ms: float | None
    heard: str
    reply: str
    error: str | None


def percentile(values: Iterable[float], q: float) -> float | None:
    """Linear interpolation between closest ranks (the usual definition, as numpy's default)."""
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * q / 100
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _rate(rows: list[Row], pick: Callable[[Row], bool | None]) -> str:
    scored = [v for v in (pick(r) for r in rows) if v is not None]
    return f"{100 * sum(scored) / len(scored):.0f}% ({sum(scored)}/{len(scored)})" if scored else "-"


def _ms(value: float | None) -> str:
    return "-" if value is None else f"{value:.0f}"


@dataclass(frozen=True)
class Summary:
    group: str
    runs: int
    replied: int
    cut_in: str
    p50_ms: float | None
    p95_ms: float | None
    server_p50_ms: float | None
    server_p95_ms: float | None
    heard_amount: str
    heard_relation: str
    heard_hospital: str
    heard_intent: str
    readback: str
    barge_in: str


def summarise(group: str, rows: list[Row]) -> Summary:
    # Replies that started before the speaker finished are counted as cut-ins, not latencies.
    latencies = [r.latency_ms for r in rows if r.latency_ms is not None and not r.cut_in]
    server = [r.server_latency_ms for r in rows if r.server_latency_ms is not None]
    barge = [r for r in rows if r.barge_interrupted is not None]
    barge_ms = [r.barge_in_ms for r in barge if r.barge_in_ms is not None]
    return Summary(
        group=group,
        runs=len(rows),
        replied=sum(1 for r in rows if r.latency_ms is not None),
        cut_in=_rate(rows, lambda r: r.cut_in if r.latency_ms is not None else None),
        p50_ms=percentile(latencies, 50),
        p95_ms=percentile(latencies, 95),
        server_p50_ms=percentile(server, 50),
        server_p95_ms=percentile(server, 95),
        heard_amount=_rate(rows, lambda r: r.heard_amount),
        heard_relation=_rate(rows, lambda r: r.heard_relation),
        heard_hospital=_rate(rows, lambda r: r.heard_hospital),
        heard_intent=_rate(rows, lambda r: r.heard_intent),
        readback=_rate(rows, lambda r: r.readback_correct),
        barge_in=(
            f"{_rate(barge, lambda r: r.barge_interrupted)}, p50 {_ms(percentile(barge_ms, 50))} ms" if barge else "-"
        ),
    )


def groups(rows: list[Row]) -> dict[str, list[Summary]]:
    conditions = sorted({r.condition for r in rows}, key=lambda c: (c != "clean", c))
    normal = [r for r in rows if r.style not in STRESSED]
    stressed = [r for r in rows if r.style in STRESSED]
    by_language = [
        summarise(f"{language} · {condition}", picked)
        for language in LANGUAGES
        for condition in conditions
        if (picked := [r for r in normal if r.language == language and r.condition == condition])
    ]
    by_condition = [
        summarise(condition, picked)
        for condition in conditions
        if (picked := [r for r in normal if r.condition == condition])
    ]
    by_style = [
        summarise(f"{style} · {condition}", picked)
        for style in STRESSED
        for condition in conditions
        if (picked := [r for r in stressed if r.style == style and r.condition == condition])
    ]
    return {"language_noise": by_language, "noise": by_condition, "stressed": by_style}


def write_csv(path: Path, rows: list[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[f.name for f in fields(Row)])
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))


def write_summary_csv(path: Path, tables: dict[str, list[Summary]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["table", *[f.name for f in fields(Summary)]])
        writer.writeheader()
        for table, summaries in tables.items():
            for summary in summaries:
                writer.writerow({"table": table, **asdict(summary)})


def _table(summaries: list[Summary]) -> list[str]:
    lines = [
        "| Group | Runs | Replied | Cut in early | p50 ms | p95 ms | Gateway p50 / p95 ms | Amount heard | "
        "Relation heard | Hospital heard | Intent heard | Read-back correct | Barge-in stopped |",
        "|---|---:|---:|---|---:|---:|---:|---|---|---|---|---|---|",
    ]
    for s in summaries:
        lines.append(
            f"| {s.group} | {s.runs} | {s.replied} | {s.cut_in} | {_ms(s.p50_ms)} | {_ms(s.p95_ms)} | "
            f"{_ms(s.server_p50_ms)} / {_ms(s.server_p95_ms)} | {s.heard_amount} | {s.heard_relation} | "
            f"{s.heard_hospital} | {s.heard_intent} | {s.readback} | {s.barge_in} |"
        )
    return lines


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def markdown(rows: list[Row], meta: dict[str, str]) -> str:
    tables = groups(rows)
    synthetic = any(r.synthetic for r in rows)
    speakers = sorted({r.speaker for r in rows})
    failures = [r for r in rows if r.status != "ok"]
    lines = [
        "# FinSaathi voice bench",
        "",
        "Generated by `gemini/voice-gateway/tests/voice_bench` from real runs through the voice gateway's WebSocket "
        "(`/ws/voice`), the same path the apps use. Do not edit by hand; run the bench again.",
        "",
    ]
    if synthetic:
        lines += [
            "> **Synthetic smoke run.** These utterances were generated with text-to-speech and the noise beds are "
            "synthetic. They test the pipeline end to end; they are not the voice benchmark, which needs recordings "
            "from volunteers.",
            "",
        ]
    lines += [
        "| | |",
        "|---|---|",
        f"| Run | {meta.get('started', '')} - {meta.get('finished', '')} |",
        f"| Gateway | `{meta.get('url', '')}` {meta.get('query', '')} |",
        f"| Client | {meta.get('client', '')}; {meta.get('concurrency', '1')} session(s) at a time |",
        f"| Commit | {meta.get('commit', _commit())} |",
        f"| Utterances | {len({(r.speaker, r.item_id) for r in rows})} from {len(speakers)} speaker(s) "
        f"({', '.join(speakers)}) |",
        f"| Runs | {len(rows)} ({len(failures)} without a reply or with an error) |",
        f"| Conditions | {', '.join(sorted({r.condition for r in rows}, key=lambda c: (c != 'clean', c)))} |",
        "",
        "**How to read it.**",
        "",
        "- **Latency** is measured on the client's clock, from the end of speech (known from the recording) to the "
        "first audio byte of the reply. It includes the gateway's end-of-speech wait. *Gateway* is the gateway's own "
        "measurement from its end-of-speech signal, which leaves that wait out.",
        "- **Cut in early** counts replies whose audio started before the speaker had finished (the gateway took a "
        "pause or the noise as the end of the turn). They are left out of the latency percentiles.",
        "- **Heard** means the detail is in the gateway's transcript of the user's speech.",
        "- **Read-back correct** means the agent's reply states the expected amount, relation and hospital (after a "
        "barge-in, the corrected detail) and names no other amount or hospital, so a correction read back with the "
        "superseded value fails.",
        "- **Barge-in stopped** means the gateway sent `interrupted` after the speaker talked over the reply, with the "
        "time from the start of their speech.",
        "- **Levels** are speech-to-noise ratios over the speech: low 20 dB, medium 10 dB, high 0 dB (`bench.yaml`).",
        "- Scoring is lexical (`voice_bench/scoring.py`). It checks that words and amounts are present, not that the "
        "reply makes sense.",
        "",
        "## By language and noise",
        "",
        *_table(tables["language_noise"]),
        "",
        "## By noise level (all languages)",
        "",
        *_table(tables["noise"]),
        "",
        "## Stressed speaker set",
        "",
        "Fast, emotional, interrupted (self-corrections) and barge-in (talking over the agent's reply).",
        "",
        *(_table(tables["stressed"]) if tables["stressed"] else ["No stressed-set runs in this report."]),
        "",
    ]
    if failures:
        lines += ["## Runs without a reply", "", "| Run | Status | Error |", "|---|---|---|"]
        lines += [f"| {r.run_id} | {r.status} | {(r.error or '').replace('|', '/')} |" for r in failures[:50]]
        lines.append("")
    lines += [
        f"Per-run details: `{meta.get('runs_csv', 'runs.csv')}`. Summary: `{meta.get('summary_csv', 'summary.csv')}`.",
        "",
    ]
    return "\n".join(lines)


def client_label() -> str:
    return f"Python {platform.python_version()} on {platform.system()} {platform.release()}"


def stamp() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")
