"""Voice bench command line.

    python gemini/voice-gateway/tests/voice_bench plan                    what is recorded, what is missing
    python gemini/voice-gateway/tests/voice_bench synthesize --voices Kore,Puck   a labelled synthetic smoke set
    python gemini/voice-gateway/tests/voice_bench run --user <uuid>       run the bench (gateway must be running)
    python gemini/voice-gateway/tests/voice_bench run --publish           ... and write docs/VOICE_BENCH.md
    python gemini/voice-gateway/tests/voice_bench report out/<run>/runs.csv   rebuild the Markdown from a CSV

`run` talks to WS /ws/voice exactly as the apps do: --user names a user (X-Saathi-User, non-production gateways only)
or --token sends an access token. Each recording is streamed in real time once per condition (clean, and every
noise bed at every level unless narrowed), so a full set takes a while; --concurrency runs sessions side by side.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import shutil
import sys
from collections import Counter
from dataclasses import fields
from pathlib import Path

from voice_bench import dataset, report, runner
from voice_bench.dataset import BENCH_DIR, LANGUAGES

REPO = BENCH_DIR.parents[3]
DOCS = REPO / "docs"


def _split(value: str | None) -> list[str] | None:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def _noises(args: argparse.Namespace) -> list[str] | None:
    return [] if args.noise == "none" else _split(args.noise)


def _selected(args: argparse.Namespace, settings: dataset.Settings) -> tuple[list[dataset.Recording], list[str]]:
    items = dataset.load_items(settings)
    found, skipped = dataset.find_recordings(items, Path(args.data))
    languages, styles, speakers = _split(args.language), _split(args.style), _split(args.speaker)
    if args.stressed:
        styles = list(dataset.STRESSED)
    chosen = [
        r
        for r in found
        if (languages is None or r.item.language in languages)
        and (styles is None or r.item.style in styles)
        and (speakers is None or r.speaker.id in speakers)
        and (not args.no_synthetic or not r.speaker.synthetic)
    ]
    return (chosen[: args.limit] if args.limit else chosen), skipped


def cmd_plan(args: argparse.Namespace) -> int:
    settings = dataset.load_settings()
    items = dataset.load_items(settings)
    recordings, skipped = _selected(args, settings)
    conditions = dataset.conditions(settings, _noises(args), _split(args.level), not args.no_clean)
    print(
        f"Scripted lines: {len(items)} ({', '.join(f'{k} {v}' for k, v in Counter(i.language for i in items).items())})"
    )
    by_speaker = Counter(r.speaker.id for r in recordings)
    print(f"Recordings selected: {len(recordings)} from {len(by_speaker)} speaker(s): {dict(by_speaker)}")
    for language in LANGUAGES:
        have = {r.item.id for r in recordings if r.item.language == language}
        wanted = [i.id for i in items if i.language == language]
        missing = [i for i in wanted if i not in have]
        print(
            f"  {language}: {len(have)}/{len(wanted)} lines recorded"
            + (f"; missing {', '.join(missing[:8])}" if missing else "")
        )
    print(f"Conditions: {', '.join(c.label for c in conditions)}")
    seconds = sum(6 + settings.max_reply_wait_s / 2 for _ in recordings) * len(conditions) / max(1, args.concurrency)
    print(f"Runs: {len(recordings) * len(conditions)} (about {seconds / 60:.0f} min at concurrency {args.concurrency})")
    for reason in skipped:
        print(f"  skipped: {reason}")
    return 0


def cmd_synthesize(args: argparse.Namespace) -> int:
    sys.path[:0] = [str(REPO), str(REPO / "gemini" / "voice-gateway")]
    from google import genai

    from gemini.settings import get_gemini_settings
    from voice_bench.synthesize import Speaker, synthesize_lines, synthesize_noise

    settings = dataset.load_settings()
    items = dataset.load_items(settings)
    languages, styles = _split(args.language), _split(args.style)
    chosen = [
        i for i in items if (languages is None or i.language in languages) and (styles is None or i.style in styles)
    ]
    if args.limit:
        taken: Counter[tuple[str, bool]] = Counter()
        kept = []
        for item in chosen:
            if taken[(item.language, item.stressed)] < args.limit:
                kept.append(item)
                taken[(item.language, item.stressed)] += 1
        chosen = kept
    voices = _split(args.voices) or ["Kore"]
    gemini = get_gemini_settings()
    speaker = Speaker(genai.Client(**gemini.genai_client_kwargs()), args.model)
    data = Path(args.data)
    made = synthesize_lines(speaker, chosen, voices, data, force=args.force)
    print(
        f"Synthesised {made} clip(s) for {len(chosen)} line(s) with voices {', '.join(voices)} "
        f"into {data / 'recordings'}"
    )
    if args.noise_beds:
        beds = synthesize_noise(speaker, voices, data, force=args.force)
        print(f"Synthetic noise beds written: {', '.join(beds) or 'none (already there; --force to replace)'}")
    return 0


def _target(args: argparse.Namespace) -> runner.Target:
    url = args.url.rstrip("/")
    if args.query:
        url = f"{url}?{args.query}"
    if args.token:
        return runner.Target(url, {"Authorization": f"Bearer {args.token}"})
    if not args.user:
        raise SystemExit("Give --user <uuid> (non-production gateway) or --token <access token>.")
    return runner.Target(url, {"X-Saathi-User": args.user})


def cmd_run(args: argparse.Namespace) -> int:
    settings = dataset.load_settings()
    recordings, skipped = _selected(args, settings)
    if not recordings:
        print("No recordings to run. Record the lines in manifest.yaml (or run `synthesize`), then `plan`.")
        return 1
    conditions = dataset.conditions(settings, _noises(args), _split(args.level), not args.no_clean)
    beds, synthetic_beds = runner.load_beds(Path(args.data), {c.noise for c in conditions if c.noise})
    out = Path(args.out) if args.out else BENCH_DIR / "out" / report.stamp().replace(":", "")[:17]
    out.mkdir(parents=True, exist_ok=True)
    target = _target(args)
    started = report.stamp()
    total = len(recordings) * len(conditions)
    done = 0

    def progress(row: report.Row) -> None:
        nonlocal done
        done += 1
        latency = f"{row.latency_ms:.0f} ms" if row.latency_ms is not None else row.status
        print(
            f"[{done}/{total}] {row.run_id}: {latency}, read-back {'ok' if row.readback_correct else 'no'}", flush=True
        )

    rows = asyncio.run(
        runner.run_all(
            target,
            recordings,
            conditions,
            beds,
            synthetic_beds,
            settings,
            concurrency=args.concurrency,
            on_row=progress,
        )
    )
    meta = {
        "started": started,
        "finished": report.stamp(),
        "url": args.url,
        "query": f"(`?{args.query}`)" if args.query else "",
        "client": report.client_label(),
        "concurrency": str(args.concurrency),
        "runs_csv": "runs.csv",
        "summary_csv": "summary.csv",
    }
    _write(out, rows, meta)
    print(f"Report: {out / 'VOICE_BENCH.md'}")
    for reason in skipped:
        print(f"  skipped: {reason}")
    if args.publish:
        return _publish(out, rows)
    return 0


def _write(out: Path, rows: list[report.Row], meta: dict[str, str]) -> None:
    report.write_csv(out / "runs.csv", rows)
    report.write_summary_csv(out / "summary.csv", report.groups(rows))
    (out / "VOICE_BENCH.md").write_text(report.markdown(rows, meta), encoding="utf-8")


def _publish(out: Path, rows: list[report.Row]) -> int:
    if any(r.synthetic for r in rows):
        print(
            "Not published: this run includes synthetic speakers or noise beds. docs/VOICE_BENCH.md is for recordings."
        )
        return 2
    target = DOCS / "voice_bench"
    target.mkdir(parents=True, exist_ok=True)
    text = (out / "VOICE_BENCH.md").read_text(encoding="utf-8")
    text = text.replace("`runs.csv`", "`docs/voice_bench/runs.csv`").replace(
        "`summary.csv`", "`docs/voice_bench/summary.csv`"
    )
    (DOCS / "VOICE_BENCH.md").write_text(text, encoding="utf-8")
    shutil.copyfile(out / "runs.csv", target / "runs.csv")
    shutil.copyfile(out / "summary.csv", target / "summary.csv")
    print(f"Published {DOCS / 'VOICE_BENCH.md'} and {target}")
    return 0


def _parse_bool(value: str) -> bool | None:
    return None if value == "" else value == "True"


def _parse_float(value: str) -> float | None:
    return None if value == "" else float(value)


def load_rows(path: Path) -> list[report.Row]:
    kinds = {f.name: f.type for f in fields(report.Row)}
    rows = []
    with path.open(encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            values: dict[str, object] = {}
            for name, kind in kinds.items():
                text = raw.get(name, "")
                if "bool" in str(kind):
                    values[name] = _parse_bool(text) if "None" in str(kind) else text == "True"
                elif "float" in str(kind):
                    values[name] = _parse_float(text)
                else:
                    values[name] = text or (None if "None" in str(kind) else "")
            rows.append(report.Row(**values))  # type: ignore[arg-type]
    return rows


def cmd_report(args: argparse.Namespace) -> int:
    path = Path(args.runs)
    rows = load_rows(path)
    meta = {"runs_csv": path.name, "summary_csv": "summary.csv", "client": "(rebuilt from CSV)"}
    report.write_summary_csv(path.with_name("summary.csv"), report.groups(rows))
    path.with_name("VOICE_BENCH.md").write_text(report.markdown(rows, meta), encoding="utf-8")
    print(f"Report: {path.with_name('VOICE_BENCH.md')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="voice_bench", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def selection(p: argparse.ArgumentParser) -> None:
        p.add_argument("--data", default=str(BENCH_DIR / "data"), help="recordings, speakers.yaml and noise beds")
        p.add_argument("--language", help="comma-separated: en,hinglish,hi,mr")
        p.add_argument("--style", help="comma-separated: normal,fast,emotional,interrupted,barge_in")
        p.add_argument("--stressed", action="store_true", help="only the stressed-speaker set")
        p.add_argument("--speaker", help="comma-separated speaker ids")
        p.add_argument("--no-synthetic", action="store_true", help="leave out synthetic (TTS) speakers")
        p.add_argument("--limit", type=int, default=0, help="at most this many recordings")
        p.add_argument("--noise", help="comma-separated noise beds (default: all in bench.yaml; none: clean only)")
        p.add_argument("--level", help="comma-separated levels: low,medium,high")
        p.add_argument("--no-clean", action="store_true", help="skip the clean condition")
        p.add_argument("--concurrency", type=int, default=1)

    plan = sub.add_parser("plan", help="what is recorded and what a run would do")
    selection(plan)
    plan.set_defaults(func=cmd_plan)

    synth = sub.add_parser("synthesize", help="a synthetic smoke set with Gemini TTS (labelled, never published)")
    synth.add_argument("--data", default=str(BENCH_DIR / "data"))
    synth.add_argument("--voices", default="Kore", help="comma-separated Gemini prebuilt voices")
    synth.add_argument("--model", default="gemini-3.8-flash-tts")
    synth.add_argument("--language")
    synth.add_argument("--style")
    synth.add_argument("--limit", type=int, default=0, help="per language: at most this many normal and stressed lines")
    synth.add_argument("--noise-beds", action="store_true", help="also write synthetic noise beds")
    synth.add_argument("--force", action="store_true")
    synth.set_defaults(func=cmd_synthesize)

    run = sub.add_parser("run", help="run the bench against a voice gateway")
    selection(run)
    run.add_argument("--url", default="ws://127.0.0.1:8400/ws/voice")
    run.add_argument("--query", default="", help="extra connection settings, e.g. vad_end=low")
    run.add_argument("--user", help="user id for X-Saathi-User (non-production gateways)")
    run.add_argument("--token", help="an access token instead of --user")
    run.add_argument("--out", help="output folder (default out/<timestamp>)")
    run.add_argument("--publish", action="store_true", help="write docs/VOICE_BENCH.md (recordings only)")
    run.set_defaults(func=cmd_run)

    rebuild = sub.add_parser("report", help="rebuild the Markdown and summary from runs.csv")
    rebuild.add_argument("runs")
    rebuild.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    result: int = args.func(args)
    return result
