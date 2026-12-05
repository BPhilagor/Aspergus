"""Global assistant endpoints: conversation, new conversation and streamed messages."""

from typing import Final

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from starlette import status

from app.api.deps import LLM, AppSettings, CurrentUser, DbSession
from app.api.sse import SSE_MEDIA_TYPE, StreamEvent, sse_response
from app.schemas.assistant import (
    AssistantActions,
    AssistantMessageOut,
    AssistantReply,
    AssistantRequest,
    AssistantStatus,
)
from app.services import assistant as assistant_service

router = APIRouter(prefix="/assistant", tags=["assistant"])

EVENT_KINDS: Final[dict[type[BaseModel], StreamEvent]] = {
    AssistantStatus: StreamEvent.STATUS,
    AssistantActions: StreamEvent.ACTIONS,
}


@router.get("/messages")
def list_messages(db: DbSession, user: CurrentUser) -> list[AssistantMessageOut]:
    """Return the current conversation with the assistant."""
    return assistant_service.list_messages(db, user)


@router.post("/conversations", status_code=status.HTTP_204_NO_CONTENT)
def new_conversation(db: DbSession, user: CurrentUser) -> None:
    """Start a new, empty conversation."""
    assistant_service.new_conversation(db, user)


@router.post(
    "/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {SSE_MEDIA_TYPE: {}}}},
)
def stream_message(
    payload: AssistantRequest,
    db: DbSession,
    user: CurrentUser,
    settings: AppSettings,
    llm: LLM,
) -> StreamingResponse:
    """Send a message; receive tool statuses, actions, reply deltas and the reply (AST-01)."""
    items = assistant_service.start_assistant_stream(db, llm, settings, user=user, request=payload)
    return sse_response(items, final=AssistantReply, kinds=EVENT_KINDS)
