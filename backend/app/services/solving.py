"""Students solving session exercises (SOLVE-01..04).

Each served exercise is an `Attempt` holding a random seed. The instance is
rebuilt from that seed whenever needed, so values and option order never
change between serving, hints and checking.
"""

import logging
import random
import secrets
from collections.abc import Callable
from typing import Final

from sqlmodel import Session, col, select

from app.core.clock import Clock, utc_now
from app.models.session import Attempt, Exercise
from app.models.user import User
from app.schemas.exercise import ExerciseInstance
from app.schemas.solving import (
    AnswerResult,
    ExerciseStatus,
    HintOut,
    NextExerciseOut,
    SessionOverviewOut,
)
from app.services.exceptions import ConflictError, NotFoundError
from app.services.exercise_engine import (
    answer_label,
    check_answer,
    expected_answer,
    instantiate,
    load_template,
    to_public,
)
from app.services.rounds import round_floors, round_number, round_scores, start_round
from app.services.sessions import get_visible_session
from app.services.translation_store import TemplateLocalizer, keep_original, template_localizer

logger = logging.getLogger(__name__)

SEED_BITS: Final[int] = 32

SeedSource = Callable[[], int]


def random_seed() -> int:
    """Draw a seed for a new instance.

    Returns:
        A random non-negative integer.
    """
    return secrets.randbits(SEED_BITS)


def rebuild_instance(
    attempt: Attempt, exercise: Exercise, localize: TemplateLocalizer = keep_original
) -> ExerciseInstance:
    """Recreate the exact instance served for an attempt.

    Args:
        attempt: Attempt holding the seed.
        exercise: Exercise of the attempt.
        localize: Shows the template in the reader's language (D-66); only texts
            change, so values and solution stay the same.

    Returns:
        The same instance as when it was served.
    """
    template = localize(load_template(exercise.template))
    return instantiate(template, random.Random(attempt.seed))  # noqa: S311


def student_exercises(db: Session, session_id: int) -> list[Exercise]:
    """List the exercises students can see in a session, in order.

    Args:
        db: Database session.
        session_id: Session identifier.

    Returns:
        Validated exercises sorted by position.
    """
    statement = (
        select(Exercise)
        .where(Exercise.session_id == session_id, col(Exercise.validated).is_(True))
        .order_by(col(Exercise.position))
    )
    return list(db.exec(statement).all())


def _session_attempts(db: Session, student_id: int, session_id: int) -> list[Attempt]:
    """List a student's attempts in a session.

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Session identifier.

    Returns:
        The attempts, oldest first.
    """
    statement = (
        select(Attempt)
        .where(Attempt.student_id == student_id, Attempt.session_id == session_id)
        .order_by(col(Attempt.id))
    )
    return list(db.exec(statement).all())


def next_exercise(
    db: Session,
    student: User,
    session_id: int,
    seed_source: SeedSource = random_seed,
    clock: Clock = utc_now,
) -> NextExerciseOut:
    """Serve the first exercise not answered in the current round, resuming a pending one.

    Args:
        db: Database session.
        student: Current user; must see the published session.
        session_id: Session identifier.
        seed_source: Source of instance seeds, injected for tests.
        clock: Time source, injected for tests.

    Returns:
        Progress, and the next exercise unless the session is done.
    """
    get_visible_session(db, student, session_id)
    if student.id is None:
        raise ValueError("Student must be persisted")
    exercises = student_exercises(db, session_id)
    every_attempt = _session_attempts(db, student.id, session_id)
    floors = round_floors(db, student.id, session_id)
    attempts = [a for a in every_attempt if a.id is not None and a.id > floors[-1]]
    answered = {a.exercise_id: a for a in attempts if a.answered_at is not None}
    progress = NextExerciseOut(
        done=False,
        total=len(exercises),
        answered=len(answered),
        correct=sum(bool(a.correct) for a in answered.values()),
        previous_rounds=round_scores(every_attempt, floors),
    )
    pending = next((e for e in exercises if e.id not in answered), None)
    if pending is None:
        return progress.model_copy(update={"done": True})
    attempt = next(
        (a for a in attempts if a.exercise_id == pending.id and a.answered_at is None), None
    ) or _serve_once(db, student.id, pending, seed_source(), clock, floor=floors[-1])
    instance = rebuild_instance(attempt, pending, template_localizer(db, student))
    return progress.model_copy(
        update={
            "attempt_id": attempt.id,
            "position": exercises.index(pending),
            "hints_used": attempt.hints_used,
            "revealed_hints": instance.hints[: attempt.hints_used],
            "exercise": to_public(instance),
        }
    )


