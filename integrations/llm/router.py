"""Routes each LLM task through its provider chain (config/llm.yaml, spec §12).

- Fallback: a provider error (timeout, bad reply, refusal) moves on to the next provider in the chain.
- Privacy: every call goes through integrations/llm/guard.py (no personal data, no smuggled instructions).
- Cache: identical extraction calls (same task, chain and text) are answered from memory for `ttl_seconds`.
- Budget: estimated tokens per case (the scope's budget key); over budget the call fails like a provider error.
Usage is logged without content. The cache and budget live in this process; move them to Redis with replicas.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from core.config import REPO_ROOT, get_settings
from core.rules import load_rule_file
from integrations.llm.guard import guarded_draft, guarded_locate
from integrations.llm.openai_compat import OpenAICompatibleProvider
from integrations.llm.provider import LLMError, LLMProvider, MockLLMProvider
from integrations.llm.scope import current_budget_key, current_sensitive

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TaskRoute:
    chain: tuple[str, ...]
    cache: bool
    max_output_tokens: int


def estimate_tokens(text: str) -> int:
    """About four characters a token: an estimate for the budget, not for billing."""
    return max(1, len(text) // 4)


class LLMRouter:
    name = "router"

    def __init__(
        self,
        routes: dict[str, TaskRoute],
        providers: dict[str, LLMProvider],
        *,
        cache_ttl_seconds: float = 3600,
        cache_max_entries: int = 256,
        budget_tokens_per_case: int = 12000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._routes = routes
        self._providers = providers
        self._ttl = cache_ttl_seconds
        self._max_entries = cache_max_entries
        self._budget = budget_tokens_per_case
        self._clock = clock
        self._cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._spent: dict[str, int] = {}
        self._lock = threading.Lock()
        self.last_provider: str | None = None

    def _chain(self, task: str) -> list[tuple[str, LLMProvider]]:
        route = self._routes.get(task)
        if route is None:
            raise LLMError(f"no LLM route for {task!r}")
        chain = [(key, self._providers[key]) for key in route.chain if key in self._providers]
        if not chain:
            raise LLMError(f"no LLM provider is available for {task!r}")
        return chain

    def _charge(self, tokens: int) -> None:
        key = current_budget_key()
        if key is None:
            return
        with self._lock:
            spent = self._spent.get(key, 0) + tokens
            if spent > self._budget:
                raise LLMError("the LLM token budget for this case is used up")
            self._spent[key] = spent

    def spent(self, budget_key: str) -> int:
        return self._spent.get(budget_key, 0)

    def _usage(self, provider: LLMProvider, prompt: str, output: str) -> tuple[int, int]:
        usage = getattr(provider, "last_usage", None)
        return usage if usage else (estimate_tokens(prompt), estimate_tokens(output))

    def _log(self, task: str, provider: str, tokens: tuple[int, int], outcome: str) -> None:
        logger.info(
            "llm.call",
            extra={
                "task": task,
                "provider": provider,
                "tokens_in": tokens[0],
                "tokens_out": tokens[1],
                "outcome": outcome,
            },
        )

    def _run(self, task: str, prompt: str, call: Callable[[LLMProvider], Any]) -> tuple[str, Any]:
        errors = []
        for key, provider in self._chain(task):
            self._charge(estimate_tokens(prompt))
            try:
                result = call(provider)
            except LLMError as error:
                errors.append(str(error))
                self._log(task, key, (estimate_tokens(prompt), 0), "error")
                continue
            tokens = self._usage(provider, prompt, json.dumps(result, ensure_ascii=False, default=str))
            self._charge(tokens[1])
            self._log(task, key, tokens, "ok")
            self.last_provider = key
            return key, result
        raise LLMError("; ".join(errors) or f"no LLM provider answered {task!r}")

    def locate(self, task: str, text: str) -> dict[str, Any]:
        route = self._routes.get(task)
        sensitive = current_sensitive()
        cache_key = hashlib.sha256(json.dumps([task, route.chain if route else [], text]).encode()).hexdigest()
        if route and route.cache:
            with self._lock:
                hit = self._cache.get(cache_key)
                if hit and self._clock() - hit[0] < self._ttl:
                    self._cache.move_to_end(cache_key)
                    return copy.deepcopy(hit[1])
        _, result = self._run(task, text, lambda provider: guarded_locate(provider, task, text, sensitive))
        if route and route.cache:
            with self._lock:
                self._cache[cache_key] = (self._clock(), copy.deepcopy(result))
                while len(self._cache) > self._max_entries:
                    self._cache.popitem(last=False)
        located: dict[str, Any] = result
        return located

    def draft(self, task: str, facts: Sequence[dict[str, Any]], context: dict[str, Any]) -> str:
        sensitive = current_sensitive()
        prompt = json.dumps({"facts": list(facts), "context": context}, ensure_ascii=False, default=str)
        _, text = self._run(task, prompt, lambda provider: guarded_draft(provider, task, facts, context, sensitive))
        drafted: str = text
        return drafted


@lru_cache
def llm_config() -> dict[str, Any]:
    return load_rule_file("llm", REPO_ROOT / "config")


def build_router(config: dict[str, Any] | None = None, settings: Any = None) -> LLMRouter:
    config = config or llm_config()
    settings = settings or get_settings()
    routes = {
        task: TaskRoute(tuple(spec["chain"]), bool(spec.get("cache")), int(spec.get("max_output_tokens", 800)))
        for task, spec in config["tasks"].items()
    }
    providers: dict[str, LLMProvider] = {}
    for route in routes.values():
        for key in route.chain:
            if key in providers:
                continue
            name, _, model = key.partition(":")
            spec = config["providers"][name]
            if spec["kind"] == "mock":
                providers[key] = MockLLMProvider()
            elif spec["kind"] == "openai_compatible":
                api_key = str(getattr(settings, spec["api_key_setting"]))
                if api_key:
                    providers[key] = OpenAICompatibleProvider(
                        name=key,
                        base_url=str(getattr(settings, spec["base_url_setting"])),
                        api_key=api_key,
                        model=model,
                        timeout_seconds=float(spec["timeout_seconds"]),
                        max_output_tokens=max(r.max_output_tokens for r in routes.values()),
                    )
            else:
                raise LLMError(f"unknown LLM provider kind {spec['kind']!r}")
    return LLMRouter(
        routes,
        providers,
        cache_ttl_seconds=float(config["cache"]["ttl_seconds"]),
        cache_max_entries=int(config["cache"]["max_entries"]),
        budget_tokens_per_case=int(config["budget"]["tokens_per_case"]),
    )
