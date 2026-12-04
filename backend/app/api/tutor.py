"""Tutor endpoints: conversation history and questions about an attempt."""

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import LLM, AppSettings, CurrentStudent, DbSession
from app.api.sse import SSE_MEDIA_TYPE, sse_response
from app.schemas.tutor import TutorMessageOut, TutorQuestion, TutorReply
from app.services import tutor as tutor_service

router = APIRouter(tags=["tutor"])


@router.get("/attempts/{attempt_id}/tutor")
def list_messages(attempt_id: int, db: DbSession, student: CurrentStudent) -> list[TutorMessageOut]:
    """Return the tutor conversation about an attempt."""
    return tutor_service.list_messages(db, student, attempt_id)


@router.post("/attempts/{attempt_id}/tutor")
def ask_tutor(
    attempt_id: int,
    payload: TutorQuestion,
    db: DbSession,
    student: CurrentStudent,
    settings: AppSettings,
    llm: LLM,
) -> TutorReply:
    """Ask the Socratic tutor a question about the current exercise."""
    return tutor_service.ask_tutor(
        db, llm, settings, student=student, attempt_id=attempt_id, question=payload.question
    )


@router.post(
    "/attempts/{attempt_id}/tutor/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {SSE_MEDIA_TYPE: {}}}},
)
def stream_tutor(
    attempt_id: int,
    payload: TutorQuestion,
    db: DbSession,
    student: CurrentStudent,
    settings: AppSettings,
    llm: LLM,
) -> StreamingResponse:
    """Ask the tutor and receive the reply as server-sent events (TUT-05)."""
    items = tutor_service.start_tutor_stream(
        db, llm, settings, student=student, attempt_id=attempt_id, question=payload.question
    )
    return sse_response(items, final=TutorReply)
