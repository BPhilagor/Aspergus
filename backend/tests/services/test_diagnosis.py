import json
from datetime import UTC, datetime

import pytest
from sqlmodel import Session

from app.core.config import Settings
from app.models.session import Attempt
from app.models.user import Language, User
from app.schemas.session import SessionCreateRequest
from app.services.diagnosis import diagnose_class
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
    assert result.prompt_version == "diagnosis_system@1"
    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert transport.payloads[0]["model"] == "apertus-gen-test"
    assert "Léa" not in sent
    assert "German" in sent
    assert "fractions.bigger_denominator" in sent
    assert "Student_2: fractions.comparison" in sent


def test_diagnosis_without_answers_does_not_call_the_model(db: Session) -> None:
    teacher, class_id = setup(db, answered=False)
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError):
        diagnose_class(db, llm, SETTINGS, teacher=teacher, class_id=class_id)
    assert transport.payloads == []
