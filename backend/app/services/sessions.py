"""Exercise sessions and their exercises (SES-01..03, SES-05)."""

import logging
import random
from dataclasses import dataclass

from sqlmodel import Session, col, func, select

from app.models.remediation import Remediation
from app.models.session import Attempt, Exercise, ExerciseOrigin, ExerciseSession
from app.models.translation import TranslationKind
from app.models.user import Language, User, UserRole
from app.schemas.exercise import ExerciseTemplate
from app.schemas.session import (
    ExerciseOut,
    ExercisePreview,
    SessionCreateRequest,
    SessionOut,
    SessionUpdateRequest,
)
from app.schemas.stats import SessionStatus
from app.services.classes import get_class_for_user, get_owned_class
from app.services.exceptions import (
    FieldIssue,
    InvalidInputError,
    NotFoundError,
)
from app.services.exercise_engine import (
    TemplateError,
    dump_template,
    expected_answer,
    instantiate,
    load_template,
    parse_template,
    to_public,
)
from app.services.rounds import (
    all_round_scores,
    best_correct,
    round_floors,
    round_number,
)
from app.services.stats import (
    required_attempts,
    session_status,
    skill_stats,
    student_session_attempts,
)
from app.services.translation_store import needs_translation, stored_texts

logger = logging.getLogger(__name__)

TEMPLATES_FIELD = "templates"


def create_session(
    db: Session, teacher: User, class_id: int, request: SessionCreateRequest
) -> ExerciseSession:
    """Create an unpublished session in a class owned by the teacher.

    Args:
        db: Database session.
        teacher: Current user; must own the class.
        class_id: Target class.
        request: Session data.

    Returns:
        The persisted session.
    """
    get_owned_class(db, teacher, class_id)
    session = ExerciseSession(class_id=class_id, **request.model_dump())
    db.add(session)
    db.commit()
    db.refresh(session)
    logger.info("Created session id=%s class_id=%s", session.id, class_id)
    return session


def get_owned_session(db: Session, teacher: User, session_id: int) -> ExerciseSession:
    """Return a session only if the user teaches its class.

    Args:
        db: Database session.
        teacher: Current user.
        session_id: Requested session.

    Returns:
        The session.

    Raises:
        NotFoundError: If it does not exist or belongs to another teacher.
    """
    session = db.get(ExerciseSession, session_id)
    if session is None:
        raise NotFoundError("Session not found")
    get_owned_class(db, teacher, session.class_id)
    return session


def get_visible_session(db: Session, user: User, session_id: int) -> ExerciseSession:
    """Return a session visible to the user: owned, or published in a joined class.

    A remediation session is visible only to its student (and the teacher).

    Args:
        db: Database session.
        user: Current user.
        session_id: Requested session.

    Returns:
        The session.

    Raises:
        NotFoundError: If the session is not visible to the user.
    """
    session = db.get(ExerciseSession, session_id)
    if session is None:
        raise NotFoundError("Session not found")
    get_class_for_user(db, user, session.class_id)
    if user.role == UserRole.STUDENT and not session.published:
        raise NotFoundError("Session not found")
    review = db.exec(select(Remediation).where(Remediation.session_id == session_id)).first()
    if review is not None and user.role == UserRole.STUDENT and review.student_id != user.id:
        raise NotFoundError("Session not found")
    return session


def list_sessions(db: Session, user: User, class_id: int) -> list[ExerciseSession]:
    """List the sessions of a class: all for its teacher, playable ones for students.

    Students see published sessions with at least one validated exercise (a
    teacher may delete exercises after publishing).

    Personal remediation sessions are listed separately (`services/remediation.py`).

    Args:
        db: Database session.
        user: Current user; must own or belong to the class.
        class_id: Class identifier.

    Returns:
        The sessions, newest first.
    """
    get_class_for_user(db, user, class_id)
    statement = select(ExerciseSession).where(
        ExerciseSession.class_id == class_id,
        col(ExerciseSession.id).not_in(select(Remediation.session_id)),
    )
    if user.role == UserRole.STUDENT:
        playable = select(Exercise.session_id).where(col(Exercise.validated).is_(True))
        statement = statement.where(
            col(ExerciseSession.published).is_(True), col(ExerciseSession.id).in_(playable)
        )
    return list(db.exec(statement.order_by(col(ExerciseSession.id).desc())).all())


