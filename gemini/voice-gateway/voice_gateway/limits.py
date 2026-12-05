"""Voice session limits (G7): who may open a session, and when an open one must end.

Admission, before a session starts:
- connection attempts per client address (`voice_connect_per_ip`, config/rules/rate_limits.yaml);
- sessions per user per hour (`voice_sessions_per_user`), counted in the voice_sessions table so the limit holds
  across gateway instances;
- open sessions per user on this instance (`admission.max_concurrent_per_user`, config/rules/voice_session.yaml);
- the day's estimated voice spend across all sessions (`admission.daily_budget_usd`).
The two rate limits follow RATE_LIMITS_ENABLED like the API's own; the spend limits always apply.

The meter, during a session: every turn's billed tokens, priced per kind at the Gemini 3.8 Live rates in
config/rules/voice_session.yaml. The Live API bills each turn for the whole context window, so the meter adds up each
turn's reported usage. A turn that reports none is estimated from the audio this gateway measured itself (25 tokens
a second, context included). The first cap reached (cost, wall clock, input audio, turns) ends the session.
"""

from __future__ import annotations

import time
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any, Literal, Protocol

from fastapi.concurrency import run_in_threadpool
from google.genai import types

from core.config import get_settings
from core.rules import load_rule_file
from core.security.rate_limit import RateLimited, limiter, limits

INPUT_BYTES_PER_SECOND = 16_000 * 2
TOO_MANY = 4429
SESSION_LIMIT = 4408
TRY_LATER = 1013

EndReason = Literal["cost_cap", "duration_cap", "input_audio_cap", "turns_cap"]
_MILLION = Decimal(1_000_000)
_CENT = Decimal("0.0001")


@dataclass(frozen=True)
class Caps:
    max_cost_usd: Decimal
    warn_at: Decimal
    max_session_seconds: float
    max_input_audio_seconds: float
    max_turns: int
    close_grace_seconds: float


@dataclass(frozen=True)
class SessionRules:
    model: str
    prices: dict[str, Decimal]
    audio_tokens_per_second: int
    caps: Caps
    max_concurrent_per_user: int
    daily_budget_usd: Decimal


@lru_cache
def session_rules() -> SessionRules:
    data = load_rule_file("voice_session")
    caps, admission = data["caps"], data["admission"]
    return SessionRules(
        model=str(data["model"]),
        prices={kind: Decimal(str(price)) for kind, price in data["price_usd_per_million_tokens"].items()},
        audio_tokens_per_second=int(data["audio_tokens_per_second"]),
        caps=Caps(
            max_cost_usd=Decimal(str(caps["max_cost_usd"])),
            warn_at=Decimal(str(caps["warn_at"])),
            max_session_seconds=float(caps["max_session_seconds"]),
            max_input_audio_seconds=float(caps["max_input_audio_seconds"]),
            max_turns=int(caps["max_turns"]),
            close_grace_seconds=float(caps["close_grace_seconds"]),
        ),
        max_concurrent_per_user=int(admission["max_concurrent_per_user"]),
        daily_budget_usd=Decimal(str(admission["daily_budget_usd"])),
    )


# --- the meter --------------------------------------------------------------------------------------------------


_MODALITIES = {
    types.MediaModality.TEXT: "text",
    types.MediaModality.AUDIO: "audio",
    types.MediaModality.IMAGE: "video",
    types.MediaModality.VIDEO: "video",
}


Usage = types.UsageMetadata | types.GenerateContentResponseUsageMetadata


def billed_tokens(usage: Usage) -> Counter[str]:
    """One usage report as billed tokens by kind ("input_audio", "output_text", ...). Tokens a report does not break
    down by modality are counted at the dearer rate for their direction (audio), so the meter never under-counts.
    ADK's events carry the GenerateContent shape (`candidates_*`); the Live API's own messages say `response_*`."""
    tokens: Counter[str] = Counter()
    output_total = getattr(usage, "response_token_count", None) or getattr(usage, "candidates_token_count", None)
    output_details = getattr(usage, "response_tokens_details", None) or getattr(
        usage, "candidates_tokens_details", None
    )
    for direction, total, details in (
        (
            "input",
            (usage.prompt_token_count or 0) + (usage.tool_use_prompt_token_count or 0),
            [
                *(usage.prompt_tokens_details or []),
                *(usage.tool_use_prompt_tokens_details or []),
            ],
        ),
        ("output", output_total or 0, output_details or []),
    ):
        counted = 0
        for detail in details:
            kind = _MODALITIES.get(detail.modality) if detail.modality else None
            count = detail.token_count or 0
            tokens[f"{direction}_{kind or 'audio'}"] += count
            counted += count
        if total > counted:
            tokens[f"{direction}_audio"] += total - counted
    if usage.thoughts_token_count:
        tokens["output_text"] += usage.thoughts_token_count
    return tokens


