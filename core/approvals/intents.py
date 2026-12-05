"""Canonical action intents and their hashes (§5 step 1), and what a device signs (§5 step 4).

An intent is exactly {case_id, action, amount, counterparty, account_or_policy_ref, acting_for, created_at, nonce};
intent_hash = SHA-256 of its canonical JSON (core/security/canonical.py: sorted keys, no whitespace, Decimal as its
exact string, UTC timestamps with microseconds). An approval covers one or more intents; the device signs the
bundle hash (over the intent hashes, in order) together with a fresh server challenge.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from typing import Any

from core.gateway.tools import IntentTerms
from core.rules import load_rule_file
from core.security.canonical import canonical_json, sha256_hex

INTENT_FIELDS = (
    "case_id",
    "action",
    "amount",
    "counterparty",
    "account_or_policy_ref",
    "acting_for",
    "created_at",
    "nonce",
)


@lru_cache
def rules() -> dict[str, Any]:
    return load_rule_file("approvals")


def intent_record(
    case_id: uuid.UUID,
    terms: IntentTerms,
    acting_for: uuid.UUID | None,
    created_at: datetime,
    nonce: str,
) -> dict[str, Any]:
    return {
        "case_id": str(case_id),
        "action": terms.action,
        "amount": None if terms.amount is None else str(terms.amount.quantize(Decimal("0.01"))),
        "counterparty": terms.counterparty,
        "account_or_policy_ref": terms.account_or_policy_ref,
        "acting_for": str(acting_for) if acting_for else None,
        "created_at": created_at,
        "nonce": nonce,
    }


def canonical(record: dict[str, Any]) -> str:
    if set(record) != set(INTENT_FIELDS):
        raise ValueError(f"an intent has exactly the fields {', '.join(INTENT_FIELDS)}")
    return canonical_json(record)


def intent_hash(record: dict[str, Any]) -> str:
    return sha256_hex(canonical(record))


def bundle_hash(request_id: uuid.UUID, intent_hashes: list[str]) -> str:
    """What one approval covers: the request and its intents, in execution order."""
    return sha256_hex(canonical_json({"approval_request": str(request_id), "intents": intent_hashes}))


def signing_payload(bundle: str, challenge: str) -> bytes:
    """The exact bytes a device signs: "saathi-approval-v1\\n<bundle hash>\\n<challenge>". WebAuthn signs its
    SHA-256 as the challenge."""
    return f"{rules()['signing_domain']}\n{bundle}\n{challenge}".encode("ascii")


def registration_payload(challenge: str) -> bytes:
    """What a new device key signs to prove it holds the key: "saathi-device-v1\\n<challenge>"."""
    return f"{rules()['registration_domain']}\n{challenge}".encode("ascii")
