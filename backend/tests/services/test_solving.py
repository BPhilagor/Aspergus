from datetime import UTC, datetime
from itertools import count

import pytest
from sqlmodel import Session

from app.models.session import Attempt
from app.models.user import Language, User, UserRole
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.services.exercise_engine import parse_template
from app.services.sessions import (
    add_exercises,
    create_session,
    parse_templates,
    update_exercise,
    update_session,
)
from app.services.solving import next_exercise, reveal_hint, submit_answer
from tests.factories import make_class, make_user, mcq_raw, numeric_raw

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


def published_session(db: Session) -> tuple[User, User, int]:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    add_exercises(db, teacher, session.id, parse_templates([numeric_raw(), mcq_raw()]))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    return teacher, student, session.id


def correct_numeric_answer(db: Session, attempt_id: int) -> str:
    attempt = db.get(Attempt, attempt_id)
    assert attempt is not None
    v = attempt.values
    return str(v["a"] / v["b"] + v["c"] / v["d"])


def test_next_exercise_resumes_the_pending_attempt(db: Session) -> None:
    _, student, session_id = published_session(db)
    seeds = count(1)
    first = next_exercise(db, student, session_id, seed_source=lambda: next(seeds))
    again = next_exercise(db, student, session_id, seed_source=lambda: next(seeds))
    assert (first.position, first.total, first.done) == (0, 2, False)
    assert again.attempt_id == first.attempt_id
    assert again.exercise == first.exercise


def test_full_session_flow_tracks_progress(db: Session) -> None:
    _, student, session_id = published_session(db)
    first = next_exercise(db, student, session_id)
    assert first.attempt_id is not None
    answer = correct_numeric_answer(db, first.attempt_id)
    result = submit_answer(db, student, first.attempt_id, answer, clock=lambda: NOW)
    assert result.correct
    assert result.explanation

    second = next_exercise(db, student, session_id)
    assert (second.position, second.answered, second.correct) == (1, 1, 1)
    assert second.attempt_id is not None
    wrong = submit_answer(db, student, second.attempt_id, "b")
    assert not wrong.correct
    assert wrong.misconception == "fractions.bigger_denominator"

    done = next_exercise(db, student, session_id)
    assert (done.done, done.answered, done.correct, done.exercise) == (True, 2, 1, None)
    stored = db.get(Attempt, first.attempt_id)
    assert stored is not None
    assert stored.answered_at is not None
    assert stored.answer == answer


def test_answer_cannot_be_submitted_twice(db: Session) -> None:
    _, student, session_id = published_session(db)
    attempt_id = next_exercise(db, student, session_id).attempt_id
    assert attempt_id is not None
    submit_answer(db, student, attempt_id, "1")
    with pytest.raises(ConflictError):
        submit_answer(db, student, attempt_id, "1")


def test_unparsable_answer_is_not_stored(db: Session) -> None:
    _, student, session_id = published_session(db)
    attempt_id = next_exercise(db, student, session_id).attempt_id
    assert attempt_id is not None
    with pytest.raises(InvalidInputError):
        submit_answer(db, student, attempt_id, "abc")
    attempt = db.get(Attempt, attempt_id)
    assert attempt is not None
    assert attempt.answered_at is None


def test_hints_are_revealed_progressively(db: Session) -> None:
    _, student, session_id = published_session(db)
    attempt_id = next_exercise(db, student, session_id).attempt_id
    assert attempt_id is not None
    hint = reveal_hint(db, student, attempt_id)
    assert (hint.hints_used, hint.remaining) == (1, 0)
    assert "dénominateur commun" in hint.hint
    with pytest.raises(ConflictError):
        reveal_hint(db, student, attempt_id)
    resumed = next_exercise(db, student, session_id)
    assert resumed.revealed_hints == [hint.hint]


def test_other_student_cannot_use_an_attempt(db: Session) -> None:
    _, student, session_id = published_session(db)
    attempt_id = next_exercise(db, student, session_id).attempt_id
    assert attempt_id is not None
    other = make_user(db, "other@x.ch", UserRole.STUDENT)
    with pytest.raises(NotFoundError):
        submit_answer(db, other, attempt_id, "1")
    with pytest.raises(NotFoundError):
        next_exercise(db, other, session_id)


def test_editing_an_exercise_drops_pending_attempts(db: Session) -> None:
    teacher, student, session_id = published_session(db)
    served = next_exercise(db, student, session_id)
    assert served.attempt_id is not None
    attempt = db.get(Attempt, served.attempt_id)
    assert attempt is not None
    exercise_id = attempt.exercise_id

    update_exercise(db, teacher, exercise_id, parse_template(numeric_raw(prompt="{a} + {b}")))

    db.expire_all()
    assert db.get(Attempt, served.attempt_id) is None
    with pytest.raises(NotFoundError):
        submit_answer(db, student, served.attempt_id, "1")
    fresh = next_exercise(db, student, session_id)
    assert fresh.exercise is not None
    assert served.exercise is not None
    assert fresh.exercise.prompt != served.exercise.prompt
    assert "Calcule" not in fresh.exercise.prompt


def test_short_text_answer_is_checked_and_stored(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    raw = {
        "type": "short_text",
        "skill": "geography.capitals",
        "difficulty": 1,
        "language": "fr",
        "prompt": "Capitale de la Suisse ?",
        "accepted": ["Berne"],
        "explanation": "Berne.",
    }
    add_exercises(db, teacher, session.id, parse_templates([raw]))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    served = next_exercise(db, student, session.id)
    assert served.attempt_id is not None and served.exercise is not None
    assert served.exercise.type == "short_text"
    result = submit_answer(db, student, served.attempt_id, " berne ")
    assert result.correct
    assert result.expected == "Berne"