@dataclass
class SessionMeter:
    rules: SessionRules
    clock: Callable[[], float] = time.monotonic
    started: float = field(init=False)
    input_bytes: int = 0
    output_seconds: float = 0.0
    turns: int = 0
    tokens: Counter[str] = field(default_factory=Counter)
    turns_with_usage: int = 0
    turns_estimated: int = 0
    warned: bool = False
    _turn_usage: bool = False
    _turn_output_seconds: float = 0.0

    def __post_init__(self) -> None:
        self.started = self.clock()

    @property
    def input_seconds(self) -> float:
        return self.input_bytes / INPUT_BYTES_PER_SECOND

    @property
    def elapsed(self) -> float:
        return self.clock() - self.started

    def audio_in(self, size: int) -> None:
        self.input_bytes += size

    def audio_out(self, size: int, sample_rate: int) -> None:
        seconds = size / (sample_rate * 2)
        self.output_seconds += seconds
        self._turn_output_seconds += seconds

    def usage(self, usage: Usage) -> None:
        self.tokens.update(billed_tokens(usage))
        self._turn_usage = True

    def turn_complete(self) -> None:
        """A turn ended (complete or interrupted). Without a usage report, bill the estimate: the whole context so
        far as input audio (the Live API re-bills it every turn) and this turn's reply as output audio."""
        self.turns += 1
        if self._turn_usage:
            self.turns_with_usage += 1
        else:
            rate = self.rules.audio_tokens_per_second
            context = self.input_seconds + self.output_seconds - self._turn_output_seconds
            self.tokens["input_audio"] += round(context * rate)
            self.tokens["output_audio"] += round(self._turn_output_seconds * rate)
            self.turns_estimated += 1
        self._turn_usage = False
        self._turn_output_seconds = 0.0

    @property
    def cost(self) -> Decimal:
        prices = self.rules.prices
        total = sum(
            (Decimal(count) * prices.get(kind, prices["output_audio"]) for kind, count in self.tokens.items()),
            Decimal(0),
        )
        return (total / _MILLION).quantize(_CENT)

    @property
    def cost_basis(self) -> str:
        if self.turns_estimated and self.turns_with_usage:
            return "mixed"
        return "usage" if self.turns_with_usage else "estimate"

    def exceeded(self) -> EndReason | None:
        caps = self.rules.caps
        if self.cost >= caps.max_cost_usd:
            return "cost_cap"
        if self.elapsed >= caps.max_session_seconds:
            return "duration_cap"
        if self.input_seconds >= caps.max_input_audio_seconds:
            return "input_audio_cap"
        if self.turns >= caps.max_turns:
            return "turns_cap"
        return None

    def warning_due(self) -> bool:
        """True once, when the session first passes `warn_at` of its cost, time or turn cap."""
        if self.warned:
            return False
        caps, share = self.rules.caps, self.rules.caps.warn_at
        near = (
            self.cost >= caps.max_cost_usd * share
            or self.elapsed >= caps.max_session_seconds * float(share)
            or self.turns >= caps.max_turns * float(share)
        )
        self.warned = near
        return near

    def summary(self) -> dict[str, Any]:
        return {
            "turns": self.turns,
            "input_audio_seconds": Decimal(str(round(self.input_seconds, 2))),
            "output_audio_seconds": Decimal(str(round(self.output_seconds, 2))),
            "tokens": dict(self.tokens),
            "cost_usd": self.cost,
            "cost_basis": self.cost_basis,
        }


# --- the session record -----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Refusal:
    code: int
    reason: str
    retry_after: int | None = None


class SessionStore(Protocol):
    async def started_since(self, user_id: str, since: datetime) -> int: ...

    async def spent_since(self, since: datetime) -> Decimal: ...

    async def start(self, user_id: str, session_id: str, trace_id: str, at: datetime) -> None: ...

    async def finish(self, session_id: str, at: datetime, reason: str, summary: dict[str, Any]) -> None: ...