def update_session(
    db: Session, teacher: User, session_id: int, request: SessionUpdateRequest
) -> ExerciseSession:
    """Edit, publish or unpublish a session (SES-01).

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        session_id: Session to update.
        request: Fields to change.

    Returns:
        The updated session.

    Raises:
        InvalidInputError: When publishing a session without validated exercises.
    """
    session = get_owned_session(db, teacher, session_id)
    changes = request.model_dump(exclude_unset=True, exclude_none=True)
    if changes.get("published") and count_exercises(db, session_id, validated_only=True) == 0:
        raise InvalidInputError("A session needs at least one validated exercise to be published")
    for field, value in changes.items():
        setattr(session, field, value)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def count_exercises(db: Session, session_id: int, *, validated_only: bool = False) -> int:
    """Count the exercises of a session.

    Args:
        db: Database session.
        session_id: Session identifier.
        validated_only: Count only exercises visible to students.

    Returns:
        The number of exercises.
    """
    statement = select(func.count()).select_from(Exercise).where(Exercise.session_id == session_id)
    if validated_only:
        statement = statement.where(col(Exercise.validated).is_(True))
    return db.exec(statement).one()


def to_session_out(db: Session, session: ExerciseSession, viewer: User) -> SessionOut:
    """Build the public view of a session with its exercise count.

    Args:
        db: Database session.
        session: Session to expose.
        viewer: Current user; students only count validated exercises and also
            get their own progress and status. A review session names its source.

    Returns:
        The response schema.
    """
    if session.id is None:
        raise ValueError("Session must be persisted")
    out = SessionOut.model_validate(session)
    is_student = viewer.role == UserRole.STUDENT
    out.exercise_count = count_exercises(db, session.id, validated_only=is_student)
    out.review_of = db.exec(
        select(Remediation.source_session_id).where(Remediation.session_id == session.id)
    ).first()
    if is_student:
        if viewer.id is None:
            raise ValueError("Viewer must be persisted")
        summary = _student_round_summary(db, viewer.id, session.id, out.exercise_count)
        out.answered = summary.answered
        out.round_number = summary.round_number
        out.best_correct = summary.best_correct
        out.status = _status(db, viewer.id, session.id, summary.finished)
    if needs_translation(viewer, session.language):
        return _localized_session(db, out, viewer.language)
    return out


def session_texts(title: str, description: str | None) -> list[str]:
    """Texts of a session a student reads, in the order they are translated (D-66).

    Args:
        title: Session title.
        description: Session description, if any.

    Returns:
        The title, then the description when there is one.
    """
    return [title, description] if description else [title]


def _localized_session(db: Session, out: SessionOut, language: Language) -> SessionOut:
    """Show a session's title and description in the student's language, when stored."""
    texts = stored_texts(
        db, TranslationKind.SESSION, session_texts(out.title, out.description), language
    )
    if texts is None:
        return out
    title, *description = texts
    return out.model_copy(
        update={"title": title, "description": description[0] if description else None}
    )


@dataclass(frozen=True)
class _RoundSummary:
    """Progress of a student in the rounds of a session."""

    answered: int
    """Exercises answered in the current round."""
    round_number: int
    """Current round, starting at 1."""
    best_correct: int
    """Best number of correct answers across all rounds."""
    finished: bool
    """Whether at least one round has every exercise answered."""


def _student_round_summary(
    db: Session, student_id: int, session_id: int, exercise_count: int
) -> _RoundSummary:
    """Summarize the rounds of a student in a session.

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier.
        exercise_count: Exercises a round contains.

    Returns:
        The summary.
    """
    attempts = list(
        db.exec(
            select(Attempt).where(
                Attempt.student_id == student_id, Attempt.session_id == session_id
            )
        ).all()
    )
    floors = round_floors(db, student_id, session_id)
    answered_now = sum(
        1 for a in attempts if a.id is not None and a.id > floors[-1] and a.answered_at is not None
    )
    scores = all_round_scores(attempts, floors)
    return _RoundSummary(
        answered=answered_now,
        round_number=round_number(floors),
        best_correct=best_correct(scores),
        finished=exercise_count > 0 and any(s.answered >= exercise_count for s in scores),
    )


