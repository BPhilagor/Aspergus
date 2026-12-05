"""Builds the privacy layer for a class (PRIV-01, D-15).

Every service that sends class data to a model must use `class_pseudonymizer`.
"""

from typing import Final

from sqlmodel import Session, col, select

from app.llm.privacy import Pseudonymizer, pseudonym_for
from app.models.classroom import ClassMembership, Classroom
from app.models.user import User, UserRole
from app.services.classes import list_classes

TEACHER_PSEUDONYM: Final[str] = "Teacher"


def class_pseudonymizer(db: Session, class_id: int) -> Pseudonymizer:
    """Create a pseudonymizer covering the teacher and every student of a class.

    Args:
        db: Database session.
        class_id: Class identifier.

    Returns:
        A pseudonymizer mapping display names to ``Student_<id>`` / ``Teacher``.
    """
    return Pseudonymizer(_class_names(db, class_id))


def user_pseudonymizer(db: Session, user: User) -> Pseudonymizer:
    """Create a pseudonymizer covering every class of a user, for the assistant.

    Args:
        db: Database session.
        user: Current user, teacher or student.

    Returns:
        A pseudonymizer for the user and every person of their classes.
    """
    names: dict[str, str] = {}
    for classroom in list_classes(db, user):
        if classroom.id is not None:
            names |= _class_names(db, classroom.id)
    if user.id is not None and user.display_name not in names:
        names[user.display_name] = (
            TEACHER_PSEUDONYM if user.role == UserRole.TEACHER else pseudonym_for(user.id)
        )
    return Pseudonymizer(names)


def _class_names(db: Session, class_id: int) -> dict[str, str]:
    """Map the display names of a class to their pseudonyms.

    Args:
        db: Database session.
        class_id: Class identifier.

    Returns:
        Display name to ``Student_<id>`` / ``Teacher``.
    """
    names: dict[str, str] = {}
    classroom = db.get(Classroom, class_id)
    teacher = db.get(User, classroom.teacher_id) if classroom else None
    if teacher is not None:
        names[teacher.display_name] = TEACHER_PSEUDONYM
    students = db.exec(
        select(User)
        .join(ClassMembership, col(ClassMembership.student_id) == col(User.id))
        .where(ClassMembership.class_id == class_id)
    ).all()
    for student in students:
        if student.id is not None:
            names[student.display_name] = pseudonym_for(student.id)
    return names
