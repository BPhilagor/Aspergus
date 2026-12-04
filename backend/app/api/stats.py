"""Statistics endpoints: class dashboard and the student's own mastery."""

from fastapi import APIRouter

from app.api.deps import LLM, AppSettings, CurrentStudent, CurrentTeacher, DbSession
from app.schemas.diagnosis import DiagnosisOut
from app.schemas.stats import ClassStats, StudentStats
from app.services import diagnosis as diagnosis_service
from app.services import stats as stats_service

router = APIRouter(tags=["stats"])


@router.get("/classes/{class_id}/stats")
def class_stats(class_id: int, db: DbSession, teacher: CurrentTeacher) -> ClassStats:
    """Return the class dashboard: per-skill and per-student results, gaps."""
    return stats_service.class_stats(db, teacher, class_id)


@router.get("/classes/{class_id}/stats/me")
def my_stats(class_id: int, db: DbSession, student: CurrentStudent) -> StudentStats:
    """Return the current student's mastery per skill in the class."""
    return stats_service.my_stats(db, student, class_id)


@router.post("/classes/{class_id}/diagnosis")
def diagnose_class(
    class_id: int, db: DbSession, teacher: CurrentTeacher, settings: AppSettings, llm: LLM
) -> DiagnosisOut:
    """Ask the diagnosis agent for a short summary of the class gaps (STAT-03)."""
    return diagnosis_service.diagnose_class(db, llm, settings, teacher=teacher, class_id=class_id)
