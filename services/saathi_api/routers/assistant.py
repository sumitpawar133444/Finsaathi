"""Saathi chat: conversations about any money worry (M9, docs/V1_TO_V2_PARITY.md §7).

Requests count against the per-user API limit (config/rules/rate_limits.yaml) like every signed-in route.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, SerializerFunctionWrapHandler, field_validator, model_serializer
from sqlalchemy.orm import Session

from core.assistant import service
from core.assistant.service import MAX_TEXT, TITLE_MAX, AssistantError
from db.models import User
from integrations.llm.provider import LLMProvider, get_llm_provider
from saathi_api.auth import current_user
from saathi_api.deps import get_session

router = APIRouter(prefix="/assistant", tags=["assistant"])

SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]
LLMDep = Annotated[LLMProvider, Depends(get_llm_provider)]

Route = Literal[
    "sos",
    "scam_sos",
    "money_owed",
    "appeal_new",
    "hospitals",
    "consents",
    "alerts",
    "readiness",
    "help",
    "goals",
    "afford",
    "loans",
    "insights",
    "net_worth",
    "credit",
    "what_if",
    "subscriptions",
    "plan",
]


def _not_blank(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("must not be blank")
    return stripped


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT, description="Any money worry, in any words")
    conversation_id: uuid.UUID | None = Field(default=None, description="Continue this conversation; omit to start")

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        return _not_blank(value)


class TitleIn(BaseModel):
    title: str = Field(min_length=1, max_length=TITLE_MAX)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        return _not_blank(value)


class FactOut(BaseModel):
    key: str
    label: str
    value: Any
    source: str
    source_ref: str
    observed_at: str


class ActionOut(BaseModel):
    kind: Literal["open", "reply"]
    label: str
    route: Route | None = None
    params: dict[str, Any] | None = None
    reply: str | None = None


class CardOut(BaseModel):
    type: Literal[
        "readiness",
        "cashflow",
        "goal_draft",
        "afford",
        "loan_compare",
        "insights",
        "net_worth",
        "credit",
        "what_if",
        "subscriptions",
        "scenario",
    ]
    data: dict[str, Any]


class MessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user", "saathi"]
    text: str
    intent: str | None
    created_at: datetime
    facts: list[FactOut]
    actions: list[ActionOut]
    card: CardOut | None
    disclosure: dict[str, str] | None = Field(
        default=None, description="Only on investment answers and modelled scenarios: not advice (en, hi, mr)"
    )

    @model_serializer(mode="wrap")
    def _without_empty_disclosure(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data: dict[str, Any] = handler(self)
        if data.get("disclosure") is None:
            data.pop("disclosure", None)
        return data


class ConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    intent: str
    created_at: datetime
    updated_at: datetime
    last_message: str | None = Field(description="The text of the latest message")


class ConversationOut(ConversationSummary):
    messages: list[MessageOut]


class TurnOut(BaseModel):
    conversation: ConversationSummary
    user: MessageOut
    reply: MessageOut


def _error(error: AssistantError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=str(error))


@router.post("/messages", status_code=201)
def post_message(body: MessageIn, session: SessionDep, user: UserDep, llm: LLMDep) -> TurnOut:
    try:
        conversation, mine, reply = service.handle_message(
            session, user, body.text, body.conversation_id, user.language, llm=llm
        )
    except AssistantError as error:
        raise _error(error) from None
    return TurnOut(
        conversation=ConversationSummary.model_validate(service.summary_view(session, conversation)),
        user=MessageOut.model_validate(service.message_view(mine)),
        reply=MessageOut.model_validate(service.message_view(reply)),
    )


@router.get("/conversations")
def list_conversations(session: SessionDep, user: UserDep) -> list[ConversationSummary]:
    """Newest first."""
    return [
        ConversationSummary.model_validate(service.summary_view(session, conversation))
        for conversation in service.list_conversations(session, user)
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: uuid.UUID, session: SessionDep, user: UserDep) -> ConversationOut:
    try:
        conversation = service.get_conversation(session, user, conversation_id)
    except AssistantError as error:
        raise _error(error) from None
    return ConversationOut(
        **service.summary_view(session, conversation),
        messages=[
            MessageOut.model_validate(service.message_view(m)) for m in service.messages_of(session, conversation)
        ],
    )


@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: uuid.UUID, body: TitleIn, session: SessionDep, user: UserDep
) -> ConversationSummary:
    try:
        conversation = service.rename(session, user, conversation_id, body.title)
    except AssistantError as error:
        raise _error(error) from None
    return ConversationSummary.model_validate(service.summary_view(session, conversation))


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: uuid.UUID, session: SessionDep, user: UserDep) -> Response:
    try:
        service.delete(session, user, conversation_id)
    except AssistantError as error:
        raise _error(error) from None
    return Response(status_code=204)