def restart_session(
    db: Session,
    student: User,
    session_id: int,
    seed_source: SeedSource = random_seed,
    clock: Clock = utc_now,
) -> NextExerciseOut:
    """Start a new round of a session, whatever the previous score (SOLVE-07).

    Args:
        db: Database session.
        student: Current user; must see the published session.
        session_id: Session identifier.
        seed_source: Source of instance seeds, injected for tests.
        clock: Time source, injected for tests.

    Returns:
        The first exercise of the new round, with the scores of earlier rounds.
    """
    get_visible_session(db, student, session_id)
    if student.id is None:
        raise ValueError("Student must be persisted")
    start_round(db, student.id, session_id)
    return next_exercise(db, student, session_id, seed_source, clock)


def _answers_by_exercise(attempts: list[Attempt]) -> dict[int, Attempt]:
    """Keep one attempt per exercise, preferring the one that was answered.

    Args:
        attempts: Attempts of the current round, oldest first.

    Returns:
        Attempts by exercise identifier.
    """
    kept: dict[int, Attempt] = {}
    for attempt in attempts:
        existing = kept.get(attempt.exercise_id)
        if existing is None or existing.answered_at is None:
            kept[attempt.exercise_id] = attempt
    return kept


def _status_of(
    position: int, exercise: Exercise, attempt: Attempt | None, localize: TemplateLocalizer
) -> ExerciseStatus:
    """Status of one exercise of the round, with its correction once answered.

    Args:
        position: Order of the exercise in the session, starting at 0.
        exercise: The exercise.
        attempt: The student's attempt in the current round, if any.
        localize: Shows the template in the student's language.

    Returns:
        The status; unanswered exercises expose no solution.
    """
    if attempt is None:
        return ExerciseStatus(position=position, answered=False)
    if attempt.answered_at is None:
        return ExerciseStatus(
            position=position,
            answered=False,
            attempt_id=attempt.id,
            hints_used=attempt.hints_used,
        )
    instance = rebuild_instance(attempt, exercise, localize)
    return ExerciseStatus(
        position=position,
        answered=True,
        correct=bool(attempt.correct),
        attempt_id=attempt.id,
        prompt=instance.prompt,
        answer=answer_label(instance.template, attempt.answer or ""),
        expected=expected_answer(instance),
        explanation=instance.explanation,
        hints_used=attempt.hints_used,
    )


def session_overview(db: Session, student: User, session_id: int) -> SessionOverviewOut:
    """List every exercise of the current round with what the student answered (SOLVE-05).

    Answered exercises carry their prompt, the student's answer, the expected
    answer and the explanation, so they can be re-read without being solved again.

    Args:
        db: Database session.
        student: Current user; must see the published session.
        session_id: Session identifier.

    Returns:
        Progress of the round, the statuses in exercise order and the earlier rounds.
    """
    get_visible_session(db, student, session_id)
    if student.id is None:
        raise ValueError("Student must be persisted")
    exercises = student_exercises(db, session_id)
    every_attempt = _session_attempts(db, student.id, session_id)
    floors = round_floors(db, student.id, session_id)
    current = [a for a in every_attempt if a.id is not None and a.id > floors[-1]]
    by_exercise = _answers_by_exercise(current)
    localize = template_localizer(db, student)
    items = [
        _status_of(position, exercise, by_exercise.get(exercise.id), localize)
        for position, exercise in enumerate(exercises)
        if exercise.id is not None
    ]
    return SessionOverviewOut(
        total=len(exercises),
        answered=sum(1 for item in items if item.answered),
        correct=sum(1 for item in items if item.correct),
        round_number=round_number(floors),
        previous_rounds=round_scores(every_attempt, floors),
        items=items,
    )


def _serve_once(
    db: Session, student_id: int, exercise: Exercise, seed: int, clock: Clock, *, floor: int
) -> Attempt:
    """Serve an exercise, keeping a single pending attempt if two requests raced.

    The player may ask for the next exercise twice at once (for example a double
    render); both requests then create an attempt. The oldest one is kept.

    Args:
        db: Database session.
        student_id: Student identifier.
        exercise: Served exercise.
        seed: Seed of the instance.
        clock: Time source.
        floor: Attempt id after which the current round starts.

    Returns:
        The pending attempt to use.
    """
    served = _serve(db, student_id, exercise, seed, clock)
    statement = (
        select(Attempt)
        .where(
            Attempt.student_id == student_id,
            Attempt.exercise_id == exercise.id,
            col(Attempt.answered_at).is_(None),
            col(Attempt.id) > floor,
            col(Attempt.id) <= served.id,
        )
        .order_by(col(Attempt.id))
    )
    kept, *duplicates = db.exec(statement).all()
    for duplicate in duplicates:
        db.delete(duplicate)
    db.commit()
    return kept


