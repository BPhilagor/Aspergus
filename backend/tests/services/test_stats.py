from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session

from app.models.classroom import Classroom
from app.models.remediation import Remediation
from app.models.session import Attempt, SessionSkill
from app.models.user import Language, User, UserRole
from app.schemas.session import SessionCreateRequest
from app.schemas.stats import MasteryLevel, SessionStatus, SkillStat, StudentStats
from app.services.classes import create_class, join_class
from app.services.exceptions import NotFoundError, PermissionDeniedError
from app.services.sessions import add_exercises, create_session, parse_templates
from app.services.stats import (
    DEFAULT_REQUIRED_ATTEMPTS,
    MIN_CORRECT_SCORE,
    StatsScope,
    attempt_score,
    class_skill_stats,
    class_stats,
    mastery_evolution,
    mastery_level,
    mastery_of,
    required_attempts,
    session_status,
    skill_stats,
    student_session_attempts,
    weak_skills,
)
from tests.factories import make_class, make_published_session, make_user, mcq_raw, numeric_raw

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


def test_skill_stats_use_the_required_last_attempts_for_mastery() -> None:
    history = [attempt("a", correct=False)] * 5 + [attempt("a", correct=True)] * 3
    (stat,) = skill_stats(history, {"a": 3})
    assert (stat.attempts, stat.correct, stat.success_rate) == (8, 3, 0.375)
    assert (stat.mastery, stat.required) == (1.0, 3)
    assert stat.level == MasteryLevel.MASTERED
    (default,) = skill_stats(history)
    assert (default.required, default.mastery) == (DEFAULT_REQUIRED_ATTEMPTS, 0.6)


def test_missing_attempts_count_as_zero() -> None:
    assert mastery_of([1.0, 1.0], 5) == pytest.approx(0.4)
    (stat,) = skill_stats([attempt("a", correct=True)] * 2, {"a": 5})
    assert (stat.mastery, stat.level, stat.history) == (0.4, MasteryLevel.WEAK, [1.0, 1.0])


def test_skill_stats_keep_the_required_scores_oldest_first() -> None:
    attempts = [attempt("a", correct=False)] * 6 + [
        attempt("a", correct=True, hints=2),
        attempt("a", correct=True),
    ]
    (stat,) = skill_stats(attempts, {"a": 4})
    assert stat.history == [0.0, 0.0, pytest.approx(0.7), 1.0]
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
            required=2,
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


