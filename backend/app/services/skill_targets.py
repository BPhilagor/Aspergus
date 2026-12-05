"""Attempts a teacher requires to validate each skill of a session (D-59)."""

import logging

from sqlmodel import Session, select

from app.models.session import SessionSkill
from app.models.user import User
from app.schemas.stats import SkillTargetOut, SkillTargetsRequest
from app.services.exceptions import FieldIssue, InvalidInputError
from app.services.sessions import get_owned_session
from app.services.stats import required_attempts, skill_exercise_counts

logger = logging.getLogger(__name__)

TARGETS_FIELD = "targets"


def list_skill_targets(db: Session, teacher: User, session_id: int) -> list[SkillTargetOut]:
    """List the skills of a session with the attempts needed to validate them.

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        session_id: Session identifier.

    Returns:
        One entry per skill of a validated exercise, sorted by skill tag.
    """
    get_owned_session(db, teacher, session_id)
    counts = skill_exercise_counts(db, session_id)
    required = required_attempts(db, session_id)
    return [
        SkillTargetOut(
            skill=skill,
            exercise_count=count,
            required=required[skill],
            default_required=max(1, count),
        )
        for skill, count in sorted(counts.items())
    ]


def update_skill_targets(
    db: Session, teacher: User, session_id: int, request: SkillTargetsRequest
) -> list[SkillTargetOut]:
    """Set the attempts needed to validate some skills of a session.

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        session_id: Session identifier.
        request: New values; skills left out keep theirs.

    Returns:
        Every skill of the session with its value.

    Raises:
        InvalidInputError: If a skill has no validated exercise in the session.
    """
    get_owned_session(db, teacher, session_id)
    counts = skill_exercise_counts(db, session_id)
    unknown = tuple(
        FieldIssue(loc=(TARGETS_FIELD, index, "skill"), message="Not a skill of this session")
        for index, target in enumerate(request.targets)
        if target.skill not in counts
    )
    if unknown:
        raise InvalidInputError("Unknown skills", details=unknown)
    existing = {
        row.skill: row
        for row in db.exec(select(SessionSkill).where(SessionSkill.session_id == session_id))
    }
    for target in request.targets:
        row = existing.get(target.skill) or SessionSkill(
            session_id=session_id, skill=target.skill, required=target.required
        )
        row.required = target.required
        db.add(row)
    db.commit()
    logger.info("Updated %d skill targets of session id=%s", len(request.targets), session_id)
    return list_skill_targets(db, teacher, session_id)
