"""Endpoints used by students to solve a session."""

from fastapi import APIRouter

from app.api.deps import CurrentStudent, DbSession
from app.schemas.solving import (
    AnswerRequest,
    AnswerResult,
    HintOut,
    NextExerciseOut,
    SessionOverviewOut,
)
from app.services import solving as solving_service

router = APIRouter(tags=["solving"])


@router.post("/sessions/{session_id}/next")
def next_exercise(session_id: int, db: DbSession, student: CurrentStudent) -> NextExerciseOut:
    """Serve the next unanswered exercise, or report that the session is done."""
    return solving_service.next_exercise(db, student, session_id)


@router.get("/sessions/{session_id}/overview")
def session_overview(session_id: int, db: DbSession, student: CurrentStudent) -> SessionOverviewOut:
    """List the exercises of the current round, with the answers already given."""
    return solving_service.session_overview(db, student, session_id)


@router.post("/sessions/{session_id}/restart")
def restart_session(session_id: int, db: DbSession, student: CurrentStudent) -> NextExerciseOut:
    """Start the session again from its first exercise; earlier answers stay in the statistics."""
    return solving_service.restart_session(db, student, session_id)


@router.post("/attempts/{attempt_id}/answer")
def submit_answer(
    attempt_id: int, payload: AnswerRequest, db: DbSession, student: CurrentStudent
) -> AnswerResult:
    """Check and store the student's answer."""
    return solving_service.submit_answer(db, student, attempt_id, payload.answer)


@router.post("/attempts/{attempt_id}/hint")
def reveal_hint(attempt_id: int, db: DbSession, student: CurrentStudent) -> HintOut:
    """Reveal the next hint of the current exercise."""
    return solving_service.reveal_hint(db, student, attempt_id)
