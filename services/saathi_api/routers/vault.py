"""Emergency vault (spec §6.4, §9 Vault): documents, their files, and sharing with Family Circle members."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.storage.objects import ObjectStore, get_object_store
from core.vault import service
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/vault", tags=["vault"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
StoreDep = Annotated[ObjectStore, Depends(get_object_store)]


class ShareIn(BaseModel):
    member_user_id: uuid.UUID


def _fail(error: service.VaultError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=str(error))


@router.get("/documents")
def list_documents(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    """Your documents and the ones Family Circle owners shared with you."""
    return [service.document_view(session, document, user) for document in service.visible_documents(session, user)]


@router.post("/documents", status_code=201)
def upload(
    session: SessionDep,
    user: UserDep,
    store: StoreDep,
    file: Annotated[UploadFile, File(description="JPEG, PNG or PDF up to 10 MB")],
    doc_type: Annotated[str, Form(description=", ".join(service.DOC_TYPES))],
    title: Annotated[str | None, Form(max_length=120)] = None,
    owner_user_id: Annotated[
        uuid.UUID | None, Form(description="Upload into this owner's vault (needs raise_claim)")
    ] = None,
) -> dict[str, Any]:
    data = file.file.read(service.MAX_BYTES + 1)
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    try:
        document = service.store_document(
            session,
            store,
            uploader=user,
            owner_id=owner_user_id or user.id,
            doc_type=doc_type,
            content_type=content_type,
            data=data,
            title=title,
        )
    except service.VaultError as error:
        raise _fail(error) from None
    return service.document_view(session, document, user)


@router.get("/documents/{document_id}")
def get_document(document_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        return service.document_view(session, service.readable(session, user, document_id), user)
    except service.VaultError as error:
        raise _fail(error) from None


@router.get("/documents/{document_id}/content")
def get_content(document_id: uuid.UUID, session: SessionDep, user: UserDep, store: StoreDep) -> Response:
    """The file itself, for viewing or for the app's encrypted offline copy."""
    try:
        document, data = service.read_content(session, store, user, document_id)
    except service.VaultError as error:
        raise _fail(error) from None
    return Response(
        content=data,
        media_type=document.content_type or "application/octet-stream",
        headers={"Cache-Control": "no-store", "X-Content-SHA256": document.sha256 or ""},
    )


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, session: SessionDep, user: UserDep, store: StoreDep) -> None:
    try:
        service.delete(session, store, user, document_id)
    except service.VaultError as error:
        raise _fail(error) from None


@router.post("/documents/{document_id}/share")
def share(document_id: uuid.UUID, body: ShareIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        service.share(session, user, document_id, body.member_user_id)
        return service.document_view(session, service.readable(session, user, document_id), user)
    except service.VaultError as error:
        raise _fail(error) from None


@router.delete("/documents/{document_id}/share/{member_user_id}")
def unshare(document_id: uuid.UUID, member_user_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        service.unshare(session, user, document_id, member_user_id)
        return service.document_view(session, service.readable(session, user, document_id), user)
    except service.VaultError as error:
        raise _fail(error) from None
