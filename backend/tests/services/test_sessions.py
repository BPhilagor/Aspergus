import random

import pytest
from sqlmodel import Session

from app.models.classroom import Classroom
from app.models.session import ExerciseOrigin
from app.models.user import Language, User, UserRole
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.exceptions import InvalidInputError, NotFoundError
from app.services.exercise_engine import TemplateError
from app.services.sessions import (
    add_exercises,
    approve_exercise,
    create_session,
    delete_exercise,
    get_visible_session,
    list_exercises,
    list_sessions,
    parse_templates,
    preview_exercise,
    to_session_out,
    update_session,
)
from app.services.solving import next_exercise, restart_session, submit_answer
from tests.factories import make_class, make_user, mcq_raw, numeric_raw


def new_session(db: Session, teacher: User, classroom: Classroom) -> int:
    assert classroom.id is not None
    request = SessionCreateRequest(title="Fractions", language=Language.FR)
    session = create_session(db, teacher, classroom.id, request)
    assert session.id is not None
    return session.id


def test_parse_templates_locates_errors_by_index() -> None:
    with pytest.raises(TemplateError) as info:
        parse_templates([numeric_raw(), numeric_raw(skill="Bad Skill"), "not an object"])
    locations = {issue.loc[:2] for issue in info.value.details}
    assert ("templates", 1) in locations
    assert ("templates", 2) in locations
    assert ("templates", 0) not in locations


def test_add_exercises_appends_in_order(db: Session) -> None:
    teacher, _, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    add_exercises(db, teacher, session_id, parse_templates([numeric_raw()]))
    add_exercises(db, teacher, session_id, parse_templates([mcq_raw(), numeric_raw()]))
    exercises = list_exercises(db, teacher, session_id)
    assert [e.position for e in exercises] == [0, 1, 2]
    assert [e.skill for e in exercises][:2] == ["fractions.addition", "fractions.comparison"]


def test_llm_exercises_need_validation(db: Session) -> None:
    teacher, _, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    templates = parse_templates([numeric_raw()])
    (exercise,) = add_exercises(db, teacher, session_id, templates, origin=ExerciseOrigin.LLM)
    assert not exercise.validated
    with pytest.raises(InvalidInputError):
        update_session(db, teacher, session_id, SessionUpdateRequest(published=True))


def test_students_only_see_published_sessions(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = new_session(db, teacher, classroom)
    assert list_sessions(db, student, classroom.id) == []
    with pytest.raises(NotFoundError):
        get_visible_session(db, student, session_id)

    add_exercises(db, teacher, session_id, parse_templates([numeric_raw()]))
    update_session(db, teacher, session_id, SessionUpdateRequest(published=True))
    visible = list_sessions(db, student, classroom.id)
    assert [s.id for s in visible] == [session_id]
    assert to_session_out(db, visible[0], student).exercise_count == 1

    (exercise,) = list_exercises(db, teacher, session_id)
    assert exercise.id is not None
    delete_exercise(db, teacher, exercise.id)
    assert list_sessions(db, student, classroom.id) == []


def test_other_teacher_cannot_touch_session(db: Session) -> None:
    teacher, _, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    intruder = make_user(db, "other@x.ch", UserRole.TEACHER)
    with pytest.raises(NotFoundError):
        update_session(db, intruder, session_id, SessionUpdateRequest(title="Hacked"))
    with pytest.raises(NotFoundError):
        add_exercises(db, intruder, session_id, parse_templates([numeric_raw()]))


def test_preview_includes_expected_answer(db: Session) -> None:
    teacher, _, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    (exercise,) = add_exercises(db, teacher, session_id, parse_templates([mcq_raw()]))
    assert exercise.id is not None
    preview = preview_exercise(db, teacher, exercise.id, random.Random(1))
    assert preview.expected == "1/2"
    assert {o.id for o in preview.exercise.options} == {"a", "b"}


def test_approve_exercise_validates_it_unchanged(db: Session) -> None:
    teacher, _, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    templates = parse_templates([numeric_raw()])
    (exercise,) = add_exercises(db, teacher, session_id, templates, origin=ExerciseOrigin.LLM)
    assert exercise.id is not None
    before = dict(exercise.template)
    approved = approve_exercise(db, teacher, exercise.id)
    assert approved.validated
    assert approved.template == before


def test_students_see_their_progress_in_a_session(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    add_exercises(db, teacher, session_id, parse_templates([mcq_raw(), mcq_raw()]))
    update_session(db, teacher, session_id, SessionUpdateRequest(published=True))
    served = next_exercise(db, student, session_id)
    assert served.attempt_id is not None
    submit_answer(db, student, served.attempt_id, "a")
    session = get_visible_session(db, student, session_id)
    assert to_session_out(db, session, student).answered == 1
    assert to_session_out(db, session, teacher).answered is None


def test_session_out_shows_the_round_and_the_best_score(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    session_id = new_session(db, teacher, classroom)
    add_exercises(db, teacher, session_id, parse_templates([mcq_raw(), mcq_raw()]))
    update_session(db, teacher, session_id, SessionUpdateRequest(published=True))
    served = next_exercise(db, student, session_id)
    assert served.attempt_id is not None
    submit_answer(db, student, served.attempt_id, "a")
    out = to_session_out(db, get_visible_session(db, student, session_id), student)
    assert (out.answered, out.round_number, out.best_correct) == (1, 1, 1)
    restart_session(db, student, session_id)
    again = to_session_out(db, get_visible_session(db, student, session_id), student)
    assert (again.answered, again.round_number, again.best_correct) == (0, 2, 1)
    assert (
        to_session_out(db, get_visible_session(db, teacher, session_id), teacher).round_number
        is None
    )


def test_sessions_are_listed_newest_first(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    first = new_session(db, teacher, classroom)
    second = new_session(db, teacher, classroom)
    for session_id in (first, second):
        add_exercises(db, teacher, session_id, parse_templates([numeric_raw()]))
        update_session(db, teacher, session_id, SessionUpdateRequest(published=True))
    assert [s.id for s in list_sessions(db, teacher, classroom.id)] == [second, first]
    assert [s.id for s in list_sessions(db, student, classroom.id)] == [second, first]
