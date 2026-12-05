""" "Try the demo" (G7): each visitor gets their own copy of the Rahul scenario, signed in as Rahul.

A workspace W copies the scenario's people onto demo numbers (+91 09WWWWW + the persona's suffix, core/demo/phones.py)
and suffixes everything else that must be unique (AA consent handles, vault storage keys), so visitors never see each
other's cases. Each person is linked to an Account Aggregator sandbox test account (config/rules/demo.yaml):
- `sandbox` (Setu connected): no bank data is seeded; linking a bank goes to Setu's sandbox for the linked mobile,
  with the test bank pre-selected, and the visitor approves on Setu's screens.
- `synthetic` (Setu not connected): the scenario's synthetic bank data is seeded, as the dev seed does, and labelled.
Workspaces expire after `workspace_ttl_hours`; expired ones are deleted, with their people's data and files, when the
next visitor starts one.
"""

from __future__ import annotations

import secrets
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from core.config import get_settings
from core.demo.phones import MAX_WORKSPACE, demo_phone, workspace_of
from core.demo.sandbox import demo_rules, sandbox_account
from core.fixtures.rahul_scenario import RahulScenario, load_scenario
from core.gateway.audit import append_audit
from core.storage.objects import get_object_store
from db.models import DemoWorkspace, User
from saathi_api.seed.rahul import seed_rahul

AAMode = Literal["sandbox", "synthetic"]
SYNTHETIC_LABEL = "Synthetic bank data (AA sandbox not connected)"
# Seeding writes about 1,300 rows; one at a time keeps SQLite's single writer from failing a second visitor.
_seeding = threading.Lock()
SEED_WAIT_SECONDS = 30


class DemoError(Exception):
    def __init__(self, code: str, message: str, status: int) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def aa_mode() -> AAMode:
    settings = get_settings()
    connected = settings.aa_provider == "setu" and all(
        (
            settings.setu_client_id,
            settings.setu_client_secret,
            settings.setu_product_instance_id,
            settings.setu_webhook_token,
        )
    )
    return "sandbox" if connected else "synthetic"


def workspace_scenario(base: RahulScenario, number: int, *, with_aa_data: bool) -> RahulScenario:
    """The scenario for workspace `number`: demo numbers, and unique consent handles and storage keys."""
    tag = f"W{number:05d}"
    users = {key: user.model_copy(update={"phone": demo_phone(user.phone, number)}) for key, user in base.users.items()}
    consents = [
        consent.model_copy(
            update={"consent_handle": f"{consent.consent_handle}-{tag}", "consent_id": f"{consent.consent_id}-{tag}"}
        )
        for consent in base.aa_consents
    ]
    documents = [
        document.model_copy(update={"storage_key": f"demo/{tag.lower()}/{document.storage_key}"})
        for document in base.vault_documents
    ]
    return base.model_copy(
        update={
            "fixture_id": f"{base.fixture_id}-{tag}",
            "users": users,
            "aa_consents": consents if with_aa_data else [],
            "holdings": base.holdings if with_aa_data else [],
            "vault_documents": documents,
        }
    )


@contextmanager
def _one_at_a_time() -> Iterator[None]:
    if not _seeding.acquire(timeout=SEED_WAIT_SECONDS):
        raise DemoError("demo_busy", "Many people are starting the demo. Try again in a moment.", 503)
    try:
        yield
    finally:
        _seeding.release()


