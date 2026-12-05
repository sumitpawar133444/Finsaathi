from __future__ import annotations

import pytest
from dotenv import dotenv_values

from core.config import REPO_ROOT, REPO_SQLITE_URL, DatabaseUrlError, Settings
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


@pytest.mark.parametrize("blank", ["", "   ", "\n", '""', "''", ' " " '])
def test_blank_database_url_falls_back_to_the_default(blank: str) -> None:
    assert Settings.model_validate({**example_values(), "DATABASE_URL": blank}).sqlalchemy_url == REPO_SQLITE_URL
    container = {"SAATHI_DEFAULT_DATABASE_URL": "sqlite:////data/db/saathi2.sqlite3", "DATABASE_URL": blank}
    settings = Settings.model_validate({**example_values(), **container})
    assert settings.sqlalchemy_url == "sqlite:////data/db/saathi2.sqlite3"


def test_unset_database_url_uses_the_default() -> None:
    assert Settings.model_validate(example_values()).sqlalchemy_url == REPO_SQLITE_URL


@pytest.mark.parametrize(
    "pasted",
    [
        '"postgres://u:p@h:5432/d"',
        "'postgresql://u:p@h:5432/d'",
        "  postgres://u:p@h:5432/d\n",
        ' "postgresql://u:p@h:5432/d" ',
    ],
)
def test_quotes_and_whitespace_around_database_url_are_dropped(pasted: str) -> None:
    settings = Settings.model_validate({**example_values(), "DATABASE_URL": pasted})
    assert settings.sqlalchemy_url == "postgresql+psycopg://u:p@h:5432/d"


@pytest.mark.parametrize(
    ("garbage", "scheme"),
    [
        ("xyz://admin:s3cr3t-pw@db.internal/saathi", 'scheme "xyz", host "db.internal"'),
        ("DATABASE_URL=postgresql://admin:s3cr3t-pw@db/saathi", 'scheme "missing or unreadable"'),
        ('"postgres://admin:s3cr3t-pw@db/saathi', 'scheme "missing or unreadable"'),
        ("admin:s3cr3t-pw", 'scheme "missing or unreadable"'),
    ],
)
def test_invalid_database_url_fails_clearly_without_the_password(garbage: str, scheme: str) -> None:
    settings = Settings.model_validate({**example_values(), "DATABASE_URL": garbage})
    with pytest.raises(DatabaseUrlError) as caught:
        _ = settings.sqlalchemy_url
    message = str(caught.value)
    assert message.startswith("DATABASE_URL is not a valid database URL")
    assert scheme in message
    assert "Internal Database URL" in message
    assert "s3cr3t" not in message
    assert caught.value.__cause__ is None and caught.value.__suppress_context__


def test_production_refuses_the_mock_aa() -> None:
    with pytest.raises(AAError, match="not allowed in production"):
        build_provider(Settings.model_validate({**example_values(), "SAATHI_ENV": "production"}))


@pytest.mark.parametrize(
    ("env", "provider"),
    [
        ({}, "setu"),
        ({"INTEGRATIONS_MODE": "sandbox"}, "setu"),
        ({"INTEGRATIONS_MODE": "offline"}, "mock"),
        ({"INTEGRATIONS_MODE": "offline", "AA_PROVIDER": "setu"}, "setu"),
        ({"AA_PROVIDER": "mock"}, "mock"),
        ({"AA_PROVIDER": ""}, "setu"),
    ],
)
def test_the_aa_sandbox_is_the_default_and_the_mock_an_offline_fallback(
    monkeypatch: pytest.MonkeyPatch, env: dict[str, str], provider: str
) -> None:
    for name in ("AA_PROVIDER", "INTEGRATIONS_MODE"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert Settings(_env_file=None).aa_provider == provider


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
