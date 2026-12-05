from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from gemini.settings import GeminiSettings, IntegrationsMode, get_gemini_settings


class Check(BaseModel):
    """Whether a dependency has the settings it needs. Configuration only: nothing is called."""

    configured: bool
    missing: list[str]


class Health(BaseModel):
    status: Literal["ok"]
    service: str
    env: str
    integrations_mode: IntegrationsMode
    checks: dict[str, Check]


def check(missing: list[str]) -> Check:
    return Check(configured=not missing, missing=missing)


def health_router(service: str, checks: Callable[[GeminiSettings], dict[str, Check]] | None = None) -> APIRouter:
    """GET /health: the process is up (always "ok"), plus which dependencies are still unconfigured."""
    router = APIRouter(tags=["health"])

    @router.get("/health")
    def health() -> Health:
        settings = get_gemini_settings()
        return Health(
            status="ok",
            service=service,
            env=settings.env,
            integrations_mode=settings.integrations_mode,
            checks=checks(settings) if checks else {},
        )

    return router
