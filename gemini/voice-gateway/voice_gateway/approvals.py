"""Spoken confirmations, routed by code (plan §5 step 3).

When the signed-in user has an approval waiting for its spoken confirmation, their next final transcript goes to the
approval service, which checks it deterministically (core/approvals/spoken.py). The model never decides whether the
user approved; it is only told the outcome so it can ask for the biometric or read the confirmation again.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any, Protocol

from fastapi.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)


class SpokenRouter(Protocol):
    async def confirm(self, user_id: str, transcript: str) -> dict[str, Any] | None:
        """The `approval` message for the client, or None when nothing is waiting for this user's confirmation."""
        ...


class DatabaseApprovals:
    """Checks the confirmation against the 2.0 API's database (the voice gateway shares it, see G2)."""

    async def confirm(self, user_id: str, transcript: str) -> dict[str, Any] | None:
        try:
            return await run_in_threadpool(self._confirm, user_id, transcript)
        except asyncio.CancelledError:
            raise
        except Exception:  # an approval problem must never end the voice session
            logger.exception("spoken confirmation could not be checked")
            return None

    @staticmethod
    def _confirm(user_id: str, transcript: str) -> dict[str, Any] | None:
        from core.approvals import service
        from db.models import User
        from db.session import get_session_factory

        try:
            owner = uuid.UUID(user_id)
        except ValueError:
            return None
        with get_session_factory()() as session:
            request = service.pending_spoken_for(session, owner)
            user = session.get(User, owner)
            if request is None or user is None:
                return None
            result = service.confirm_spoken(session, request, user, transcript, source="voice_gateway")
            session.commit()
            return {
                "type": "approval",
                "approval_id": str(request.id),
                "matched": result.ok,
                "reason": result.reason,
                "status": request.status,
                "heard": [str(a) for a in result.heard],
                "missing": [str(a) for a in result.missing],
                "extra": [str(a) for a in result.extra],
            }


def note_for_agent(message: dict[str, Any]) -> str:
    """What the agent is told after the check, so it says the right next thing. Amounts here are the server's."""
    if message["matched"]:
        return (
            "[Saathi system] The spoken confirmation matched the approval exactly. Ask the user to confirm with "
            "their fingerprint or face on this phone now. Do not read the amounts again."
        )
    if message["status"] == "cancelled":
        return "[Saathi system] Too many confirmations did not match; the approval was cancelled. Offer to start again."
    reason = {
        "negated": "they said no or asked to stop",
        "no_approval_phrase": "there was no 'haan, approve' (or 'approve')",
        "amount_missing": "an amount was missing or different",
        "amount_extra": "they said an amount that is not in the plan",
    }.get(message["reason"], "it did not match")
    return (
        f"[Saathi system] The spoken confirmation did not match: {reason}. Read the confirmation again, word for word, "
        "and ask them to say 'haan, approve' with every amount."
    )
