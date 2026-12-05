"""Seed the demo class (DEMO-01): a teacher, ~20 students, a course, a session and attempts.

Usage (from ``backend/``, or inside the backend container)::

    python -m app.demo.seed            # a random password is generated and printed
    DEMO_PASSWORD=... python -m app.demo.seed

The attempts are drawn with a fixed seed, so every run gives the same class:
most students master comparison, and many add the denominators when the
denominators differ. Run it on an empty database (or one without the demo
teacher); delete the SQLite file to start over.
"""

import logging
import os
import random
import secrets
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Final

from sqlmodel import Session

from app.core.clock import Clock, utc_now
from app.core.config import get_settings
from app.core.database import build_engine, init_db
from app.demo.content import (
    CLASS_NAME,
    COURSE_FILE,
    COURSE_TITLE,
    EMAIL_DOMAIN,
    EXERCISES,
    SESSION_DESCRIPTION,
    SESSION_LANGUAGE,
    SESSION_TITLE,
    STUDENTS,
    TEACHER_NAME,
    DemoExercise,
)
from app.models.classroom import Classroom
from app.models.session import Attempt, Exercise
from app.models.user import Language, User, UserRole
from app.schemas.auth import RegisterRequest
from app.schemas.exercise import McqTemplate
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.auth import register_user
from app.services.classes import create_class, join_class
from app.services.documents import UploadedFile, upload_document
from app.services.exceptions import ConflictError
from app.services.exercise_engine import check_answer, expected_answer, instantiate, load_template
from app.services.sessions import add_exercises, create_session, parse_templates, update_session
from app.services.solving import SEED_BITS

logger = logging.getLogger(__name__)

DEMO_SEED: Final[int] = 2026
PASSWORD_ENV: Final[str] = "DEMO_PASSWORD"  # noqa: S105  # variable name, not a secret
GENERATED_PASSWORD_BYTES: Final[int] = 9
TEACHER_EMAIL: Final[str] = f"teacher@{EMAIL_DOMAIN}"
MIN_BASE_ABILITY: Final[float] = 0.45
MAX_BASE_ABILITY: Final[float] = 0.95
MIN_SUCCESS: Final[float] = 0.05
MAX_SUCCESS: Final[float] = 0.97
PARTIAL_STUDENTS: Final[int] = 3
"""The last students stopped halfway through the session."""
HINT_CHOICES: Final[tuple[int, ...]] = (0, 0, 0, 1, 2)
HISTORY_DAYS: Final[int] = 3
MINUTES_PER_DAY: Final[int] = 24 * 60
SOLVING_MINUTES: Final[int] = 2


@dataclass(frozen=True)
class DemoSummary:
    """What was created, printed for the presenter."""

    teacher_email: str
    password: str
    join_code: str
    students: int
    attempts: int


def student_email(index: int) -> str:
    """Return the email of the n-th demo student.

    Args:
        index: Position in `STUDENTS`, from 0.

    Returns:
        An address such as ``student01@demo.example.org``.
    """
    return f"student{index + 1:02d}@{EMAIL_DOMAIN}"


def _register(
    db: Session, *, email: str, name: str, role: UserRole, language: Language, password: str
) -> User:
    """Create one demo account.

    Args:
        db: Database session.
        email: Login email.
        name: Display name.
        role: Teacher or student.
        language: Preferred language.
        password: Shared demo password.

    Returns:
        The account.
    """
    request = RegisterRequest(
        email=email, password=password, display_name=name, role=role, language=language
    )
    return register_user(db, request)


def success_probability(base: float, exercise: DemoExercise) -> float:
    """Chance that a student answers an exercise correctly.

    Args:
        base: Student's base ability.
        exercise: Exercise with its difficulty shift.

    Returns:
        A probability, clamped to a realistic range.
    """
    return min(MAX_SUCCESS, max(MIN_SUCCESS, base + exercise.ability_shift))


def demo_answer(
    exercise: Exercise, demo: DemoExercise, rng: random.Random, correct: bool
) -> tuple[int, str]:
    """Draw an instance and the answer a student gives to it.

    Args:
        exercise: Stored exercise.
        demo: Its demo description (typical mistake).
        rng: Random generator of the seed run.
        correct: Whether the student gets it right.

    Returns:
        The instance seed and the answer text.
    """
    seed = rng.getrandbits(SEED_BITS)
    instance = instantiate(load_template(exercise.template), random.Random(seed))  # noqa: S311
    if correct:
        answer = instance.correct_option_id or expected_answer(instance)
    elif isinstance(instance.template, McqTemplate):
        wrong = [o for o in instance.options if not o.correct]
        answer = rng.choice(wrong).id
    else:
        if demo.wrong_answer is None:
            raise ValueError("A numeric demo exercise needs a typical wrong answer")
        answer = demo.wrong_answer(instance.values)
    return seed, answer