def add_attempt(
    db: Session,
    student: User,
    exercise_id: int,
    skill: str,
    *,
    session_id: int = 1,
    **values: object,
) -> None:
    assert student.id is not None
    minutes = values.pop("minutes", 0)
    db.add(
        Attempt(
            student_id=student.id,
            exercise_id=exercise_id,
            session_id=session_id,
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


def test_student_session_attempts_only_count_own_answered_ones(db: Session) -> None:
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
    mine = student_session_attempts(db, student.id, 1)
    assert [a.answer for a in mine] == ["1"]


def test_stats_respect_class_access(db: Session) -> None:
    _, _, classroom, _ = setup_class(db)
    stranger = make_user(db, "x@x.ch", UserRole.TEACHER)
    outsider = make_user(db, "y@x.ch", UserRole.STUDENT)
    assert classroom.id is not None
    with pytest.raises(NotFoundError):
        class_stats(db, stranger, classroom.id)
    with pytest.raises(PermissionDeniedError):
        class_stats(db, outsider, classroom.id)


def second_session(db: Session, teacher: User, classroom: Classroom) -> tuple[int, int]:
    """A second session of the class with one numeric exercise."""
    assert classroom.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S2", language=Language.FR)
    )
    assert session.id is not None
    (numeric,) = add_exercises(db, teacher, session.id, parse_templates([numeric_raw()]))
    assert numeric.id is not None
    return session.id, numeric.id


def test_class_stats_default_to_the_session_answered_last(db: Session) -> None:
    teacher, student, classroom, ids = setup_class(db)
    later_id, numeric_id = second_session(db, teacher, classroom)
    add_attempt(db, student, ids[0], "fractions.addition", answer="1", correct=True)
    add_attempt(
        db,
        student,
        numeric_id,
        "fractions.addition",
        answer="2",
        correct=False,
        session_id=later_id,
        minutes=10,
    )
    assert classroom.id is not None
    stats = class_stats(db, teacher, classroom.id)
    assert (stats.session_id, stats.answered) == (later_id, 1)
    assert stats.students[0].answered == 1


def test_class_stats_can_be_scoped_to_one_session_or_to_all(db: Session) -> None:
    teacher, student, classroom, ids = setup_class(db)
    later_id, numeric_id = second_session(db, teacher, classroom)
    add_attempt(db, student, ids[0], "fractions.addition", answer="1", correct=True)
    add_attempt(
        db,
        student,
        numeric_id,
        "fractions.addition",
        answer="2",
        correct=False,
        session_id=later_id,
        minutes=10,
    )
    assert classroom.id is not None
    first = class_stats(db, teacher, classroom.id, scope=ids[0])
    assert (first.session_id, first.answered) == (1, 1)
    everything = class_stats(db, teacher, classroom.id, scope=StatsScope.ALL)
    assert (everything.session_id, everything.answered) == (None, 2)


def test_class_stats_of_a_session_of_another_class_is_not_found(db: Session) -> None:
    teacher, _, classroom, _ = setup_class(db)
    other_teacher = make_user(db, "other@x.ch", UserRole.TEACHER)
    other_class = create_class(db, other_teacher, "6B")
    other_session = create_session(
        db,
        other_teacher,
        other_class.id or 0,
        SessionCreateRequest(title="S", language=Language.FR),
    )
    assert classroom.id is not None and other_session.id is not None
    with pytest.raises(NotFoundError):
        class_stats(db, teacher, classroom.id, scope=other_session.id)


def test_class_stats_are_empty_before_any_answer(db: Session) -> None:
    teacher, _, classroom, _ = setup_class(db)
    assert classroom.id is not None
    stats = class_stats(db, teacher, classroom.id)
    assert (stats.session_id, stats.answered, stats.skills) == (None, 0, [])


def test_class_stats_count_reviews_in_their_source_session(db: Session) -> None:
    teacher, student, classroom, ids = setup_class(db)
    review_id, numeric_id = second_session(db, teacher, classroom)
    add_attempt(db, student, ids[0], "fractions.addition", answer="1", correct=True)
    add_attempt(
        db,
        student,
        numeric_id,
        "fractions.addition",
        answer="2",
        correct=False,
        session_id=review_id,
        minutes=10,
    )
    assert classroom.id is not None and student.id is not None
    db.add(
        Remediation(
            class_id=classroom.id,
            student_id=student.id,
            session_id=review_id,
            source_session_id=1,
            skills=["fractions.addition"],
            citations=[],
        )
    )
    db.commit()
    assert classroom.id is not None
    stats = class_stats(db, teacher, classroom.id)
    assert (stats.session_id, stats.answered) == (1, 2)
    (dashboard,) = (s for s in stats.students if s.student_id == student.id)
    assert [(s.skill, s.attempts) for s in dashboard.skills] == [("fractions.addition", 2)]
    assert student.id is not None
    assert len(student_session_attempts(db, student.id, 1)) == 2
    assert [a.session_id for a in student_session_attempts(db, student.id, review_id)] == [
        review_id
    ]


def test_mastery_evolution_is_cumulative_per_stage() -> None:
    staged = [
        (0, attempt("a", correct=False)),
        (0, attempt("b", correct=True)),
        (1, attempt("a", correct=True)),
        (2, attempt("a", correct=True)),
    ]
    requirements = {"a": 2, "b": 1}
    evolution = mastery_evolution(staged, 3, requirements)
    assert [e.skill for e in evolution] == ["a", "b"]
    assert evolution[0].mastery == [0.0, 0.5, 1.0]
    assert evolution[1].mastery == [1.0, 1.0, 1.0]
    attempts = [a for _, a in staged]
    assert evolution[0].mastery[-1] == skill_stats(attempts, requirements)[0].mastery


def test_mastery_evolution_starts_with_the_first_attempt_on_a_skill() -> None:
    staged = [(0, attempt("a", correct=True)), (1, attempt("b", correct=False))]
    evolution = mastery_evolution(staged, 2, {})
    assert evolution[1].mastery == [None, 0.0]


def test_required_attempts_default_to_the_exercise_count(db: Session) -> None:
    teacher, _, classroom, _ = setup_class(db)
    assert classroom.id is not None
    session_id = make_published_session(
        db, teacher, classroom.id, [numeric_raw(), numeric_raw(), mcq_raw()]
    )
    assert required_attempts(db, session_id) == {
        "fractions.addition": 2,
        "fractions.comparison": 1,
    }
    db.add(SessionSkill(session_id=session_id, skill="fractions.addition", required=4))
    db.commit()
    assert required_attempts(db, session_id)["fractions.addition"] == 4


def test_session_status_needs_a_finished_round_then_every_skill_mastered() -> None:
    mastered = skill_stats([attempt("a", correct=True)], {"a": 1})
    weak = skill_stats([attempt("a", correct=False)], {"a": 1})
    assert session_status(False, mastered) == SessionStatus.NOT_DONE
    assert session_status(True, weak) == SessionStatus.TO_REVIEW
    assert session_status(True, mastered) == SessionStatus.DONE
