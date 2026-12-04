from datetime import UTC, datetime
from itertools import count

import pytest
from sqlmodel import Session, col, select

from app.models.session import Attempt, Exercise, ExerciseSession, SessionRound
from app.models.user import Language, User, UserRole
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.services.exercise_engine import parse_template
from app.services.sessions import (
    add_exercises,
    create_session,
    delete_exercise,
    parse_templates,
    to_session_out,
    update_exercise,
    update_session,
)
from app.services.solving import (
    _serve,
    _serve_once,
    next_exercise,
    rebuild_instance,
    restart_session,
    reveal_hint,
    session_overview,
    submit_answer,
)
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


def answer_all(db: Session, student: User, session_id: int, mcq_answer: str) -> None:
    while (current := next_exercise(db, student, session_id)).attempt_id is not None:
        is_mcq = current.exercise is not None and current.exercise.type == "mcq"
        answer = mcq_answer if is_mcq else correct_numeric_answer(db, current.attempt_id)
        submit_answer(db, student, current.attempt_id, answer)


def test_restart_starts_a_new_round_and_keeps_earlier_scores(db: Session) -> None:
    _, student, session_id = published_session(db)
    answer_all(db, student, session_id, mcq_answer="b")
    assert next_exercise(db, student, session_id).done

    restarted = restart_session(db, student, session_id)
    assert (restarted.done, restarted.answered, restarted.position) == (False, 0, 0)
    assert [(r.number, r.answered, r.correct) for r in restarted.previous_rounds] == [(1, 2, 1)]
    answer_all(db, student, session_id, mcq_answer="a")
    done = next_exercise(db, student, session_id)
    assert (done.done, done.answered, done.correct) == (True, 2, 2)
    assert [r.correct for r in done.previous_rounds] == [1]
    answered = db.exec(select(Attempt).where(col(Attempt.answered_at).is_not(None))).all()
    assert len(answered) == 4


def test_restart_resets_the_session_progress_shown_to_the_student(db: Session) -> None:
    _, student, session_id = published_session(db)
    answer_all(db, student, session_id, mcq_answer="a")
    restart_session(db, student, session_id)
    session = db.get(ExerciseSession, session_id)
    assert session is not None
    assert to_session_out(db, session, student).answered == 0


def test_racing_next_requests_keep_a_single_pending_attempt(db: Session) -> None:
    _, student, _session_id = published_session(db)
    assert student.id is not None
    exercise = db.exec(select(Exercise).order_by(col(Exercise.position))).first()
    assert exercise is not None
    other_request = _serve(db, student.id, exercise, 1, lambda: NOW)
    kept = _serve_once(db, student.id, exercise, 2, lambda: NOW, floor=0)
    assert kept.id == other_request.id
    pending = db.exec(select(Attempt).where(col(Attempt.answered_at).is_(None))).all()
    assert len(pending) == 1


def test_restart_without_any_new_answer_creates_no_empty_round(db: Session) -> None:
    _, student, session_id = published_session(db)
    answer_all(db, student, session_id, mcq_answer="a")
    restart_session(db, student, session_id)
    restart_session(db, student, session_id)
    again = restart_session(db, student, session_id)
    assert [r.number for r in again.previous_rounds] == [1]
    assert len(db.exec(select(SessionRound)).all()) == 1


def test_restart_of_a_never_answered_session_does_nothing(db: Session) -> None:
    _, student, session_id = published_session(db)
    restarted = restart_session(db, student, session_id)
    assert (restarted.answered, restarted.previous_rounds) == (0, [])
    assert db.exec(select(SessionRound)).all() == []


def test_session_overview_lists_the_exercises_of_the_round(db: Session) -> None:
    _, student, session_id = published_session(db)
    first = next_exercise(db, student, session_id)
    assert first.attempt_id is not None and first.exercise is not None
    submit_answer(db, student, first.attempt_id, correct_numeric_answer(db, first.attempt_id))
    overview = session_overview(db, student, session_id)
    assert (overview.total, overview.answered, overview.correct) == (2, 1, 1)
    assert overview.round_number == 1
    answered, pending = overview.items
    assert (answered.answered, answered.correct, answered.prompt) == (
        True,
        True,
        first.exercise.prompt,
    )
    assert (answered.answer, answered.expected, answered.explanation) != (None, None, None)
    assert (pending.answered, pending.prompt, pending.expected) == (False, None, None)


def test_session_overview_marks_the_pending_attempt(db: Session) -> None:
    _, student, session_id = published_session(db)
    served = next_exercise(db, student, session_id)
    overview = session_overview(db, student, session_id)
    assert [item.attempt_id for item in overview.items] == [served.attempt_id, None]
    assert [item.hints_used for item in overview.items] == [0, 0]


def test_session_overview_shows_an_mcq_answer_as_its_option_text(db: Session) -> None:
    _, student, session_id = published_session(db)
    first = next_exercise(db, student, session_id)
    assert first.attempt_id is not None
    submit_answer(db, student, first.attempt_id, correct_numeric_answer(db, first.attempt_id))
    second = next_exercise(db, student, session_id)
    assert second.attempt_id is not None
    attempt = db.get(Attempt, second.attempt_id)
    assert attempt is not None
    exercise = db.get(Exercise, attempt.exercise_id)
    assert exercise is not None
    instance = rebuild_instance(attempt, exercise)
    chosen = next(o for o in instance.options if o.id != instance.correct_option_id)
    submit_answer(db, student, second.attempt_id, chosen.id)
    items = session_overview(db, student, session_id).items
    (mcq,) = [item for item in items if item.position == 1]
    assert (mcq.answer, mcq.correct) == (chosen.text, False)


def test_session_overview_resets_after_a_restart(db: Session) -> None:
    _, student, session_id = published_session(db)
    first = next_exercise(db, student, session_id)
    assert first.attempt_id is not None
    submit_answer(db, student, first.attempt_id, correct_numeric_answer(db, first.attempt_id))
    restart_session(db, student, session_id)
    overview = session_overview(db, student, session_id)
    assert (overview.round_number, overview.answered, overview.correct) == (2, 0, 0)
    assert [(r.number, r.correct) for r in overview.previous_rounds] == [(1, 1)]
    assert [item.answered for item in overview.items] == [False, False]


def test_session_overview_is_empty_without_validated_exercises(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    created = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert created.id is not None
    (exercise,) = add_exercises(db, teacher, created.id, parse_templates([numeric_raw()]))
    update_session(db, teacher, created.id, SessionUpdateRequest(published=True))
    assert exercise.id is not None
    delete_exercise(db, teacher, exercise.id)
    overview = session_overview(db, student, created.id)
    assert (overview.total, overview.items) == (0, [])
