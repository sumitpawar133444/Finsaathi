"""POST /dev/seed/rahul: load the §13 Rahul scenario into the database.

Seeding is idempotent: it deletes the scenario's users (their rows cascade) and inserts everything again. The audit
log is append-only, so earlier seed entries stay and a new one is added. Only state that exists at the anchor
(2 Dec 2026) is seeded; later events in the fixture's `later` block belong to the milestones that use them.

Account Aggregator data goes through the same path as a live fetch: the mock AA's fixture data is stored as an
encrypted snapshot under an ACTIVE consent and normalised (categories, recurring detection) by core.signals.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.orm import Session

from core.consent.service import ingest_fi_data
from core.credit import service as credit
from core.fixtures.rahul_scenario import RahulScenario, load_scenario
from core.fixtures.synthetic_pdf import text_pdf
from core.gateway.audit import append_audit
from core.money import format_inr
from core.profile.service import default_amounts
from core.security.lookups import phone_lookup
from core.storage.objects import get_object_store
from db.models import (
    AAConsent,
    Account,
    BudgetPlan,
    FamilyCircle,
    FamilyMember,
    FamilyScope,
    Goal,
    Policy,
    PolicyClause,
    User,
    VaultDocument,
    VaultShare,
)
from integrations.aa.mock import fixture_fi_data
from integrations.bureau.mock import MockBureauProvider

AA_SOURCE = "aa:mock"


@dataclass
class SeedSummary:
    fixture_id: str
    anchor: datetime
    timeline: dict[str, datetime]
    users: dict[str, uuid.UUID]
    family_circle_id: uuid.UUID | None
    consents: dict[str, uuid.UUID]
    accounts: dict[str, uuid.UUID]
    transactions: int
    policies: dict[str, uuid.UUID]
    vault_documents: dict[str, uuid.UUID]
    audit_seq: int
    replaced_users: int = 0
    counts: dict[str, int] = field(default_factory=dict)


def seed_rahul(
    session: Session, *, include_family_circle: bool = True, scenario: RahulScenario | None = None
) -> SeedSummary:
    scenario = scenario or load_scenario()
    lookups = {key: phone_lookup(user.phone) for key, user in scenario.users.items()}
    deleted = cast(CursorResult[Any], session.execute(delete(User).where(User.phone_lookup.in_(lookups.values()))))
    replaced = deleted.rowcount or 0
    session.expire_all()

    users: dict[str, uuid.UUID] = {}
    for key, fixture_user in scenario.users.items():
        user = User(
            id=uuid.uuid4(),
            phone=fixture_user.phone,
            phone_lookup=lookups[key],
            name=fixture_user.name,
            language=fixture_user.language,
            dob=fixture_user.dob,
            city=fixture_user.city,
            pay_now_cap=Decimal(str(cap)) if (cap := fixture_user.preferences.get("pay_now_cap")) else None,
        )
        session.add(user)
        users[key] = user.id
    session.flush()

    circle_id = _seed_family(session, scenario, users) if include_family_circle else None
    consents, accounts, snapshots, transactions, holdings = _seed_aa_data(session, scenario, users)
    policies = _seed_policies(session, scenario, users)
    vault = _seed_vault(session, scenario, users)
    goals = _seed_goals(session, scenario, users)
    credit_consents = _seed_credit(session, scenario, users)
    _seed_budget(session, scenario, users)

    counts = {
        "users": len(users),
        "family_members": len(scenario.family_circle.members) if include_family_circle else 0,
        "aa_consents": len(consents),
        "fi_snapshots": snapshots,
        "accounts": len(accounts),
        "transactions": transactions,
        "holdings": holdings,
        "policies": len(policies),
        "vault_documents": len(vault),
        "goals": len(goals),
        "credit_consents": len(credit_consents),
    }
    entry = append_audit(
        session,
        action="dev.seed.rahul",
        payload={"fixture_id": scenario.fixture_id, "family_circle": include_family_circle, "counts": counts},
    )
    return SeedSummary(
        fixture_id=scenario.fixture_id,
        anchor=scenario.anchor,
        timeline=dict(scenario.timeline),
        users=users,
        family_circle_id=circle_id,
        consents=consents,
        accounts=accounts,
        transactions=transactions,
        policies=policies,
        vault_documents=vault,
        audit_seq=entry.seq,
        replaced_users=replaced,
        counts=counts,
    )


def _seed_family(session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]) -> uuid.UUID:
    spec = scenario.family_circle
    circle = FamilyCircle(id=uuid.uuid4(), owner_user_id=users[spec.owner])
    session.add(circle)
    session.flush()
    for member_spec in spec.members:
        member = FamilyMember(
            id=uuid.uuid4(),
            circle_id=circle.id,
            member_user_id=users[member_spec.user],
            relation=member_spec.relation,
            owner_alias=member_spec.owner_alias,
            status=member_spec.status,
            created_at=member_spec.granted_at,
            updated_at=member_spec.granted_at,
        )
        session.add(member)
        session.flush()
        for scope in member_spec.scopes:
            session.add(FamilyScope(member_id=member.id, scope=scope, granted_at=member_spec.granted_at))
        append_audit(
            session,
            action="family.member_added",
            actor_user_id=users[spec.owner],
            payload={"member": member_spec.user, "relation": member_spec.relation, "scopes": member_spec.scopes},
        )
    session.flush()
    return circle.id


def _seed_aa_data(
    session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]
) -> tuple[dict[str, uuid.UUID], dict[str, uuid.UUID], int, int, int]:
    consents: dict[str, uuid.UUID] = {}
    accounts: dict[str, uuid.UUID] = {}
    snapshots = transactions = holdings = 0
    for spec in scenario.aa_consents:
        consent = AAConsent(
            id=uuid.uuid4(),
            user_id=users[spec.user],
            provider="mock",
            template=spec.template,
            consent_handle=spec.consent_handle,
            consent_id=spec.consent_id,
            status=spec.status,
            purpose_code=spec.purpose_code,
            fi_types=list(spec.fi_types),
            data_range_from=spec.data_range_from,
            data_range_to=spec.data_range_to,
            data_life=spec.data_life,
            frequency=spec.frequency,
            expires_at=spec.approved_at + timedelta(days=spec.expires_in_days),
            playbook=spec.playbook,
            created_at=spec.approved_at,
            updated_at=spec.approved_at,
        )
        session.add(consent)
        session.flush()
        consents[spec.key] = consent.id
        fi = fixture_fi_data(
            scenario,
            scenario.users[spec.user].phone,
            tuple(spec.fi_types),
            spec.data_range_from,
            spec.data_range_to,
            tuple(spec.consent_types),
        )
        result = ingest_fi_data(session, consent, fi, fetched_at=spec.fetched_at, source=AA_SOURCE)
        snapshots += result.snapshots
        transactions += result.transactions
        holdings += result.holdings
        append_audit(
            session,
            action="aa.data_fetched",
            actor_user_id=users[spec.user],
            consent_id=consent.id,
            tool="aa.mock.fetch_data",
            payload={"fixture_id": scenario.fixture_id, **result.as_counts()},
        )
        by_masked = {
            masked: account_id
            for masked, account_id in session.execute(
                select(Account.masked_number, Account.id).where(Account.consent_id == consent.id)
            )
        }
        for account in (a for a in scenario.accounts if a.consent == spec.key):
            accounts[account.key] = by_masked[account.masked_number]
    return consents, accounts, snapshots, transactions, holdings


def _seed_credit(session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]) -> dict[str, uuid.UUID]:
    """Credit-report consents (Saathi's own record, not the AA) and the synthetic report from the mock bureau."""
    consents: dict[str, uuid.UUID] = {}
    bureau = MockBureauProvider()
    for spec in scenario.credit_consents:
        user = session.get(User, users[spec.user])
        assert user is not None
        consent, _ = credit.grant_consent(session, user, spec.granted_at)
        consent.created_at = consent.updated_at = spec.granted_at
        credit.fetch_report(session, user, consent, bureau, spec.granted_at)
        consents[spec.key] = consent.id
    session.flush()
    return consents


def _seed_policies(session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]) -> dict[str, uuid.UUID]:
    """Policies the family uploaded to the vault (not fetched through the AA, so no consent_id)."""
    policies: dict[str, uuid.UUID] = {}
    for spec in scenario.policies:
        policy = Policy(
            id=uuid.uuid4(),
            user_id=users[spec.user],
            insurer=spec.insurer,
            policy_number_masked=spec.policy_number_masked,
            type=spec.type,
            sum_insured=spec.sum_insured,
            room_rent_cap_type=spec.room_rent_cap_type,
            room_rent_cap_value=spec.room_rent_cap_value,
            copay_pct=spec.copay_pct,
            waiting_periods=dict(spec.waiting_periods),
            renewal_date=spec.renewal_date,
            source=spec.source,
            source_ref=spec.source_ref,
            observed_at=spec.observed_at,
            created_at=spec.observed_at,
            updated_at=spec.observed_at,
        )
        session.add(policy)
        session.flush()
        for clause in spec.clauses:
            session.add(PolicyClause(policy_id=policy.id, clause_ref=clause.clause_ref, text=clause.text))
        policies[spec.key] = policy.id
    session.flush()
    return policies


