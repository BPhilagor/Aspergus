"""Statistics endpoints: class dashboard and the student's own mastery."""

from fastapi import APIRouter, Query

from app.api.deps import LLM, AppSettings, CurrentStudent, CurrentTeacher, DbSession
from app.schemas.diagnosis import DiagnosisOut
from app.schemas.stats import ClassStats, MyStatsOut
from app.services import diagnosis as diagnosis_service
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


@router.get("/classes/{class_id}/stats/me")
def my_stats(
    class_id: int,
    db: DbSession,
    student: CurrentStudent,
    session_id: int | None = Query(default=None, description="Restrict to one session"),
) -> MyStatsOut:
    """Return the current student's mastery per skill in the class.

    Without `session_id`, the numbers come from the session they answered last.
    """
    return stats_service.my_stats(db, student, class_id, scope=_scope(session_id))


@router.post("/classes/{class_id}/diagnosis")
def diagnose_class(
    class_id: int, db: DbSession, teacher: CurrentTeacher, settings: AppSettings, llm: LLM
) -> DiagnosisOut:
    """Ask the diagnosis agent for a short summary of the class gaps (STAT-03)."""
    return diagnosis_service.diagnose_class(db, llm, settings, teacher=teacher, class_id=class_id)
