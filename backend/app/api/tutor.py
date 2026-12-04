"""Tutor endpoints: conversation history and questions about an attempt."""

from fastapi import APIRouter

from app.api.deps import LLM, AppSettings, CurrentStudent, DbSession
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