def _seed_vault(session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]) -> dict[str, uuid.UUID]:
    """Vault documents with a synthetic file each (a one-page PDF); the member who uploaded keeps a share."""
    store = get_object_store()
    documents: dict[str, uuid.UUID] = {}
    for spec in scenario.vault_documents:
        data = text_pdf(_document_lines(scenario, spec.key))
        document = VaultDocument(
            id=uuid.uuid4(),
            user_id=users[spec.uploaded_by],
            owner_user_id=users[spec.owner],
            doc_type=spec.doc_type,
            storage_key=spec.storage_key,
            encrypted=True,
            tags=list(spec.tags),
            title=spec.title,
            content_type="application/pdf",
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )
        session.add(document)
        session.flush()
        if spec.uploaded_by != spec.owner:
            session.add(
                VaultShare(
                    document_id=document.id,
                    member_user_id=users[spec.uploaded_by],
                    shared_by_user_id=users[spec.owner],
                )
            )
        store.put(spec.storage_key, data)
        documents[spec.key] = document.id
    session.flush()
    return documents


def _seed_goals(session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]) -> dict[str, uuid.UUID]:
    """Savings goals the users set up in the app before the anchor (synthetic)."""
    goals: dict[str, uuid.UUID] = {}
    for spec in scenario.goals:
        goal = Goal(
            id=uuid.uuid4(),
            user_id=users[spec.user],
            name=spec.name,
            type=spec.type,
            target_amount=spec.target_amount,
            target_date=spec.target_date,
            current_savings=spec.current_savings,
            monthly_contribution=spec.monthly_contribution,
            priority=spec.priority,
            status=spec.status,
            created_at=spec.created_at,
            updated_at=spec.created_at,
        )
        session.add(goal)
        goals[spec.key] = goal.id
    session.flush()
    return goals


