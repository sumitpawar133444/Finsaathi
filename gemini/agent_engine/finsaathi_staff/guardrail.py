"""No amount the records did not give (AGENTS rules 2 and "evidence on every number").

After every tool call the amounts in its result are remembered in session state; a model reply that states a rupee
amount not among them is replaced before staff see it. The model may read figures out; it may never produce them.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

STATE_KEY = "finsaathi_amounts"
REFUSAL = (
    "I can only give amounts that FinSaathi's records show, and I could not match one in my answer to them. "
    "Ask me to look the case up again and I will read the figures exactly as recorded, with their sources."
)
_NUMBER = r"[0-9][0-9,]*(?:\.[0-9]+)?"
_AMOUNT = re.compile(
    rf"(?:₹|\brs\.?|\binr)\s*(?P<pre>{_NUMBER})(?:\s*(?P<pre_scale>lakhs?|lacs?|crores?|k)\b)?"
    rf"|(?P<post>{_NUMBER})\s*(?P<post_scale>lakhs?|lacs?|crores?)?\s*(?:rupees|rupaye|rs\b|inr\b)"
    rf"|(?P<bare>{_NUMBER})\s*(?P<bare_scale>lakhs?|lacs?|crores?)\b",
    re.IGNORECASE,
)
_PLAIN = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
_SCALES = {"lakh": 100_000, "lac": 100_000, "crore": 10_000_000, "k": 1_000}


def _value(number: str, scale: str | None) -> Decimal | None:
    try:
        value = Decimal(number.replace(",", ""))
    except InvalidOperation:
        return None
    if scale:
        value *= _SCALES[scale.lower().rstrip("s")]
    return value.quantize(Decimal("0.01"))


def amounts_in_text(text: str) -> set[Decimal]:
    found = set()
    for match in _AMOUNT.finditer(text):
        for number, scale in (("pre", "pre_scale"), ("post", "post_scale"), ("bare", "bare_scale")):
            if match.group(number):
                value = _value(match.group(number), match.group(scale))
                if value is not None:
                    found.add(value)
    return found


def amounts_in_result(result: Any) -> set[Decimal]:
    """Every amount a tool result carries: plain decimal strings ("110000.00") and written ones ("₹1,10,000")."""
    found: set[Decimal] = set()
    if isinstance(result, dict):
        for value in result.values():
            found |= amounts_in_result(value)
    elif isinstance(result, list):
        for value in result:
            found |= amounts_in_result(value)
    elif isinstance(result, bool):
        pass
    elif isinstance(result, (int, float)):
        found.add(Decimal(str(result)).quantize(Decimal("0.01")))
    elif isinstance(result, str):
        if _PLAIN.fullmatch(result.strip()):
            value = _value(result.strip(), None)
            if value is not None:
                found.add(value)
        found |= amounts_in_text(result)
    return found


def remember_amounts(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext, tool_response: dict[str, Any]
) -> dict[str, Any] | None:
    known = set(tool_context.state.get(STATE_KEY) or [])
    known |= {str(value) for value in amounts_in_result(tool_response)}
    tool_context.state[STATE_KEY] = sorted(known)
    return None


def unsupported_amounts(text: str, known: set[str]) -> set[Decimal]:
    return {value for value in amounts_in_text(text) if str(value) not in known}


def block_unsupported_amounts(callback_context: CallbackContext, llm_response: LlmResponse) -> LlmResponse | None:
    content = llm_response.content
    if content is None or not content.parts:
        return None
    text = "".join(part.text or "" for part in content.parts if not part.thought)
    if not text:
        return None
    known = set(callback_context.state.get(STATE_KEY) or [])
    if not unsupported_amounts(text, known):
        return None
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=REFUSAL)]))
