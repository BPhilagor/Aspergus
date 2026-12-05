import json

import pytest
from sqlmodel import Session

from app.services.assistant_pages import read_page, session_of_page
from app.services.exceptions import NotFoundError, PermissionDeniedError
from app.services.solving import next_exercise
from tests.factories import make_class, make_published_session, make_user, numeric_raw


def test_pages_show_what_the_user_may_see_without_solutions(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [numeric_raw()])
    next_exercise(db, student, session_id)

    classes = read_page(db, student, "/classes")
    assert classes["classes"] == [
        {
            "id": classroom.id,
            "name": classroom.name,
            "path": f"/classes/{classroom.id}",
            "sessions": [
                {
                    "id": session_id,
                    "title": "S",
                    "status": "not_done",
                    "path": f"/sessions/{session_id}",
                    "player_path": f"/sessions/{session_id}/play",
                    "skills_to_review": [],
                }
            ],
        }
    ]
    detail = read_page(db, student, f"/classes/{classroom.id}")
    assert detail["sessions"][0]["path"] == f"/sessions/{session_id}"  # type: ignore[index]
    assert "students" not in detail
    page = read_page(db, student, f"/sessions/{session_id}")
    assert page["skills_to_review"] == []
    progress = json.dumps(page)
    assert "solution" not in progress and "explanation" not in progress
    player = read_page(db, student, f"/sessions/{session_id}/play")
    assert (player["answered"], player["total"]) == (0, 1)

    editor = read_page(db, teacher, f"/sessions/{session_id}")
    assert editor["page"] == "session_detail"
    assert editor["exercises"][0]["skill"] == "fractions.addition"  # type: ignore[index]
    assert read_page(db, teacher, f"/classes/{classroom.id}")["join_code"] == classroom.join_code


def test_pages_enforce_access_rules(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [numeric_raw()])
    with pytest.raises(PermissionDeniedError):
        read_page(db, student, f"/sessions/{session_id}/edit")
    with pytest.raises(NotFoundError):
        read_page(db, make_user(db, "o@x.ch", teacher.role), f"/classes/{classroom.id}")
    with pytest.raises(NotFoundError):
        read_page(db, student, "/admin")


def test_session_of_page_only_for_session_pages() -> None:
    assert session_of_page("/sessions/3/edit") == 3
    assert session_of_page("/classes/3") is None
    assert session_of_page("/nowhere") is None
