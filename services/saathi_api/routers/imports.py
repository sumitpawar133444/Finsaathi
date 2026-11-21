"""Bank statement uploads (FinSaathi Coach C1).

- POST /imports (multipart: `file`, `agree=true`, optional `profile`): store the file encrypted under a new
  `statement_import` consent, read it, skip duplicates, categorise. 201 with the summary. 413 over 10 MB, 415 for
  anything but CSV (PDF and SMS come later), 422 without `agree` or when no transactions can be found.
- GET /imports: the uploads, the consent wording to show before uploading, and the limits.
- GET /imports/{id}: the summary, the rows that couldn't be read (with reasons) and a fact for every number.
- DELETE /imports/{id}: delete the upload, its transactions and its file.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from core.clock import utcnow
from core.ingest import service
from core.ingest.csv_parser import csv_rules
from core.ingest.models import ImportFileError
from core.storage.objects import ObjectStore, get_object_store
from db.models import User
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/imports", tags=["statement imports"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
StoreDep = Annotated[ObjectStore, Depends(get_object_store)]


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Statement upload not found.")


@router.get("")
def list_imports(session: SessionDep, user: UserDep) -> dict[str, Any]:
    settings = service.import_settings()
    return {
        "imports": [service.import_view(session, row) for row in service.list_imports(session, user)],
        "consent": service.consent_terms(),
        "limits": {"max_bytes": settings.max_bytes, "kinds": list(settings.accepted_kinds)},
        "profiles": [{"id": p.id, "bank": p.bank} for p in csv_rules().profiles],
    }


@router.post("", status_code=201)
def upload(
    session: SessionDep,
    user: UserDep,
    store: StoreDep,
    file: Annotated[UploadFile, File(description="A bank statement as CSV, up to 10 MB")],
    agree: Annotated[bool, Form(description="The user read the consent wording (GET /imports) and agrees")] = False,
    profile: Annotated[str | None, Form(description="Force a bank layout (GET /imports `profiles`)")] = None,
) -> Any:
    if not agree:
        return JSONResponse(
            {"detail": "Agree to the statement upload consent first.", "consent": service.consent_terms()},
            status_code=422,
        )
    data = file.file.read(service.import_settings().max_bytes + 1)
    try:
        row = service.import_statement(
            session,
            store,
            user,
            data=data,
            filename=file.filename,
            content_type=file.content_type,
            now=utcnow(),
            profile=profile or None,
        )
    except ImportFileError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from None
    return service.import_view(session, row, detail=True)


@router.get("/{import_id}")
def get_import(import_id: uuid.UUID, session: SessionDep, user: UserDep) -> dict[str, Any]:
    try:
        return service.import_view(session, service.get_import(session, user, import_id), detail=True)
    except service.ImportNotFound:
        raise _not_found() from None


@router.delete("/{import_id}")
def delete_import(import_id: uuid.UUID, session: SessionDep, user: UserDep, store: StoreDep) -> dict[str, Any]:
    try:
        deleted = service.delete_import(session, store, user, import_id, utcnow())
    except service.ImportNotFound:
        raise _not_found() from None
    return {"id": str(import_id), "deleted": deleted}
