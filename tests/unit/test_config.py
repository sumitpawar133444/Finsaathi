from __future__ import annotations

import pytest
from dotenv import dotenv_values

from core.config import REPO_ROOT, Settings
from integrations.aa.factory import build_provider
from integrations.aa.mock import MockAAProvider
from integrations.aa.provider import AAError


def example_values() -> dict[str, str]:
    return {key: value for key, value in dotenv_values(REPO_ROOT / ".env.example").items() if value is not None}


def test_env_example_loads_and_selects_the_mock_aa() -> None:
    settings = Settings.model_validate(example_values())
    assert (settings.env, settings.aa_provider, settings.mock_aa_auto_approve_seconds) == ("dev", "mock", None)
    assert isinstance(build_provider(settings), MockAAProvider)


@pytest.mark.parametrize(
    ("database_url", "expected"),
    [
        ("postgresql://u:p@db:5432/saathi", "postgresql+psycopg://u:p@db:5432/saathi"),
        ("postgres://u:p@db:5432/saathi", "postgresql+psycopg://u:p@db:5432/saathi"),
        ("postgresql+psycopg://u:p@db/saathi", "postgresql+psycopg://u:p@db/saathi"),
        ("sqlite:////data/db/saathi2.sqlite3", "sqlite:////data/db/saathi2.sqlite3"),
    ],
)
def test_sqlalchemy_url_selects_psycopg_for_both_postgres_schemes(database_url: str, expected: str) -> None:
    settings = Settings.model_validate({**example_values(), "DATABASE_URL": database_url})
    assert settings.sqlalchemy_url == expected


def test_production_refuses_the_mock_aa() -> None:
    with pytest.raises(AAError, match="not allowed in production"):
        build_provider(Settings.model_validate({**example_values(), "SAATHI_ENV": "production"}))


def test_setu_needs_its_credentials() -> None:
    with pytest.raises(AAError, match="SETU_CLIENT_ID, SETU_CLIENT_SECRET"):
        build_provider(Settings.model_validate({**example_values(), "AA_PROVIDER": "setu"}))
    configured = Settings.model_validate(
        {
            **example_values(),
            "AA_PROVIDER": "setu",
            "SETU_CLIENT_ID": "c",
            "SETU_CLIENT_SECRET": "s",
            "SETU_PRODUCT_INSTANCE_ID": "p",
            "SETU_WEBHOOK_TOKEN": "t",
        }
    )
    assert build_provider(configured).name == "setu"
