import json
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.core.config import Settings
from app.llm.prompts import load_prompt
from app.models.feedback import Feedback, FeedbackKind, Rating
from app.models.user import Language, User, UserRole
from app.schemas.feedback import FeedbackRequest
from app.schemas.generation import GenerationRequest
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.exceptions import InvalidInputError, NotFoundError
from app.services.feedback import (
    anonymize,
    export_dataset,
    list_feedback,
    list_tutor_replies,
    save_feedback,
)
from app.services.generator import generate_exercises
from app.services.sessions import (
    add_exercises,
    create_session,
    parse_templates,
    update_exercise,
    update_session,
)
from app.services.solving import next_exercise
from tests.factories import NO_PLAN, make_class, make_user, mcq_raw, numeric_raw, run_assistant
from tests.llm.fakes import fake_client

SETTINGS = Settings(llm_model_generation="apertus-gen-test", llm_model_chat="apertus-chat-test")


def setup(db: Session) -> tuple[User, User, int, int]:
    teacher, student, classroom = make_class(db)
    student.display_name = "Léa Müller"
    db.add(student)
    db.commit()
    assert classroom.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    return teacher, student, classroom.id, session.id


def rate(kind: FeedbackKind, target: int, rating: Rating, comment: str = "") -> FeedbackRequest:
    return FeedbackRequest(kind=kind, target_id=target, rating=rating, comment=comment)


def test_anonymize_removes_pseudonym_numbers_everywhere() -> None:
    value = {"a": ["Student_12 and Student_3"], "b": 1, "c": "Teacher"}
    assert anonymize(value) == {"a": ["Student and Student"], "b": 1, "c": "Teacher"}


def test_exercise_feedback_keeps_original_output_and_teacher_edit(db: Session) -> None:
    teacher, _, class_id, session_id = setup(db)
    llm, _ = fake_client([json.dumps({"exercises": [numeric_raw()]})])
    request = GenerationRequest(objectives="Fractions pour Léa Müller", count=1)
    generated = generate_exercises(
        db, llm, SETTINGS, teacher=teacher, session_id=session_id, request=request
    )
    exercise_id = generated.exercises[0].id
    edited = parse_templates([numeric_raw(difficulty=3, explanation="Bravo Léa !")])[0]
    update_exercise(db, teacher, exercise_id, edited)

    save_feedback(db, teacher, rate(FeedbackKind.EXERCISE, exercise_id, Rating.UP))
    saved = save_feedback(
        db, teacher, rate(FeedbackKind.EXERCISE, exercise_id, Rating.DOWN, "Trop dur pour Léa")
    )
    assert saved.rating == Rating.DOWN
    assert len(db.exec(select(Feedback)).all()) == 1
    assert [f.comment for f in list_feedback(db, teacher, class_id)] == ["Trop dur pour Léa"]

    (line,) = export_dataset(db, teacher, class_id).splitlines()
    record = json.loads(line)
    assert record["kind"] == "exercise"
    assert record["model"] == "apertus-gen-test"
    assert record["prompt_version"] == load_prompt("generator_system").label
    assert record["output"]["difficulty"] == 2
    assert record["correction"]["difficulty"] == 3
    assert record["correction"]["explanation"] == "Bravo Student !"
    assert record["comment"] == "Trop dur pour Student"
    assert record["input"]["request"]["objectives"] == "Fractions pour Student"
    assert "Léa" not in line


def test_teacher_written_exercises_cannot_be_rated(db: Session) -> None:
    teacher, _, _, session_id = setup(db)
    (exercise,) = add_exercises(db, teacher, session_id, parse_templates([mcq_raw()]))
    assert exercise.id is not None
    with pytest.raises(InvalidInputError):
        save_feedback(db, teacher, rate(FeedbackKind.EXERCISE, exercise.id, Rating.UP))


def test_tutor_reply_review_and_feedback(db: Session, tmp_path: Path) -> None:
    teacher, student, class_id, session_id = setup(db)
    add_exercises(db, teacher, session_id, parse_templates([mcq_raw()]))
    update_session(db, teacher, session_id, SessionUpdateRequest(published=True))
    attempt_id = next_exercise(db, student, session_id).attempt_id
    assert attempt_id is not None
    llm, _ = fake_client([NO_PLAN, "Student_2, regarde les dénominateurs."])
    run_assistant(
        db,
        llm,
        SETTINGS,
        student,
        "Je suis Léa",
        f"/sessions/{session_id}/play",
        attempt_id=attempt_id,
    )
    run_assistant(
        db, fake_client([NO_PLAN, "Hors exercice."])[0], SETTINGS, student, "?", "/classes"
    )

    (review,) = list_tutor_replies(db, teacher, class_id)
    assert (review.student_name, review.question) == ("Léa Müller", "Je suis Léa")
    assert review.reply == "Léa Müller, regarde les dénominateurs."
    assert review.exercise_prompt == "Welche Zahl ist grösser?"

    save_feedback(db, teacher, rate(FeedbackKind.TUTOR_REPLY, review.message_id, Rating.UP))
    record = json.loads(export_dataset(db, teacher, class_id))
    assert record["input"]["question"] == "Je suis Student"
    assert record["output"] == "Student, regarde les dénominateurs."
    assert record["model"] == "apertus-chat-test"

    other = make_user(db, "other@x.ch", UserRole.TEACHER)
    with pytest.raises(NotFoundError):
        save_feedback(db, other, rate(FeedbackKind.TUTOR_REPLY, review.message_id, Rating.UP))
    with pytest.raises(NotFoundError):
        list_tutor_replies(db, other, class_id)
    student_question_id = review.message_id - 1
    with pytest.raises(NotFoundError):
        save_feedback(db, teacher, rate(FeedbackKind.TUTOR_REPLY, student_question_id, Rating.UP))
