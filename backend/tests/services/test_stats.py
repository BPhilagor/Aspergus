from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session

from app.models.classroom import Classroom
from app.models.session import Attempt
from app.models.user import Language, User, UserRole
from app.schemas.session import SessionCreateRequest
from app.schemas.stats import MasteryLevel, SkillStat, StudentStats
from app.services.classes import join_class
from app.services.exceptions import NotFoundError, PermissionDeniedError
from app.services.sessions import add_exercises, create_session, parse_templates
from app.services.stats import (
    HISTORY_LENGTH,
    MIN_CORRECT_SCORE,
    attempt_score,
    class_skill_stats,
    class_stats,
    mastery_level,
    my_stats,
    skill_stats,
    weak_skills,
)
from tests.factories import make_class, make_user, mcq_raw, numeric_raw

START = datetime(2026, 12, 4, 10, tzinfo=UTC)


def attempt(skill: str, correct: bool, hints: int = 0, **extra: object) -> Attempt:
    return Attempt(
        student_id=extra.pop("student_id", 1),  # type: ignore[arg-type]
        exercise_id=extra.pop("exercise_id", 1),  # type: ignore[arg-type]
        session_id=1,
        skill=skill,
        seed=0,
        values={},
        correct=correct,
        hints_used=hints,
        answered_at=START,
        **extra,
    )


def test_attempt_score_penalizes_hints_with_a_floor() -> None:
    assert attempt_score(attempt("s", correct=True)) == 1.0
    assert attempt_score(attempt("s", correct=True, hints=2)) == pytest.approx(0.7)
    assert attempt_score(attempt("s", correct=True, hints=9)) == MIN_CORRECT_SCORE
    assert attempt_score(attempt("s", correct=False)) == 0.0


def test_mastery_levels() -> None:
    assert mastery_level(0.2) == MasteryLevel.WEAK
    assert mastery_level(0.5) == MasteryLevel.DEVELOPING
    assert mastery_level(0.8) == MasteryLevel.MASTERED


def test_skill_stats_use_recent_attempts_for_mastery() -> None:
    history = [attempt("a", correct=False)] * 5 + [attempt("a", correct=True)] * 5
    (stat,) = skill_stats(history)
    assert (stat.attempts, stat.correct, stat.success_rate) == (10, 5, 0.5)
    assert stat.mastery == 1.0
    assert stat.level == MasteryLevel.MASTERED


def test_skill_stats_keep_recent_scores_oldest_first() -> None:
    attempts = [attempt("a", correct=False)] * HISTORY_LENGTH + [
        attempt("a", correct=True, hints=2),
        attempt("a", correct=True),
    ]
    (stat,) = skill_stats(attempts)
    assert len(stat.history) == HISTORY_LENGTH
    assert stat.history[-2:] == [pytest.approx(0.7), 1.0]
    assert (
        class_skill_stats(
            [StudentStats(student_id=1, display_name="A", answered=1, skills=[stat])]
        )[0].history
        == []
    )


def test_class_skills_and_weak_skills() -> None:
    def stat(skill: str, attempts: int, correct: int, mastery: float) -> SkillStat:
        return SkillStat(
            skill=skill,
            attempts=attempts,
            correct=correct,
            success_rate=correct / attempts,
            mastery=mastery,
            level=mastery_level(mastery),
        )

    students = [
        StudentStats(student_id=1, display_name="A", answered=3, skills=[stat("x", 2, 2, 1.0)]),
        StudentStats(
            student_id=2,
            display_name="B",
            answered=4,
            skills=[stat("x", 2, 0, 0.0), stat("y", 2, 1, 0.6)],
        ),
    ]
    skills = class_skill_stats(students)
    assert [(s.skill, s.success_rate, s.mastery) for s in skills] == [
        ("x", 0.5, 0.5),
        ("y", 0.5, 0.6),
    ]
    assert weak_skills(skills) == ["x", "y"]


def setup_class(db: Session) -> tuple[User, User, Classroom, list[int]]:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    exercises = add_exercises(db, teacher, session.id, parse_templates([numeric_raw(), mcq_raw()]))
    ids = [e.id for e in exercises if e.id is not None]
    return teacher, student, classroom, ids


def add_attempt(db: Session, student: User, exercise_id: int, skill: str, **values: object) -> None:
    assert student.id is not None
    minutes = values.pop("minutes", 0)
    db.add(
        Attempt(
            student_id=student.id,
            exercise_id=exercise_id,
            session_id=1,
            skill=skill,
            seed=0,
            values={},
            answered_at=START + timedelta(minutes=minutes),  # type: ignore[arg-type]
            **values,
        )
    )
    db.commit()


def test_class_stats_dashboard(db: Session) -> None:
    teacher, student, classroom, (numeric_id, mcq_id) = setup_class(db)
    other = make_user(db, "other@x.ch", UserRole.STUDENT, "Zoé")
    join_class(db, other, classroom.join_code)
    misconception = "fractions.bigger_denominator"
    for who in (student, other):
        add_attempt(
            db,
            who,
            mcq_id,
            "fractions.comparison",
            answer="b",
            correct=False,
            misconception=misconception,
        )
        add_attempt(db, who, numeric_id, "fractions.addition", answer="0,5", correct=True)
    assert classroom.id is not None
    stats = class_stats(db, teacher, classroom.id)
    assert stats.answered == 4
    assert [s.display_name for s in stats.students] == ["Name", "Zoé"]
    assert stats.weak_skills == ["fractions.comparison"]
    assert stats.misconceptions[0].misconception == misconception
    assert (stats.misconceptions[0].count, stats.misconceptions[0].students) == (2, 2)
    (wrong,) = stats.wrong_answers
    assert (wrong.answer, wrong.count, wrong.exercise_id) == ("1/3", 2, mcq_id)


def test_class_stats_lists_students_without_attempts(db: Session) -> None:
    teacher, _, classroom, _ = setup_class(db)
    assert classroom.id is not None
    stats = class_stats(db, teacher, classroom.id)
    assert stats.answered == 0
    assert [(s.answered, s.skills) for s in stats.students] == [(0, [])]
    assert stats.weak_skills == []


def test_my_stats_only_counts_own_answered_attempts(db: Session) -> None:
    _, student, classroom, (numeric_id, _) = setup_class(db)
    other = make_user(db, "other@x.ch", UserRole.STUDENT)
    join_class(db, other, classroom.join_code)
    add_attempt(db, student, numeric_id, "fractions.addition", answer="1", correct=True)
    add_attempt(db, other, numeric_id, "fractions.addition", answer="2", correct=False)
    assert student.id is not None
    db.add(
        Attempt(
            student_id=student.id,
            exercise_id=numeric_id,
            session_id=1,
            skill="fractions.addition",
            seed=0,
            values={},
        )
    )
    db.commit()
    assert classroom.id is not None
    mine = my_stats(db, student, classroom.id)
    assert mine.answered == 1
    assert mine.skills[0].mastery == 1.0


def test_stats_respect_class_access(db: Session) -> None:
    teacher, _, classroom, _ = setup_class(db)
    stranger = make_user(db, "x@x.ch", UserRole.TEACHER)
    outsider = make_user(db, "y@x.ch", UserRole.STUDENT)
    assert classroom.id is not None
    with pytest.raises(NotFoundError):
        class_stats(db, stranger, classroom.id)
    with pytest.raises(NotFoundError):
        my_stats(db, outsider, classroom.id)
    with pytest.raises(PermissionDeniedError):
        my_stats(db, teacher, classroom.id)
