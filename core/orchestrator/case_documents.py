"""Photos and PDFs attached to a case (spec §9 `POST /cases/{id}/documents`): a hospital estimate, a bill, a letter.

They are filed in the owner's emergency vault (core/vault), tagged with the case; a member who adds one keeps
access through an automatic share. Reading them (OCR) arrives with a real LLM provider.
"""

from __future__ import annotations

from typing import Final

from sqlalchemy.orm import Session

from core.family.service import actor_label
from core.gateway.audit import append_audit
from core.orchestrator.common import add_timeline
from core.storage.objects import ObjectStore
from core.vault.service import DOC_TYPES as VAULT_DOC_TYPES
from core.vault.service import MAX_BYTES, VaultError, store_document
from db.models import Case, User, VaultDocument

__all__ = ["CASE_DOC_TYPES", "MAX_BYTES", "VaultError", "attach"]

CASE_DOC_TYPES: Final = {
    key: VAULT_DOC_TYPES[key] for key in ("estimate", "bill", "prescription", "discharge_summary", "settlement_letter")
} | {"other": VAULT_DOC_TYPES["other"]}


def attach(
    session: Session, store: ObjectStore, *, actor: User, case: Case, doc_type: str, content_type: str, data: bytes
) -> VaultDocument:
    owner_id = case.acting_for_user_id or case.user_id
    if actor.id not in (case.user_id, owner_id):
        raise VaultError("Only the person who raised this case, or the person it is for, can add documents.", 403)
    if doc_type not in CASE_DOC_TYPES:
        raise VaultError(f"doc_type must be one of {', '.join(CASE_DOC_TYPES)}.")
    document = store_document(
        session,
        store,
        uploader=actor,
        owner_id=owner_id,
        doc_type=doc_type,
        content_type=content_type,
        data=data,
        tags=[f"case:{case.id}"],
        folder="cases",
    )
    who = "You" if actor.id == owner_id else actor_label(session, actor.id, owner_id)
    add_timeline(session, case, "document_added", f"{CASE_DOC_TYPES[doc_type]} added", f"Added by {who}")
    append_audit(
        session,
        action="case.document_added",
        actor_user_id=actor.id,
        on_behalf_of_user_id=owner_id if owner_id != actor.id else None,
        case_id=case.id,
        payload={"document": document.id, "doc_type": doc_type, "bytes": len(data)},
    )
    session.flush()
    return document
