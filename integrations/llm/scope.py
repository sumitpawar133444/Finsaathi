"""What an LLM call is for: the case whose token budget it spends, and the names it must never see."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_budget_key: ContextVar[str | None] = ContextVar("llm_budget_key", default=None)
_sensitive: ContextVar[tuple[str, ...]] = ContextVar("llm_sensitive", default=())


@contextmanager
def llm_scope(budget_key: str, sensitive: Iterable[str | None] = ()) -> Iterator[None]:
    budget = _budget_key.set(budget_key)
    names = _sensitive.set(tuple(value for value in sensitive if value))
    try:
        yield
    finally:
        _budget_key.reset(budget)
        _sensitive.reset(names)


def current_budget_key() -> str | None:
    return _budget_key.get()


def current_sensitive() -> tuple[str, ...]:
    return _sensitive.get()
