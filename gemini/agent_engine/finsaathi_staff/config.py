"""Settings for the staff agent, read from its environment (Agent Engine env_vars, or a local shell).

The package imports nothing from the repo, so Agent Engine can unpickle the agent with just its requirements.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class StaffAgentConfig:
    # Public HTTPS base URL of saathi-api; the agent calls its /staff endpoints with the staff member's token.
    api_url: str
    # The Gemini Enterprise authorization resource id; the staff member's Google access token arrives in session
    # state under this key.
    auth_id: str
    model: str
    # Model calls go to the global endpoint (Gemini Enterprise best practice; gemini-3.8-flash is served there).
    model_location: str
    project: str
    timeout_seconds: float

    @classmethod
    def from_env(cls) -> StaffAgentConfig:
        return cls(
            api_url=os.environ.get("SAATHI_API_URL", "http://localhost:8000").rstrip("/"),
            auth_id=os.environ.get("FINSAATHI_AUTH_ID", "finsaathi-staff"),
            model=os.environ.get("FINSAATHI_MODEL", "gemini-3.8-flash"),
            model_location=os.environ.get("FINSAATHI_MODEL_LOCATION", "global"),
            project=os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
            timeout_seconds=float(os.environ.get("FINSAATHI_API_TIMEOUT_SECONDS", "10")),
        )