def _status(db: Session, student_id: int, session_id: int, round_finished: bool) -> SessionStatus:
    """Classify a session for a student from their rounds and mastery (D-58).

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier.
        round_finished: Whether the student finished at least one round.

    Returns:
        The status.
    """
    attempts = student_session_attempts(db, student_id, session_id)
    skills = skill_stats(attempts, required_attempts(db, course_session_id(db, session_id)))
    return session_status(round_finished, skills)


def course_session_id(db: Session, session_id: int) -> int:
    """Class session a session belongs to: itself, or the source of a review.

    A review session has no documents or skill targets of its own: it uses those
    of the class session it was started from (REM-01, D-58).

    Args:
        db: Database session.
        session_id: Session being played.

    Returns:
        The class session.
    """
    source = db.exec(
        select(Remediation.source_session_id).where(Remediation.session_id == session_id)
    ).first()
    return session_id if source is None else source


def student_session_status(db: Session, student_id: int, session_id: int) -> SessionStatus:
    """Status of a session for a student: not done, to review or done (D-58).

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier (authorization is the caller's job).

    Returns:
        The status.
    """
    count = count_exercises(db, session_id, validated_only=True)
    summary = _student_round_summary(db, student_id, session_id, count)
    return _status(db, student_id, session_id, summary.finished)


def parse_templates(raw_templates: list[object]) -> list[ExerciseTemplate]:
    """Validate a list of raw templates, all or nothing (FMT-07, SES-03).

    Args:
        raw_templates: Decoded JSON templates.

    Returns:
        The validated templates, in the same order.

    Raises:
        TemplateError: With every problem, located by template index.
    """
    templates: list[ExerciseTemplate] = []
    issues: list[FieldIssue] = []
    for index, raw in enumerate(raw_templates):
        try:
            templates.append(parse_template(raw))
        except TemplateError as error:
            located = error.details or (FieldIssue(loc=(), message=error.message),)
            issues.extend(
                FieldIssue(loc=(TEMPLATES_FIELD, index, *issue.loc), message=issue.message)
                for issue in located
            )
    if issues:
        raise TemplateError("Invalid exercise templates", details=tuple(issues))
    return templates


def _next_position(db: Session, session_id: int) -> int:
    """Return the position after the last exercise of a session.

    Args:
        db: Database session.
        session_id: Session identifier.

    Returns:
        The next free position, starting at 0.
    """
    statement = select(func.max(Exercise.position)).where(Exercise.session_id == session_id)
    last = db.exec(statement).one()
    return 0 if last is None else last + 1


def add_exercises(
    db: Session,
    teacher: User,
    session_id: int,
    templates: list[ExerciseTemplate],
    *,
    origin: ExerciseOrigin = ExerciseOrigin.TEACHER,
    generation_id: int | None = None,
) -> list[Exercise]:
    """Append validated templates to a session, in one transaction.

    Teacher-written exercises are validated immediately; LLM-generated ones
    wait for the teacher's review (GEN-04).

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        session_id: Target session.
        templates: Templates already checked by `parse_templates`.
        origin: Who wrote the templates.
        generation_id: Generator run the templates come from, if any.

    Returns:
        The created exercises.
    """
    get_owned_session(db, teacher, session_id)
    start = _next_position(db, session_id)
    exercises = [
        Exercise(
            session_id=session_id,
            position=start + offset,
            template=dump_template(template),
            skill=template.skill,
            origin=origin,
            validated=origin == ExerciseOrigin.TEACHER,
            generation_id=generation_id,
        )
        for offset, template in enumerate(templates)
    ]
    db.add_all(exercises)
    db.commit()
    for exercise in exercises:
        db.refresh(exercise)
    logger.info("Added %d exercises to session id=%s", len(exercises), session_id)
    return exercises


