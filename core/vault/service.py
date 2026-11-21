"""Emergency vault (spec §6.4): the family's important documents, encrypted, shared one document at a time.

Who can open a document:
- its owner (whose document it is);
- a Family Circle member the owner shared it with, while they are still an active member of the owner's circle.
A member who uploads for the owner (a case photo, Baba's policy) gets a share automatically; the owner can revoke it.
Only the owner deletes or shares. Every read, share and delete is audited.
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Any, Final

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.family.service import membership, scopes_for
from core.gateway.audit import append_audit
from core.orchestrator.common import owner_name
from core.storage.objects import ObjectStore
from db.models import User, VaultDocument, VaultShare

MAX_BYTES: Final = 10 * 1024 * 1024
DOC_TYPES: Final = {
    "health_policy": "Health policy",
    "kyc_masked": "ID proof (masked)",
    "prescription": "Prescription",
    "discharge_summary": "Discharge summary",
    "nominee_details": "Nominee details",
    "settlement_letter": "Settlement letter",
    "estimate": "Hospital estimate",
    "bill": "Hospital bill",
    "other": "Document",
}
# Content type -> (file extension, leading bytes). The bytes are checked, not just the declared type.
FILE_TYPES: Final = {
    "image/jpeg": ("jpg", b"\xff\xd8\xff"),
    "image/png": ("png", b"\x89PNG\r\n\x1a\n"),
    "application/pdf": ("pdf", b"%PDF-"),
}


class VaultError(Exception):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.status = status


def check_file(content_type: str, data: bytes) -> str:
    """The file extension for an accepted upload."""
    file_type = FILE_TYPES.get(content_type)
    if file_type is None:
        raise VaultError("Send a JPEG, PNG or PDF.", 415)
    extension, magic = file_type
    if not data.startswith(magic):
        raise VaultError("The file does not match its type. Send a JPEG, PNG or PDF.", 415)
    if len(data) > MAX_BYTES:
        raise VaultError("The file is larger than 10 MB.", 413)
    return extension


def store_document(
    session: Session,
    store: ObjectStore,
    *,
    uploader: User,
    owner_id: uuid.UUID,
    doc_type: str,
    content_type: str,
    data: bytes,
    title: str | None = None,
    tags: list[str] | None = None,
    folder: str = "vault",
) -> VaultDocument:
    """Encrypt and file a document in the owner's vault. A member uploading for the owner needs raise_claim."""
    if doc_type not in DOC_TYPES:
        raise VaultError(f"doc_type must be one of {', '.join(DOC_TYPES)}.")
    if uploader.id != owner_id and "raise_claim" not in scopes_for(session, uploader.id, owner_id):
        raise VaultError("You need raise_claim permission from the owner to add documents for them.", 403)
    extension = check_file(content_type, data)
    document_id = uuid.uuid4()
    document = VaultDocument(
        id=document_id,
        user_id=uploader.id,
        owner_user_id=owner_id,
        doc_type=doc_type,
        storage_key=f"{folder}/{owner_id}/{document_id}.{extension}",
        encrypted=True,
        tags=list(tags or []),
        title=(title or "").strip()[:120] or None,
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
    session.add(document)
    session.flush()
    if uploader.id != owner_id:
        session.add(VaultShare(document_id=document_id, member_user_id=uploader.id, shared_by_user_id=owner_id))
    append_audit(
        session,
        action="vault.upload",
        actor_user_id=uploader.id,
        on_behalf_of_user_id=owner_id if owner_id != uploader.id else None,
        payload={"document": document_id, "doc_type": doc_type, "bytes": len(data)},
    )
    session.flush()
    store.put(document.storage_key, data)  # last, so a failed write rolls back the row
    return document


def _active_share(session: Session, document: VaultDocument, viewer_id: uuid.UUID) -> VaultShare | None:
    share = session.execute(
        select(VaultShare).where(
            VaultShare.document_id == document.id,
            VaultShare.member_user_id == viewer_id,
            VaultShare.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if share is None:
        return None
    row = membership(session, viewer_id, document.owner_user_id)
    return share if row is not None and row.status == "active" else None


def can_read(session: Session, viewer: User, document: VaultDocument) -> bool:
    return viewer.id == document.owner_user_id or _active_share(session, document, viewer.id) is not None


def visible_documents(session: Session, viewer: User) -> list[VaultDocument]:
    shared_ids = select(VaultShare.document_id).where(
        VaultShare.member_user_id == viewer.id, VaultShare.revoked_at.is_(None)
    )
    rows = session.execute(
        select(VaultDocument)
        .where(or_(VaultDocument.owner_user_id == viewer.id, VaultDocument.id.in_(shared_ids)))
        .order_by(VaultDocument.created_at.desc())
    ).scalars()
    return [document for document in rows if can_read(session, viewer, document)]


def readable(session: Session, viewer: User, document_id: uuid.UUID) -> VaultDocument:
    document = session.get(VaultDocument, document_id)
    if document is None or not can_read(session, viewer, document):
        raise VaultError("Document not found.", 404)
    return document


def read_content(
    session: Session, store: ObjectStore, viewer: User, document_id: uuid.UUID
) -> tuple[VaultDocument, bytes]:
    document = readable(session, viewer, document_id)
    try:
        data = store.get(document.storage_key)
    except FileNotFoundError:
        raise VaultError("This document's file is not available.", 404) from None
    append_audit(
        session,
        action="vault.read",
        actor_user_id=viewer.id,
        on_behalf_of_user_id=document.owner_user_id if document.owner_user_id != viewer.id else None,
        payload={"document": document.id},
    )
    return document, data


def _owned(session: Session, owner: User, document_id: uuid.UUID) -> VaultDocument:
    document = readable(session, owner, document_id)
    if document.owner_user_id != owner.id:
        raise VaultError("Only the document's owner can do this.", 403)
    return document


def share(session: Session, owner: User, document_id: uuid.UUID, member_user_id: uuid.UUID) -> VaultShare:
    document = _owned(session, owner, document_id)
    row = membership(session, member_user_id, owner.id)
    if row is None or row.status != "active":
        raise VaultError("You can share documents only with active members of your Family Circle.", 422)
    existing = session.execute(
        select(VaultShare).where(VaultShare.document_id == document.id, VaultShare.member_user_id == member_user_id)
    ).scalar_one_or_none()
    if existing is None:
        existing = VaultShare(document_id=document.id, member_user_id=member_user_id, shared_by_user_id=owner.id)
        session.add(existing)
    existing.revoked_at = None
    append_audit(
        session,
        action="vault.share",
        actor_user_id=owner.id,
        payload={"document": document.id, "member": member_user_id},
    )
    session.flush()
    return existing


def unshare(session: Session, owner: User, document_id: uuid.UUID, member_user_id: uuid.UUID) -> None:
    document = _owned(session, owner, document_id)
    existing = session.execute(
        select(VaultShare).where(VaultShare.document_id == document.id, VaultShare.member_user_id == member_user_id)
    ).scalar_one_or_none()
    if existing is None or existing.revoked_at is not None:
        raise VaultError("This document is not shared with that person.", 404)
    existing.revoked_at = utcnow()
    append_audit(
        session,
        action="vault.unshare",
        actor_user_id=owner.id,
        payload={"document": document.id, "member": member_user_id},
    )
    session.flush()


def delete(session: Session, store: ObjectStore, owner: User, document_id: uuid.UUID) -> None:
    document = _owned(session, owner, document_id)
    key = document.storage_key
    session.delete(document)
    append_audit(session, action="vault.delete", actor_user_id=owner.id, payload={"document": document_id})
    session.flush()
    store.delete(key)


def document_view(session: Session, document: VaultDocument, viewer: User) -> dict[str, Any]:
    owner = session.get(User, document.owner_user_id)
    mine = viewer.id == document.owner_user_id
    shares: list[dict[str, Any]] = []
    if mine:
        for row in session.execute(
            select(VaultShare).where(VaultShare.document_id == document.id, VaultShare.revoked_at.is_(None))
        ).scalars():
            member = session.get(User, row.member_user_id)
            shares.append({"member_user_id": row.member_user_id, "name": member.name if member else None})
    return {
        "id": document.id,
        "doc_type": document.doc_type,
        "type_label": DOC_TYPES.get(document.doc_type, "Document"),
        "title": document.title,
        "owner": {
            "user_id": document.owner_user_id,
            "label": "You" if mine or owner is None else owner_name(session, viewer.id, owner),
        },
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "sha256": document.sha256,
        "tags": document.tags,
        "created_at": document.created_at,
        "mine": mine,
        "shared_with": shares,
    }
