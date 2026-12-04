from itertools import chain, repeat

import pytest
from sqlmodel import Session

from app.models.user import User, UserRole
from app.schemas.auth import RegisterRequest
from app.services.auth import register_user
from app.services.classes import (
    create_class,
    generate_join_code,
    get_class_for_user,
    join_class,
    list_classes,
    list_students,
)
from app.services.exceptions import ConflictError, NotFoundError, PermissionDeniedError


def make_user(db: Session, email: str, role: UserRole, name: str = "Name") -> User:
    request = RegisterRequest(email=email, password="password123", display_name=name, role=role)
    return register_user(db, request)


def test_generate_join_code_has_expected_shape() -> None:
    code = generate_join_code()
    assert len(code) == 6
    assert code.isupper() or code.isdigit()


def test_create_class_retries_on_code_collision(db: Session) -> None:
    teacher = make_user(db, "t@x.ch", UserRole.TEACHER)
    codes = chain(["AAAAAA", "AAAAAA"], repeat("BBBBBB"))
    first = create_class(db, teacher, "5A", code_generator=lambda: next(codes))
    second = create_class(db, teacher, "5B", code_generator=lambda: next(codes))
    assert (first.join_code, second.join_code) == ("AAAAAA", "BBBBBB")


def test_student_cannot_create_class(db: Session) -> None:
    student = make_user(db, "s@x.ch", UserRole.STUDENT)
    with pytest.raises(PermissionDeniedError):
        create_class(db, student, "Nope")


def test_join_flow_and_visibility(db: Session) -> None:
    teacher = make_user(db, "t@x.ch", UserRole.TEACHER)
    other_teacher = make_user(db, "t2@x.ch", UserRole.TEACHER)
    student = make_user(db, "s@x.ch", UserRole.STUDENT, "Zoe")
    outsider = make_user(db, "o@x.ch", UserRole.STUDENT)
    classroom = create_class(db, teacher, "5A")
    assert classroom.id is not None

    join_class(db, student, classroom.join_code.lower())
    with pytest.raises(ConflictError):
        join_class(db, student, classroom.join_code)

    assert [c.id for c in list_classes(db, student)] == [classroom.id]
    assert [s.display_name for s in list_students(db, teacher, classroom.id)] == ["Zoe"]
    assert get_class_for_user(db, student, classroom.id).id == classroom.id
    for intruder in (outsider, other_teacher):
        with pytest.raises(NotFoundError):
            get_class_for_user(db, intruder, classroom.id)
    with pytest.raises(NotFoundError):
        list_students(db, other_teacher, classroom.id)


def test_join_class_with_unknown_code_fails(db: Session) -> None:
    student = make_user(db, "s@x.ch", UserRole.STUDENT)
    with pytest.raises(NotFoundError):
        join_class(db, student, "ZZZZZZ")
