"""Exercise session and exercise endpoints (teacher authoring)."""

from fastapi import APIRouter
from starlette import status

from app.api.deps import CurrentTeacher, CurrentUser, DbSession, Rng
from app.schemas.session import (
    ExerciseOut,
    ExercisePreview,
    ExercisesCreateRequest,
    ExerciseUpdateRequest,
    SessionCreateRequest,
    SessionOut,
    SessionUpdateRequest,
)
from app.schemas.stats import SkillTargetOut, SkillTargetsRequest
from app.services import sessions as session_service
from app.services import skill_targets as skill_target_service
from app.services.exercise_engine import parse_template

router = APIRouter(tags=["sessions"])


@router.post("/classes/{class_id}/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    class_id: int, payload: SessionCreateRequest, db: DbSession, teacher: CurrentTeacher
) -> SessionOut:
    """Create an unpublished session in a class."""
    session = session_service.create_session(db, teacher, class_id, payload)
    return session_service.to_session_out(db, session, teacher)


@router.get("/classes/{class_id}/sessions")
def list_sessions(class_id: int, db: DbSession, user: CurrentUser) -> list[SessionOut]:
    """List sessions: all for the teacher, published ones for students."""
    sessions = session_service.list_sessions(db, user, class_id)
    return [session_service.to_session_out(db, s, user) for s in sessions]


@router.get("/sessions/{session_id}")
def get_session(session_id: int, db: DbSession, user: CurrentUser) -> SessionOut:
    """Return a session visible to the current user."""
    session = session_service.get_visible_session(db, user, session_id)
    return session_service.to_session_out(db, session, user)


@router.patch("/sessions/{session_id}")
def update_session(
    session_id: int, payload: SessionUpdateRequest, db: DbSession, teacher: CurrentTeacher
) -> SessionOut:
    """Edit, publish or unpublish a session."""
    session = session_service.update_session(db, teacher, session_id, payload)
    return session_service.to_session_out(db, session, teacher)


@router.get("/sessions/{session_id}/exercises")
def list_exercises(session_id: int, db: DbSession, teacher: CurrentTeacher) -> list[ExerciseOut]:
    """List the exercises of a session with their full templates."""
    exercises = session_service.list_exercises(db, teacher, session_id)
    return [session_service.to_exercise_out(e) for e in exercises]


@router.post("/sessions/{session_id}/exercises", status_code=status.HTTP_201_CREATED)
def add_exercises(
    session_id: int, payload: ExercisesCreateRequest, db: DbSession, teacher: CurrentTeacher
) -> list[ExerciseOut]:
    """Add one or more templates (manual form or `.json` import), all or nothing."""
    templates = session_service.parse_templates(payload.templates)
    exercises = session_service.add_exercises(db, teacher, session_id, templates)
    return [session_service.to_exercise_out(e) for e in exercises]


@router.put("/exercises/{exercise_id}")
def update_exercise(
    exercise_id: int, payload: ExerciseUpdateRequest, db: DbSession, teacher: CurrentTeacher
) -> ExerciseOut:
    """Replace the template of an exercise; this also validates it."""
    template = parse_template(payload.template)
    exercise = session_service.update_exercise(db, teacher, exercise_id, template)
    return session_service.to_exercise_out(exercise)


@router.post("/exercises/{exercise_id}/approve")
def approve_exercise(exercise_id: int, db: DbSession, teacher: CurrentTeacher) -> ExerciseOut:
    """Make a generated exercise visible to students, unchanged (GEN-04)."""
    exercise = session_service.approve_exercise(db, teacher, exercise_id)
    return session_service.to_exercise_out(exercise)


@router.delete("/exercises/{exercise_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exercise(exercise_id: int, db: DbSession, teacher: CurrentTeacher) -> None:
    """Delete an exercise."""
    session_service.delete_exercise(db, teacher, exercise_id)


@router.get("/exercises/{exercise_id}/preview")
def preview_exercise(
    exercise_id: int, db: DbSession, teacher: CurrentTeacher, rng: Rng
) -> ExercisePreview:
    """Draw a sample instance as a student would see it, with its solution."""
    return session_service.preview_exercise(db, teacher, exercise_id, rng)


@router.get("/sessions/{session_id}/skills")
def list_skill_targets(
    session_id: int, db: DbSession, teacher: CurrentTeacher
) -> list[SkillTargetOut]:
    """List the skills of a session with the attempts needed to validate each one."""
    return skill_target_service.list_skill_targets(db, teacher, session_id)


@router.put("/sessions/{session_id}/skills")
def update_skill_targets(
    session_id: int, payload: SkillTargetsRequest, db: DbSession, teacher: CurrentTeacher
) -> list[SkillTargetOut]:
    """Set the attempts needed to validate some skills of a session."""
    return skill_target_service.update_skill_targets(db, teacher, session_id, payload)