def _attempt(
    exercise: Exercise,
    demo: DemoExercise,
    *,
    student_id: int,
    rng: random.Random,
    base: float,
    when: datetime,
) -> Attempt:
    """Simulate one answered attempt, checked by the real answer checker.

    Args:
        exercise: Stored exercise.
        demo: Its demo description.
        student_id: Student identifier.
        rng: Random generator of the seed run.
        base: Student's base ability.
        when: Answer time.

    Returns:
        The attempt, not yet added to the session.
    """
    if exercise.id is None:
        raise ValueError("Exercise must be persisted")
    correct = rng.random() < success_probability(base, demo)
    seed, answer = demo_answer(exercise, demo, rng, correct)
    instance = instantiate(load_template(exercise.template), random.Random(seed))  # noqa: S311
    check = check_answer(instance, answer)
    return Attempt(
        student_id=student_id,
        exercise_id=exercise.id,
        session_id=exercise.session_id,
        skill=exercise.skill,
        seed=seed,
        values=instance.values,
        answer=answer,
        correct=check.correct,
        misconception=check.misconception,
        hints_used=min(rng.choice(HINT_CHOICES), len(instance.hints)),
        served_at=when - timedelta(minutes=SOLVING_MINUTES),
        answered_at=when,
    )


def _setup_class(db: Session, teacher: User, upload_dir: Path) -> tuple[Classroom, list[Exercise]]:
    """Create the class and its published session with its course document.

    Args:
        db: Database session.
        teacher: Demo teacher.
        upload_dir: Upload directory.

    Returns:
        The class and the session's exercises, in order.
    """
    classroom = create_class(db, teacher, CLASS_NAME)
    if classroom.id is None:
        raise ValueError("Class must be persisted")
    session = create_session(
        db,
        teacher,
        classroom.id,
        SessionCreateRequest(
            title=SESSION_TITLE, description=SESSION_DESCRIPTION, language=SESSION_LANGUAGE
        ),
    )
    if session.id is None:
        raise ValueError("Session must be persisted")
    course = UploadedFile(COURSE_FILE.name, COURSE_FILE.read_bytes(), COURSE_TITLE)
    upload_document(db, teacher, session.id, course, upload_dir)
    templates = parse_templates([demo.template for demo in EXERCISES])
    exercises = add_exercises(db, teacher, session.id, templates)
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    return classroom, exercises


def seed_demo(db: Session, password: str, upload_dir: Path, clock: Clock = utc_now) -> DemoSummary:
    """Create the whole demo class.

    Args:
        db: Database session.
        password: Password of every demo account.
        upload_dir: Upload directory for the course document.
        clock: Time source, injected for tests.

    Returns:
        A summary for the presenter.

    Raises:
        ConflictError: If the demo teacher already exists.
    """
    rng = random.Random(DEMO_SEED)  # noqa: S311  # reproducible demo data, not security
    teacher = _register(
        db,
        email=TEACHER_EMAIL,
        name=TEACHER_NAME,
        role=UserRole.TEACHER,
        language=Language.FR,
        password=password,
    )
    classroom, exercises = _setup_class(db, teacher, upload_dir)
    start = clock() - timedelta(days=HISTORY_DAYS)
    attempts: list[Attempt] = []
    for index, (name, language) in enumerate(STUDENTS):
        student = _register(
            db,
            email=student_email(index),
            name=name,
            role=UserRole.STUDENT,
            language=language,
            password=password,
        )
        join_class(db, student, classroom.join_code)
        if student.id is None:
            raise ValueError("Student must be persisted")
        base = rng.uniform(MIN_BASE_ABILITY, MAX_BASE_ABILITY)
        stop = len(exercises) // 2 if index >= len(STUDENTS) - PARTIAL_STUDENTS else len(exercises)
        for exercise, demo in list(zip(exercises, EXERCISES, strict=True))[:stop]:
            when = start + timedelta(minutes=rng.randrange(HISTORY_DAYS * MINUTES_PER_DAY))
            attempts.append(
                _attempt(exercise, demo, student_id=student.id, rng=rng, base=base, when=when)
            )
    db.add_all(attempts)
    db.commit()
    return DemoSummary(
        teacher_email=TEACHER_EMAIL,
        password=password,
        join_code=classroom.join_code,
        students=len(STUDENTS),
        attempts=len(attempts),
    )


def main() -> int:
    """Seed the configured database and print the logins.

    Returns:
        The process exit code.
    """
    settings = get_settings()
    password = os.environ.get(PASSWORD_ENV) or secrets.token_urlsafe(GENERATED_PASSWORD_BYTES)
    engine = build_engine(settings.database_url)
    init_db(engine)
    with Session(engine) as db:
        try:
            summary = seed_demo(db, password, settings.upload_dir)
        except ConflictError:
            sys.stderr.write("The demo data already exists. Delete the database to seed again.\n")
            return 1
    generated = PASSWORD_ENV not in os.environ
    lines = [
        f"Demo class '{CLASS_NAME}': {summary.students} students, {summary.attempts} answers.",
        f"Teacher login: {summary.teacher_email}",
        f"Students: {student_email(0)} ... {student_email(summary.students - 1)}",
        f"Class join code: {summary.join_code}",
        f"Password of every demo account: {summary.password}"
        + (" (generated; set DEMO_PASSWORD to choose it)" if generated else ""),
    ]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