def start(session: Session, *, now: datetime, language: str | None = None) -> tuple[DemoWorkspace, User]:
    """A new workspace, seeded; returns it and Rahul, who the visitor is signed in as."""
    if not get_settings().demo_enabled:
        raise DemoError("demo_off", "The demo is not available on this server.", 404)
    rules = demo_rules()
    with _one_at_a_time():
        cleanup_expired(session, now)
        live = session.execute(select(func.count()).where(DemoWorkspace.expires_at > now)).scalar_one()
        if live >= int(rules["max_live_workspaces"]):
            raise DemoError("demo_full", "The demo is full right now. Try again later.", 503)
        used = set(session.execute(select(DemoWorkspace.number)).scalars())
        number = next((n for n in (secrets.randbelow(MAX_WORKSPACE) + 1 for _ in range(50)) if n not in used), None)
        if number is None:
            raise DemoError("demo_full", "The demo is full right now. Try again later.", 503)
        mode = aa_mode()
        scenario = workspace_scenario(load_scenario(), number, with_aa_data=mode == "synthetic")
        summary = seed_rahul(session, scenario=scenario)
        workspace = DemoWorkspace(
            number=number,
            expires_at=now + timedelta(hours=float(rules["workspace_ttl_hours"])),
            people={key: str(user_id) for key, user_id in summary.users.items()},
            aa_mode=mode,
            storage_keys=[document.storage_key for document in scenario.vault_documents],
        )
        session.add(workspace)
        rahul = session.get(User, summary.users["rahul"])
        assert rahul is not None
        if language:
            rahul.language = language
        append_audit(
            session,
            action="demo.workspace_started",
            actor_user_id=rahul.id,
            payload={"workspace": number, "aa_mode": mode, "fixture_id": scenario.fixture_id},
        )
        session.flush()
        return workspace, rahul


def workspace_for(session: Session, user: User, now: datetime) -> DemoWorkspace | None:
    number = workspace_of(user.phone)
    if number is None:
        return None
    workspace = session.execute(select(DemoWorkspace).where(DemoWorkspace.number == number)).scalar_one_or_none()
    return workspace if workspace is not None and workspace.expires_at > now else None


def view(session: Session, workspace: DemoWorkspace, viewer: User) -> dict[str, Any]:
    rules = demo_rules()
    spec = rules["aa_sandbox"]
    people = []
    for key, person in rules["people"].items():
        user_id = workspace.people.get(key)
        user = session.get(User, uuid.UUID(user_id)) if user_id else None
        if user is None:
            continue
        link = sandbox_account(user.phone) if workspace.aa_mode == "sandbox" else None
        people.append(
            {
                "key": key,
                "name": user.name,
                "role": person["role"],
                "is_you": user.id == viewer.id,
                "aa_sandbox": link.view() if link else None,
            }
        )
    return {
        "workspace": f"Demo family {workspace.number:05d}",
        "expires_at": workspace.expires_at,
        "aa_mode": workspace.aa_mode,
        "aa_label": f"{spec['provider']}, test bank {spec['fip']}"
        if workspace.aa_mode == "sandbox"
        else SYNTHETIC_LABEL,
        "you": next((p["key"] for p in people if p["is_you"]), None),
        "people": people,
    }


def switch(session: Session, user: User, person: str, now: datetime) -> tuple[DemoWorkspace, User]:
    workspace = workspace_for(session, user, now)
    if workspace is None:
        raise DemoError("not_demo", "This account is not part of a demo family.", 404)
    target_id = workspace.people.get(person)
    target = session.get(User, uuid.UUID(target_id)) if target_id else None
    if target is None:
        raise DemoError("no_such_person", "There is no one by that name in this demo family.", 404)
    append_audit(
        session,
        action="demo.person_switched",
        actor_user_id=user.id,
        payload={"workspace": workspace.number, "to": person},
    )
    return workspace, target


def cleanup_expired(session: Session, now: datetime) -> int:
    """Delete expired workspaces: their people (and so everything those people hold) and their vault files."""
    expired = session.execute(select(DemoWorkspace).where(DemoWorkspace.expires_at <= now)).scalars().all()
    store = get_object_store()
    for workspace in expired:
        ids = [uuid.UUID(user_id) for user_id in workspace.people.values()]
        session.execute(delete(User).where(User.id.in_(ids)))
        for key in workspace.storage_keys:
            store.delete(key)
        append_audit(session, action="demo.workspace_deleted", payload={"workspace": workspace.number})
        session.delete(workspace)
    session.flush()
    return len(expired)