class DatabaseSessions:
    """voice_sessions in the 2.0 API's database, which the gateway shares (G2)."""

    async def started_since(self, user_id: str, since: datetime) -> int:
        return await run_in_threadpool(self._started_since, user_id, since)

    async def spent_since(self, since: datetime) -> Decimal:
        return await run_in_threadpool(self._spent_since, since)

    async def start(self, user_id: str, session_id: str, trace_id: str, at: datetime) -> None:
        await run_in_threadpool(self._start, user_id, session_id, trace_id, at)

    async def finish(self, session_id: str, at: datetime, reason: str, summary: dict[str, Any]) -> None:
        await run_in_threadpool(self._finish, session_id, at, reason, summary)

    @staticmethod
    def _started_since(user_id: str, since: datetime) -> int:
        from sqlalchemy import func, select

        from db.models import VoiceSession
        from db.session import get_session_factory

        with get_session_factory()() as session:
            query = select(func.count()).where(
                VoiceSession.user_id == uuid.UUID(user_id), VoiceSession.started_at >= since
            )
            return int(session.execute(query).scalar_one())

    @staticmethod
    def _spent_since(since: datetime) -> Decimal:
        from sqlalchemy import func, select

        from db.models import VoiceSession
        from db.session import get_session_factory

        with get_session_factory()() as session:
            query = select(func.coalesce(func.sum(VoiceSession.cost_usd), 0)).where(VoiceSession.started_at >= since)
            return Decimal(str(session.execute(query).scalar_one()))

    @staticmethod
    def _start(user_id: str, session_id: str, trace_id: str, at: datetime) -> None:
        from db.models import VoiceSession
        from db.session import get_session_factory

        with get_session_factory()() as session:
            session.add(
                VoiceSession(user_id=uuid.UUID(user_id), session_id=session_id, trace_id=trace_id, started_at=at)
            )
            session.commit()

    @staticmethod
    def _finish(session_id: str, at: datetime, reason: str, summary: dict[str, Any]) -> None:
        from sqlalchemy import select

        from db.models import VoiceSession
        from db.session import get_session_factory

        with get_session_factory()() as session:
            row = session.execute(select(VoiceSession).where(VoiceSession.session_id == session_id)).scalar_one()
            row.ended_at, row.end_reason = at, reason
            for key, value in summary.items():
                setattr(row, key, value)
            session.commit()


@dataclass
class MemorySessions:
    """Session records in this process only: for tests and single-process development without the database."""

    rows: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def started_since(self, user_id: str, since: datetime) -> int:
        return sum(1 for row in self.rows.values() if row["user_id"] == user_id and row["started_at"] >= since)

    async def spent_since(self, since: datetime) -> Decimal:
        return sum(
            (row.get("cost_usd", Decimal(0)) for row in self.rows.values() if row["started_at"] >= since), Decimal(0)
        )

    async def start(self, user_id: str, session_id: str, trace_id: str, at: datetime) -> None:
        self.rows[session_id] = {"user_id": user_id, "trace_id": trace_id, "started_at": at}

    async def finish(self, session_id: str, at: datetime, reason: str, summary: dict[str, Any]) -> None:
        self.rows[session_id].update(ended_at=at, end_reason=reason, **summary)


class Admission:
    """The checks before a session opens, and this instance's count of open sessions per user."""

    def __init__(self, store: SessionStore, rules: SessionRules | None = None) -> None:
        self.store = store
        self.rules = rules or session_rules()
        self._open: Counter[str] = Counter()

    async def admit(self, user_id: str, client: str, now: datetime) -> Refusal | None:
        rate_limited = get_settings().rate_limits_enabled
        if rate_limited:
            try:
                limiter.hit(f"voice-ip:{client}", limits()["voice_connect_per_ip"])
            except RateLimited as error:
                return Refusal(TOO_MANY, "Too many voice connections. Wait a moment.", error.retry_after)
        if self._open[user_id] >= self.rules.max_concurrent_per_user:
            return Refusal(TOO_MANY, "Voice is already open on another device. Close it first.")
        if rate_limited:
            hourly = limits()["voice_sessions_per_user"]
            since = now - timedelta(seconds=hourly.window_seconds)
            if await self.store.started_since(user_id, since) >= hourly.requests:
                return Refusal(TOO_MANY, "You have started many voice sessions. Try again later.", 600)
        day_start = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        if await self.store.spent_since(day_start) >= self.rules.daily_budget_usd:
            return Refusal(TRY_LATER, "Voice is paused for today. Typing still works.")
        return None

    def opened(self, user_id: str) -> None:
        self._open[user_id] += 1

    def closed(self, user_id: str) -> None:
        self._open[user_id] = max(0, self._open[user_id] - 1)


def utc_now() -> datetime:
    return datetime.now(UTC)
