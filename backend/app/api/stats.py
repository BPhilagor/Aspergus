"""Statistics endpoints: class dashboard, diagnosis, practice plan and student progress."""

from fastapi import APIRouter, Query
from starlette import status

from app.api.deps import LLM, AppSettings, CurrentStudent, CurrentTeacher, DbSession
from app.schemas.diagnosis import DiagnosisOut
from app.schemas.practice import PracticePlanOut
from app.schemas.stats import ClassStats, SessionProgressOut
from app.services import diagnosis as diagnosis_service
from app.services import practice as practice_service
from app.services import progress as progress_service
from app.services import stats as stats_service

router = APIRouter(tags=["stats"])


def _scope(session_id: int | None) -> stats_service.StatsFilter:
    """Statistics scope of a request: one session, or the latest answered one.

    Args:
        session_id: Requested session, or `None` for the default scope.

    Returns:
        The scope to pass to the statistics service.
    """
    return session_id if session_id is not None else stats_service.StatsScope.LATEST


@router.get("/classes/{class_id}/stats")
def class_stats(
    class_id: int,
    db: DbSession,
    teacher: CurrentTeacher,
    session_id: int | None = Query(default=None, description="Restrict to one session"),
) -> ClassStats:
    """Return the class dashboard: per-skill and per-student results, gaps.

    Without `session_id`, the numbers come from the session answered most recently.
    """
    return stats_service.class_stats(db, teacher, class_id, scope=_scope(session_id))


@router.get("/sessions/{session_id}/progress")
def session_progress(session_id: int, db: DbSession, student: CurrentStudent) -> SessionProgressOut:
    """Return the current student's progress in a session and the reviews started from it."""
    return progress_service.session_progress(db, student, session_id)


@router.post("/classes/{class_id}/diagnosis")
def diagnose_class(
    class_id: int,
    db: DbSession,
    teacher: CurrentTeacher,
    settings: AppSettings,
    llm: LLM,
    session_id: int | None = Query(default=None, description="Restrict to one session"),
) -> DiagnosisOut:
    """Ask the diagnosis agent for a short summary of the class gaps (STAT-03).

    Uses the same scope as the dashboard: without `session_id`, the session answered
    most recently (D-67).
    """
    return diagnosis_service.diagnose_class(
        db, llm, settings, teacher=teacher, class_id=class_id, scope=_scope(session_id)
    )


@router.post("/classes/{class_id}/practice-sessions", status_code=status.HTTP_201_CREATED)
def plan_practice_session(
    class_id: int,
    db: DbSession,
    teacher: CurrentTeacher,
    settings: AppSettings,
    llm: LLM,
    session_id: int | None = Query(default=None, description="Plan from one session"),
) -> PracticePlanOut:
    """Plan a practice session from the class results and create it as a draft (STAT-05).

    Uses the dashboard's scope; the teacher then generates the exercises from the plan.
    """
    return practice_service.plan_practice_session(
        db, llm, settings, teacher=teacher, class_id=class_id, scope=_scope(session_id)
    )
