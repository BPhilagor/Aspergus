import json
from datetime import UTC, datetime

import pytest
from sqlmodel import Session

from app.core.config import Settings
from app.models.session import Attempt
from app.models.user import Language, User
from app.schemas.session import SessionCreateRequest
from app.schemas.stats import ClassStats, MasteryLevel, SkillStat, StudentStats
from app.services.diagnosis import MAX_LISTED_ABSENT, diagnose_class, diagnosis_context
from app.services.exceptions import InvalidInputError
from app.services.sessions import add_exercises, create_session, parse_templates
from tests.factories import make_class, mcq_raw
from tests.llm.fakes import fake_client

SETTINGS = Settings(llm_model_generation="apertus-gen-test")


def setup(db: Session, answered: bool) -> tuple[User, int]:
    teacher, student, classroom = make_class(db)
    teacher.language = Language.DE
    student.display_name = "Léa Müller"
    db.add_all([teacher, student])
    db.commit()
    assert classroom.id is not None and student.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.DE)
    )
    assert session.id is not None
    (exercise,) = add_exercises(db, teacher, session.id, parse_templates([mcq_raw()]))
    assert exercise.id is not None
    if answered:
        db.add(
            Attempt(
                student_id=student.id,
                exercise_id=exercise.id,
                session_id=session.id,
                skill="fractions.comparison",
                seed=0,
                values={},
                answer="b",
                correct=False,
                misconception="fractions.bigger_denominator",
                answered_at=datetime(2026, 12, 4, tzinfo=UTC),
            )
        )
        db.commit()
    return teacher, classroom.id


def test_diagnosis_sends_pseudonymized_stats_and_restores_names(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    llm, transport = fake_client(["Student_2 verwechselt Nenner und Grösse."])
    result = diagnose_class(db, llm, SETTINGS, teacher=teacher, class_id=class_id)
    assert result.summary == "Léa Müller verwechselt Nenner und Grösse."
    assert result.prompt_version == "diagnosis_system@2"
    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert transport.payloads[0]["model"] == "apertus-gen-test"
    assert "Léa" not in sent
    assert "German" in sent
    assert "fractions.bigger_denominator" in sent
    assert "Student_2 (answers: 1): fractions.comparison: weak" in sent
    assert "Participation: 1 student(s) out of 1 answered" in sent


def test_diagnosis_without_answers_does_not_call_the_model(db: Session) -> None:
    teacher, class_id = setup(db, answered=False)
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError):
        diagnose_class(db, llm, SETTINGS, teacher=teacher, class_id=class_id)
    assert transport.payloads == []


def test_diagnosis_of_an_unanswered_session_does_not_call_the_model(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    other = create_session(
        db, teacher, class_id, SessionCreateRequest(title="Empty", language=Language.DE)
    )
    assert other.id is not None
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError):
        diagnose_class(db, llm, SETTINGS, teacher=teacher, class_id=class_id, scope=other.id)
    assert transport.payloads == []


def cooking(mastery: float, correct: int, attempts: int) -> SkillStat:
    """A skill result on the cooking skill of the regression case."""
    return SkillStat(
        skill="cooking",
        attempts=attempts,
        correct=correct,
        success_rate=correct / attempts,
        mastery=mastery,
        level=MasteryLevel.MASTERED,
        required=2,
    )


def test_diagnosis_context_shows_participation_and_each_student() -> None:
    # Regression: one student out of three answered, and the model called the class good.
    stats = ClassStats(
        class_id=1,
        session_id=1,
        answered=4,
        skills=[cooking(1.0, 2, 4)],
        students=[
            StudentStats(
                student_id=1, display_name="Student_1", answered=4, skills=[cooking(1.0, 2, 4)]
            ),
            StudentStats(student_id=2, display_name="Student_2", answered=0, skills=[]),
            StudentStats(student_id=3, display_name="Student_3", answered=0, skills=[]),
        ],
        weak_skills=[],
        misconceptions=[],
        wrong_answers=[],
    )
    context = diagnosis_context(stats)
    assert "Participation: 1 student(s) out of 3 answered at least once." in context
    assert "Students who answered: Student_1\n" in context
    assert "- Student_2\n- Student_3" in context
    assert "cooking: mastery 100, success 50%, 4 attempts, answered by 1 of 3 students" in context
    assert (
        "- Student_1 (answers: 4): cooking: mastered, mastery 100, 2/4 correct. Not tried: (none)"
        in context
    )


def test_diagnosis_context_counts_absent_students_when_they_are_many() -> None:
    absent = [
        StudentStats(student_id=i, display_name=f"Student_{i}", answered=0, skills=[])
        for i in range(2, MAX_LISTED_ABSENT + 3)
    ]
    stats = ClassStats(
        class_id=1,
        answered=1,
        skills=[cooking(1.0, 1, 1)],
        students=[
            StudentStats(
                student_id=1, display_name="Student_1", answered=1, skills=[cooking(1.0, 1, 1)]
            ),
            *absent,
        ],
        weak_skills=[],
        misconceptions=[],
        wrong_answers=[],
    )
    context = diagnosis_context(stats)
    assert f"{len(absent)} students (too many to name" in context
    assert "- Student_2\n" not in context