def _serve(db: Session, student_id: int, exercise: Exercise, seed: int, clock: Clock) -> Attempt:
    """Create the attempt row for a newly served exercise.

    Args:
        db: Database session.
        student_id: Student identifier.
        exercise: Served exercise.
        seed: Seed of the instance.
        clock: Time source.

    Returns:
        The persisted attempt.
    """
    if exercise.id is None:
        raise ValueError("Exercise must be persisted")
    template = load_template(exercise.template)
    instance = instantiate(template, random.Random(seed))  # noqa: S311
    attempt = Attempt(
        student_id=student_id,
        exercise_id=exercise.id,
        session_id=exercise.session_id,
        skill=template.skill,
        seed=seed,
        values=instance.values,
        served_at=clock(),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


def get_own_attempt(db: Session, student: User, attempt_id: int) -> tuple[Attempt, Exercise]:
    """Load an attempt of the student, in a session still visible to them.

    Args:
        db: Database session.
        student: Current user.
        attempt_id: Attempt identifier.

    Returns:
        The attempt and its exercise.

    Raises:
        NotFoundError: If the attempt belongs to someone else or is no longer visible.
    """
    attempt = db.get(Attempt, attempt_id)
    if attempt is None or attempt.student_id != student.id:
        raise NotFoundError("Attempt not found")
    get_visible_session(db, student, attempt.session_id)
    exercise = db.get(Exercise, attempt.exercise_id)
    if exercise is None:
        raise NotFoundError("Attempt not found")
    return attempt, exercise


def _own_pending_attempt(db: Session, student: User, attempt_id: int) -> tuple[Attempt, Exercise]:
    """Load an unanswered attempt of the student.

    Args:
        db: Database session.
        student: Current user.
        attempt_id: Attempt identifier.

    Returns:
        The attempt and its exercise.

    Raises:
        NotFoundError: If the attempt is not the student's or not visible.
        ConflictError: If it was already answered.
    """
    attempt, exercise = get_own_attempt(db, student, attempt_id)
    if attempt.answered_at is not None:
        raise ConflictError("This exercise was already answered")
    return attempt, exercise


def submit_answer(
    db: Session, student: User, attempt_id: int, answer: str, clock: Clock = utc_now
) -> AnswerResult:
    """Check and store a student's answer (SOLVE-03, SOLVE-04).

    Args:
        db: Database session.
        student: Current user; must own the attempt.
        attempt_id: Attempt being answered.
        answer: Raw answer.
        clock: Time source, injected for tests.

    Returns:
        Correctness, expected answer, explanation and misconception.

    Raises:
        InvalidInputError: If the answer cannot be parsed; nothing is stored then.
    """
    attempt, exercise = _own_pending_attempt(db, student, attempt_id)
    instance = rebuild_instance(attempt, exercise, template_localizer(db, student))
    result = check_answer(instance, answer)
    attempt.answer = answer.strip()
    attempt.correct = result.correct
    attempt.misconception = result.misconception
    attempt.answered_at = clock()
    db.add(attempt)
    db.commit()
    logger.info("Attempt id=%s answered correct=%s", attempt.id, result.correct)
    return AnswerResult(
        correct=result.correct,
        expected=result.expected,
        explanation=instance.explanation,
        misconception=result.misconception,
    )


def reveal_hint(db: Session, student: User, attempt_id: int) -> HintOut:
    """Reveal the next hint of a pending attempt and count it.

    Args:
        db: Database session.
        student: Current user; must own the attempt.
        attempt_id: Attempt identifier.

    Returns:
        The hint, how many were used and how many remain.

    Raises:
        ConflictError: If every hint was already revealed.
    """
    attempt, exercise = _own_pending_attempt(db, student, attempt_id)
    hints = rebuild_instance(attempt, exercise, template_localizer(db, student)).hints
    if attempt.hints_used >= len(hints):
        raise ConflictError("No more hints for this exercise")
    hint = hints[attempt.hints_used]
    attempt.hints_used += 1
    db.add(attempt)
    db.commit()
    return HintOut(
        hint=hint, hints_used=attempt.hints_used, remaining=len(hints) - attempt.hints_used
    )
