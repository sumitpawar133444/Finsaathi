from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

os.environ["SAATHI_ENV"] = "test"
# Encrypted document files (seeded vault, uploads) go to a throwaway folder, never data/objects.
os.environ["SAATHI_OBJECT_STORE_DIR"] = tempfile.mkdtemp(prefix="saathi-test-objects-")
os.environ.pop("SAATHI_ENCRYPTION_KEYS", None)
os.environ["AA_PROVIDER"] = "mock"
# Tests deliver mock AA webhooks explicitly (see deliver_webhooks); never from background threads.
os.environ["MOCK_AA_DELIVER_WEBHOOKS"] = "false"
# Likewise the offline NHCX payer's answers: tests drain its outbox and post them to the callbacks themselves.
os.environ["NHCX_OFFLINE_DELIVER"] = "false"
# Tests run the signals job explicitly (POST /dev/signals/run or run_signals), never on a timer.
os.environ["SIGNALS_SCHEDULER_ENABLED"] = "false"
# Never the developer's Sarvam setup from .env (environment variables win over .env): no real speech calls, no key.
os.environ["SPEECH_PROVIDER"] = "mock"
# Tests cover the production sign-in limits and lockout (off by default outside production).
os.environ["SIGN_IN_LIMITS_ENABLED"] = "true"
os.environ["SARVAM_API_KEY"] = ""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from core.clock import get_clock
from core.config import REPO_ROOT, get_settings
from core.security.encryption import KeyRing, set_keyring
from db import session as db_session
from db.session import make_engine
from integrations.aa.factory import set_aa_provider
from integrations.aa.mock import MockAAProvider


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


def alembic_config(url: str) -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logger"] = False
    return config


def make_test_keyring() -> KeyRing:
    return KeyRing({"test-key-1": os.urandom(32)}, "test-key-1", os.urandom(32))


@pytest.fixture(scope="session", autouse=True)
def _test_settings() -> Iterator[None]:
    get_settings.cache_clear()
    set_keyring(make_test_keyring())
    yield
    set_keyring(None)


@pytest.fixture(autouse=True)
def _real_clock() -> Iterator[None]:
    get_clock().reset()
    yield
    get_clock().reset()


@pytest.fixture(autouse=True)
def _fresh_rate_limits() -> Iterator[None]:
    from core.security.rate_limit import limiter

    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture(autouse=True)
def _fresh_speech_providers() -> Iterator[None]:
    from integrations.speech.factory import set_speech_providers

    set_speech_providers()
    yield
    set_speech_providers()


@pytest.fixture(autouse=True)
def _fresh_claims_exchange() -> Iterator[None]:
    from integrations.nhcx.exchange import set_exchange

    set_exchange(None, reset=True)
    yield
    set_exchange(None, reset=True)


@pytest.fixture(autouse=True)
def _fresh_mock_partners() -> Iterator[None]:
    from mcp_servers.grievance import tools as grievance
    from mcp_servers.payments import tools as payments

    payments.reset()
    grievance._FILED.clear()
    yield
    payments.reset()
    grievance._FILED.clear()


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("template") / "saathi_template.sqlite3"
    command.upgrade(alembic_config(sqlite_url(path)), "head")
    return path


@pytest.fixture
def engine(migrated_template: Path, tmp_path: Path) -> Iterator[Engine]:
    path = tmp_path / "saathi.sqlite3"
    shutil.copy(migrated_template, path)
    test_engine = make_engine(sqlite_url(path))
    db_session.configure(test_engine)
    yield test_engine
    db_session.configure(None)
    test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as test_session:
        yield test_session


@pytest.fixture
def mock_aa() -> Iterator[MockAAProvider]:
    provider = MockAAProvider(
        webhook_secret=b"test-mock-aa-secret", consent_screen_base_url="http://testserver/mock-aa"
    )
    set_aa_provider(provider)
    yield provider
    set_aa_provider(None)


@pytest.fixture
def client(engine: Engine, mock_aa: MockAAProvider) -> Iterator[TestClient]:
    from saathi_api.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client