def list_exercises(db: Session, teacher: User, session_id: int) -> list[Exercise]:
    """List the exercises of a session owned by the teacher, in order.

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        session_id: Session identifier.

    Returns:
        The exercises sorted by position.
    """
    get_owned_session(db, teacher, session_id)
    statement = (
        select(Exercise).where(Exercise.session_id == session_id).order_by(col(Exercise.position))
    )
    return list(db.exec(statement).all())


def get_owned_exercise(db: Session, teacher: User, exercise_id: int) -> Exercise:
    """Return an exercise only if the user owns its session.

    Args:
        db: Database session.
        teacher: Current user.
        exercise_id: Requested exercise.

    Returns:
        The exercise.

    Raises:
        NotFoundError: If it does not exist or belongs to another teacher.
    """
    exercise = db.get(Exercise, exercise_id)
    if exercise is None:
        raise NotFoundError("Exercise not found")
    get_owned_session(db, teacher, exercise.session_id)
    return exercise


def update_exercise(
    db: Session, teacher: User, exercise_id: int, template: ExerciseTemplate
) -> Exercise:
    """Replace the template of an exercise. Editing also validates it.

    Unanswered attempts are dropped: they were drawn from the old template,
    so students get a fresh instance of the new one on their next request.

    Args:
        db: Database session.
        teacher: Current user; must own the exercise.
        exercise_id: Exercise to edit.
        template: New validated template.

    Returns:
        The updated exercise.
    """
    exercise = get_owned_exercise(db, teacher, exercise_id)
    exercise.template = dump_template(template)
    exercise.skill = template.skill
    exercise.validated = True
    db.add(exercise)
    pending = select(Attempt).where(
        Attempt.exercise_id == exercise_id, col(Attempt.answered_at).is_(None)
    )
    for attempt in db.exec(pending).all():
        db.delete(attempt)
    db.commit()
    db.refresh(exercise)
    return exercise


def approve_exercise(db: Session, teacher: User, exercise_id: int) -> Exercise:
    """Make a generated exercise visible to students, unchanged (GEN-04).

    Args:
        db: Database session.
        teacher: Current user; must own the exercise.
        exercise_id: Exercise to approve.

    Returns:
        The approved exercise.
    """
    exercise = get_owned_exercise(db, teacher, exercise_id)
    exercise.validated = True
    db.add(exercise)
    db.commit()
    db.refresh(exercise)
    return exercise


def delete_exercise(db: Session, teacher: User, exercise_id: int) -> None:
    """Delete an exercise and its attempts.

    Args:
        db: Database session.
        teacher: Current user; must own the exercise.
        exercise_id: Exercise to delete.
    """
    db.delete(get_owned_exercise(db, teacher, exercise_id))
    db.commit()


def to_exercise_out(exercise: Exercise) -> ExerciseOut:
    """Build the teacher's view of an exercise.

    Args:
        exercise: Stored exercise.

    Returns:
        The response schema with the parsed template.
    """
    if exercise.id is None:
        raise ValueError("Exercise must be persisted")
    return ExerciseOut(
        id=exercise.id,
        session_id=exercise.session_id,
        position=exercise.position,
        origin=exercise.origin,
        validated=exercise.validated,
        template=load_template(exercise.template),
    )


def preview_exercise(
    db: Session, teacher: User, exercise_id: int, rng: random.Random
) -> ExercisePreview:
    """Draw a sample instance, as a student would see it, plus its solution (SES-05).

    Args:
        db: Database session.
        teacher: Current user; must own the exercise.
        exercise_id: Exercise to preview.
        rng: Random generator, injected for tests.

    Returns:
        The student view, hints, explanation and expected answer.
    """
    exercise = get_owned_exercise(db, teacher, exercise_id)
    instance = instantiate(load_template(exercise.template), rng)
    return ExercisePreview(
        exercise=to_public(instance),
        hints=instance.hints,
        explanation=instance.explanation,
        expected=expected_answer(instance),
    )
