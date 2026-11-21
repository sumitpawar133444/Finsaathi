"""What an LLM provider is allowed to see (spec §11): no names, phones, account or policy numbers, and no
instructions smuggled in through letters or tool outputs.

Before a call, instruction-like passages are blanked (same length) and personal data is replaced by tokens (⟦P1⟧);
after it, tokens are restored and spans are mapped back to positions in the original text, so Saathi's own checks
run on what the user really sent.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from core.security.injection import neutralise
from core.security.pii import PiiTokens, Tokenised, tokens_for
from integrations.llm.provider import LLMProvider


def _restore_spans(value: Any, tokenised: Tokenised, table: PiiTokens) -> Any:
    if isinstance(value, list):
        return [_restore_spans(item, tokenised, table) for item in value]
    if isinstance(value, dict):
        if (
            {"value", "start", "end"} <= value.keys()
            and isinstance(value["start"], int)
            and isinstance(value["end"], int)
        ):
            return {
                **value,
                "value": table.restore(str(value["value"])),
                "start": tokenised.to_raw(value["start"]),
                "end": tokenised.to_raw(value["end"], end=True),
            }
        return {key: _restore_spans(item, tokenised, table) for key, item in value.items()}
    return value


def guarded_locate(provider: LLMProvider, task: str, text: str, sensitive: Sequence[str]) -> dict[str, Any]:
    neutral, _ = neutralise(text)
    table = tokens_for(sensitive)
    tokenised = table.tokenise(neutral)
    result = provider.locate(task, tokenised.text)
    restored: dict[str, Any] = _restore_spans(result, tokenised, table)
    return restored


def _protect(value: Any, table: PiiTokens) -> Any:
    if isinstance(value, str):
        return table.tokenise(neutralise(value)[0]).text
    if isinstance(value, list):
        return [_protect(item, table) for item in value]
    if isinstance(value, dict):
        return {key: _protect(item, table) for key, item in value.items()}
    return value


def guarded_draft(
    provider: LLMProvider,
    task: str,
    facts: Sequence[dict[str, Any]],
    context: dict[str, Any],
    sensitive: Sequence[str],
) -> str:
    table = tokens_for(sensitive)
    safe_facts = [{**fact, "value": _protect(fact.get("value"), table)} for fact in facts]
    return table.restore(provider.draft(task, safe_facts, _protect(context, table)))
