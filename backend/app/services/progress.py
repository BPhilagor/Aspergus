"""A student's own progress in one session (STAT-04, UI-08).

The numbers cover the session and the reviews the student started from it, so
practising a gap shows up where the gap was found (REM-03, D-58). The evolution
is given per stage: each round of the session (the first one is the first pass
over every skill) and each review, in the order the student answered them (D-59).
"""

from bisect import bisect_left

from sqlmodel import Session

from app.models.session import Attempt
from app.models.user import User, UserRole
from app.schemas.stats import ProgressStage, SessionProgressOut, StageKind
from app.services.auth import ensure_role
from app.services.rounds import round_floors
from app.services.sessions import (
    course_session_id,
    get_visible_session,
    student_session_status,
)
from app.services.stats import (
    mastery_evolution,
    required_attempts,
    skill_stats,
    student_session_attempts,
)

StageKey = tuple[StageKind, int]
"""A stage before numbering: its kind and the round index or review session id."""


def stage_keys(attempts: list[Attempt], session_id: int, floors: list[int]) -> list[StageKey]:
    """Stage of each attempt: a round of the session, or the review it belongs to.

    Args:
        attempts: Answered attempts of the session and its reviews, oldest first.
        session_id: The class session.
        floors: Start of each round of the session, from `round_floors`.

    Returns:
        One key per attempt, in the same order.
    """
    return [
        (StageKind.ROUND, bisect_left(floors, attempt.id or 0) - 1)
        if attempt.session_id == session_id
        else (StageKind.REVIEW, attempt.session_id)
        for attempt in attempts
    ]


def number_stages(keys: list[StageKey]) -> tuple[list[ProgressStage], list[int]]:
    """Order the stages by their first attempt and number them within their kind.

    Args:
        keys: Stage of each attempt, oldest attempt first.

    Returns:
        The stages in order, and the index of each attempt's stage.
    """
    order = list(dict.fromkeys(keys))
    counters = dict.fromkeys(StageKind, 0)
    stages = []
    for kind, _ in order:
        counters[kind] += 1
        stages.append(ProgressStage(kind=kind, number=counters[kind]))
    position = {key: index for index, key in enumerate(order)}
    return stages, [position[key] for key in keys]


def session_progress(db: Session, student: User, session_id: int) -> SessionProgressOut:
    """Return the student's mastery per skill in a session, and its evolution per stage.

    Args:
        db: Database session.
        student: Current user; must be a student who can see the session.
        session_id: Session identifier.

    Returns:
        Status, per-skill results, the stages and the mastery series of each skill.

    Raises:
        NotFoundError: If the session is not visible to the student.
    """
    ensure_role(student, UserRole.STUDENT)
    get_visible_session(db, student, session_id)
    if student.id is None:
        raise ValueError("Student must be persisted")
    attempts = student_session_attempts(db, student.id, session_id)
    requirements = required_attempts(db, course_session_id(db, session_id))
    keys = stage_keys(attempts, session_id, round_floors(db, student.id, session_id))
    stages, indices = number_stages(keys)
    return SessionProgressOut(
        session_id=session_id,
        status=student_session_status(db, student.id, session_id),
        answered=len(attempts),
        skills=skill_stats(attempts, requirements),
        stages=stages,
        evolution=mastery_evolution(
            list(zip(indices, attempts, strict=True)), len(stages), requirements
        ),
    )
