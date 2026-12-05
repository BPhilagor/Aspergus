"""Builders shared by tests."""

from typing import Any

from sqlmodel import Session

from app.models.classroom import Classroom
from app.models.user import Language, User, UserRole
from app.schemas.auth import RegisterRequest
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.auth import register_user
from app.services.classes import create_class, join_class
from app.services.sessions import add_exercises, create_session, parse_templates, update_session

PASSWORD = "password123"


def numeric_raw(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "type": "numeric",
        "skill": "fractions.addition",
        "difficulty": 2,
        "language": "fr",
        "prompt": "Calcule {a}/{b} + {c}/{d}.",
        "params": {
            "a": {"kind": "int", "min": 1, "max": 9},
            "b": {"kind": "int", "min": 2, "max": 9},
            "c": {"kind": "int", "min": 1, "max": 9},
            "d": {"kind": "int", "min": 2, "max": 9},
        },
        "derived": {"common": "b*d"},
        "constraints": ["b != d"],
        "solution": {"expr": "a/b + c/d", "tolerance": 0.01},
        "hints": ["Le dénominateur commun peut être {common}."],
        "explanation": "On met au même dénominateur.",
    }
    raw.update(overrides)
    return raw


def mcq_raw() -> dict[str, Any]:
    return {
        "type": "mcq",
        "skill": "fractions.comparison",
        "difficulty": 1,
        "language": "de",
        "prompt": "Welche Zahl ist grösser?",
        "options": [
            {"id": "a", "text": "1/2", "correct": True},
            {"id": "b", "text": "1/3", "misconception": "fractions.bigger_denominator"},
        ],
        "explanation": "Ein grösserer Nenner bedeutet kleinere Teile.",
    }


def make_user(db: Session, email: str, role: UserRole, name: str = "Name") -> User:
    request = RegisterRequest(email=email, password=PASSWORD, display_name=name, role=role)
    return register_user(db, request)


def make_class(db: Session) -> tuple[User, User, Classroom]:
    """Create a teacher, a class and a student member of it."""
    teacher = make_user(db, "teacher@x.ch", UserRole.TEACHER)
    student = make_user(db, "student@x.ch", UserRole.STUDENT)
    classroom = create_class(db, teacher, "5A")
    join_class(db, student, classroom.join_code)
    return teacher, student, classroom


def make_published_session(
    db: Session, teacher: User, class_id: int, raws: list[dict[str, Any]], title: str = "S"
) -> int:
    """Create a published session holding the given raw templates; return its id."""
    session = create_session(
        db, teacher, class_id, SessionCreateRequest(title=title, language=Language.DE)
    )
    assert session.id is not None
    add_exercises(db, teacher, session.id, parse_templates(raws))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    return session.id
