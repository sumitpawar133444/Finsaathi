"""Bank statement uploads (FinSaathi Coach C1-C3).

- POST /imports (multipart: `file`, `agree=true`, optional `profile`, optional `password`): store the file encrypted
  under a new `statement_import` consent, read it (CSV or PDF), skip duplicates, categorise. 201 with the summary;
  status `needs_review` when a PDF's transactions don't add up to its printed balances (the gap is a fact) or it is
  a scan with no text. 413 over 10 MB, 415 for any other file type, 422 without `agree`, when no transactions can be
  found, or with code `pdf_password_required` when a protected PDF's password is missing or wrong. The password is
  used to open the file and never stored or logged.
- POST /imports/sms (JSON: `messages` [{sender, body, received_at}], `agree`): a batch of pasted or shared bank SMS
  (up to 500) as one upload of kind `sms`, under the same consent flow. OTPs, offers and declined payments are left
  out; a transaction already held from a statement or the Account Aggregator is skipped as a duplicate.
- GET /imports: the uploads, the consent wording to show before uploading, and the limits.
- GET /imports/{id}: the summary, the rows that couldn't be read (with reasons) and a fact for every number.
- DELETE /imports/{id}: delete the upload, its transactions and its file.
Each upload is followed by a profile snapshot (C6); deleting one deletes the snapshots computed from it.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.clock import IST, utcnow
from core.ingest import service
from core.ingest.csv_parser import csv_rules
from core.ingest.models import ImportFileError
from core.ingest.pdf_parser import pdf_rules
from core.ingest.sms_parser import SmsMessage
from core.profile import service as profile_service
from core.storage.objects import ObjectStore, get_object_store
from db.models import User
from integrations.llm.provider import LLMProvider, get_llm_provider
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/imports", tags=["statement imports"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
StoreDep = Annotated[ObjectStore, Depends(get_object_store)]
LLMDep = Annotated[LLMProvider, Depends(get_llm_provider)]


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Statement upload not found.")


def _refused(error: ImportFileError) -> Any:
    if error.code:
        return JSONResponse({"detail": str(error), "code": error.code}, status_code=error.status)
    raise HTTPException(status_code=error.status, detail=str(error)) from None


def _needs_agreement() -> JSONResponse:
    return JSONResponse(
        {"detail": "Agree to the statement upload consent first.", "consent": service.consent_terms()},
        status_code=422,
    )


@router.get("")
def list_imports(session: SessionDep, user: UserDep) -> dict[str, Any]:
    settings = service.import_settings()
    return {
        "imports": [service.import_view(session, row) for row in service.list_imports(session, user)],
        "consent": service.consent_terms(),
        "limits": {"max_bytes": settings.max_bytes, "kinds": list(settings.accepted_kinds)},
        "profiles": [{"id": p.id, "bank": p.bank} for p in csv_rules().profiles],
        "pdf_profiles": [{"id": p.id, "bank": p.bank} for p in pdf_rules().profiles],
        "sms": {"max_messages": settings.sms_max_messages, "max_body_chars": settings.sms_max_body_chars},
    }


@router.post("", status_code=201)
def upload(
    session: SessionDep,
    user: UserDep,
    store: StoreDep,
    llm: LLMDep,
    file: Annotated[UploadFile, File(description="A bank statement as CSV or PDF, up to 10 MB")],
    agree: Annotated[bool, Form(description="The user read the consent wording (GET /imports) and agrees")] = False,
    profile: Annotated[str | None, Form(description="Force a bank layout (GET /imports `profiles`)")] = None,
    password: Annotated[
        str | None, Form(description="A protected PDF's password: used to open it, never stored or logged")
    ] = None,
) -> Any:
    if not agree:
        return _needs_agreement()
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
            password=password or None,
            llm=llm,
        )
    except ImportFileError as error:
        return _refused(error)
    profile_service.take_snapshot(session, user, row.imported_at, "import")
    return service.import_view(session, row, detail=True)


class SmsIn(BaseModel):
    sender: str = Field(
        default="", max_length=40, description="The sender ID, e.g. VM-HDFCBK; optional (the text then names the bank)"
    )
    body: str = Field(min_length=1, max_length=2000)
    received_at: datetime = Field(description="When the phone received it; a time without a zone is read as IST")


class SmsBatchIn(BaseModel):
    messages: list[SmsIn] = Field(min_length=1, max_length=500)
    agree: bool = Field(default=False, description="The user read the consent wording (GET /imports) and agrees")


@router.post("/sms", status_code=201)
def upload_sms(body: SmsBatchIn, session: SessionDep, user: UserDep, store: StoreDep) -> Any:
    if not body.agree:
        return _needs_agreement()
    messages = [
        SmsMessage(m.sender, m.body, m.received_at if m.received_at.tzinfo else m.received_at.replace(tzinfo=IST))
        for m in body.messages
    ]
    try:
        row = service.import_sms(session, store, user, messages=messages, now=utcnow())
    except ImportFileError as error:
        return _refused(error)
    profile_service.take_snapshot(session, user, row.imported_at, "import")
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
    profile_service.purge_snapshots(session, user.id)
    return {"id": str(import_id), "deleted": deleted}
