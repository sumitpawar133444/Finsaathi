"""Tools the FinSaathi specialists call. Each returns status, retryable and message (Gemini 3.8's tool contract)."""

from __future__ import annotations

from typing import Any

from google.adk.tools.tool_context import ToolContext

from gemini.integrations.aa.evidence import bank_position

# Session state key the channel sets to the signed-in user's id (the voice gateway, from their access token).
USER_ID_KEY = "user_id"


def check_bank_balance(tool_context: ToolContext, person: str = "", window_days: int = 14) -> dict[str, Any]:
    """Bank balances and the bills due in the next `window_days` days (1 to 60), from accounts the user linked with
    an Account Aggregator consent. Leave `person` empty for the user's own accounts, or give what they call a family
    member (for example "Baba") to see that person's accounts if they have permission. Every figure comes with its
    source; read the figures out exactly and never calculate with them."""
    user_id = tool_context.state.get(USER_ID_KEY)
    if not user_id:
        return {"status": "not_signed_in", "retryable": False, "message": "Ask them to sign in to Saathi first."}
    return bank_position(str(user_id), person=person or None, window_days=window_days)