def _seed_budget(session: Session, scenario: RahulScenario, users: dict[str, uuid.UUID]) -> int:
    """Rahul's monthly budget plan (synthetic): the default from his consented 3-month averages at the anchor,
    rounded by config/rules/budget.yaml, stored as if he had kept it (C6)."""
    rahul = session.get(User, users["rahul"])
    assert rahul is not None
    amounts = default_amounts(session, rahul, scenario.anchor)
    for category, amount in sorted(amounts.items()):
        session.add(
            BudgetPlan(
                user_id=rahul.id,
                category=category,
                amount=amount,
                source="seed",
                created_at=scenario.anchor,
                updated_at=scenario.anchor,
            )
        )
    session.flush()
    return len(amounts)


def _document_lines(scenario: RahulScenario, key: str) -> list[str]:
    policy = next((p for p in scenario.policies if p.source_ref == f"vault:{key}"), None)
    lines = ["SYNTHETIC DEMO DOCUMENT - not a real policy", ""]
    if policy is None:
        return lines
    owner = scenario.users[policy.user]
    lines += [
        "Policy schedule",
        f"Insurer: {policy.insurer}",
        f"Policy number: {policy.policy_number_masked}",
        f"Insured person: {owner.name}",
        f"Sum insured: {format_inr(policy.sum_insured).replace('₹', 'Rs ')}",
        f"Renewal date: {policy.renewal_date}",
        "",
    ]
    for clause in policy.clauses:
        lines.append(f"Clause {clause.clause_ref}:")
        words, line = clause.text.split(), ""
        for word in words:
            if len(line) + len(word) > 90:
                lines.append(f"  {line}")
                line = ""
            line = f"{line} {word}".strip()
        lines.append(f"  {line}")
    return lines
