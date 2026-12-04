"""Classes, join codes and membership checks (CLS-01..04)."""

import logging
import secrets
from collections.abc import Callable
from typing import Final

from sqlmodel import Session, col, select

from app.models.classroom import JOIN_CODE_LENGTH, ClassMembership, Classroom
from app.models.user import User, UserRole
from app.schemas.classroom import ClassOut
from app.services.auth import ensure_role
from app.services.exceptions import ConflictError, ErrorCode, NotFoundError

logger = logging.getLogger(__name__)

# Upper-case letters and digits without look-alikes (0/O, 1/I/L).
JOIN_CODE_ALPHABET: Final[str] = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
MAX_JOIN_CODE_ATTEMPTS: Final[int] = 20

CodeGenerator = Callable[[], str]


def generate_join_code() -> str:
    """Generate a random, human-friendly join code.

    Returns:
        A code of `JOIN_CODE_LENGTH` characters from `JOIN_CODE_ALPHABET`.
    """
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(JOIN_CODE_LENGTH))


def _code_exists(db: Session, code: str) -> bool:
    """Tell whether a join code is already used.

    Args:
        db: Database session.
        code: Candidate join code.

    Returns:
        True if a class already uses this code.
    """
    return db.exec(select(Classroom).where(Classroom.join_code == code)).first() is not None


def create_class(
    db: Session, teacher: User, name: str, code_generator: CodeGenerator = generate_join_code
) -> Classroom:
    """Create a class owned by a teacher, with a unique join code.

    Args:
        db: Database session.
        teacher: Current user; must be a teacher.
        name: Name of the class.
        code_generator: Source of candidate codes, injected for tests.

    Returns:
        The persisted class.

    Raises:
        PermissionDeniedError: If the user is not a teacher.
        RuntimeError: If no unique code could be generated.
    """
    ensure_role(teacher, UserRole.TEACHER)
    if teacher.id is None:
        raise ValueError("Teacher must be persisted")
    for _ in range(MAX_JOIN_CODE_ATTEMPTS):
        code = code_generator()
        if not _code_exists(db, code):
            classroom = Classroom(name=name.strip(), teacher_id=teacher.id, join_code=code)
            db.add(classroom)
            db.commit()
            db.refresh(classroom)
            logger.info("Created class id=%s teacher_id=%s", classroom.id, teacher.id)
            return classroom
    raise RuntimeError("Could not generate a unique join code")


def join_class(db: Session, student: User, join_code: str) -> Classroom:
    """Add a student to the class matching a join code.

    Args:
        db: Database session.
        student: Current user; must be a student.
        join_code: Code given by the teacher (case-insensitive).

    Returns:
        The joined class.

    Raises:
        PermissionDeniedError: If the user is not a student.
        NotFoundError: If no class has this code.
        ConflictError: If the student is already a member.
    """
    ensure_role(student, UserRole.STUDENT)
    code = join_code.strip().upper()
    classroom = db.exec(select(Classroom).where(Classroom.join_code == code)).first()
    if classroom is None or classroom.id is None or student.id is None:
        raise NotFoundError("No class matches this code", ErrorCode.INVALID_JOIN_CODE)
    if is_member(db, classroom.id, student.id):
        raise ConflictError("Already a member of this class", ErrorCode.ALREADY_MEMBER)
    db.add(ClassMembership(class_id=classroom.id, student_id=student.id))
    db.commit()
    logger.info("Student id=%s joined class id=%s", student.id, classroom.id)
    return classroom


def is_member(db: Session, class_id: int, student_id: int) -> bool:
    """Tell whether a student belongs to a class.

    Args:
        db: Database session.
        class_id: Class identifier.
        student_id: Student identifier.

    Returns:
        True if the membership exists.
    """
    statement = select(ClassMembership).where(
        ClassMembership.class_id == class_id, ClassMembership.student_id == student_id
    )
    return db.exec(statement).first() is not None


def list_classes(db: Session, user: User) -> list[Classroom]:
    """List the classes a user owns (teacher) or belongs to (student).

    Args:
        db: Database session.
        user: Current user.

    Returns:
        The visible classes, oldest first.
    """
    if user.role == UserRole.TEACHER:
        statement = select(Classroom).where(Classroom.teacher_id == user.id)
    else:
        statement = (
            select(Classroom)
            .join(ClassMembership, col(ClassMembership.class_id) == col(Classroom.id))
            .where(ClassMembership.student_id == user.id)
        )
    return list(db.exec(statement.order_by(col(Classroom.id))).all())


def get_class_for_user(db: Session, user: User, class_id: int) -> Classroom:
    """Return a class if the user owns it or belongs to it (CLS-04).

    Args:
        db: Database session.
        user: Current user.
        class_id: Requested class.

    Returns:
        The class.

    Raises:
        NotFoundError: If the class does not exist or is not visible to the user.
            Hidden classes are reported as missing to avoid leaking their existence.
    """
    classroom = db.get(Classroom, class_id)
    if classroom is None or user.id is None:
        raise NotFoundError("Class not found")
    is_owner = user.role == UserRole.TEACHER and classroom.teacher_id == user.id
    if not is_owner and not (user.role == UserRole.STUDENT and is_member(db, class_id, user.id)):
        raise NotFoundError("Class not found")
    return classroom


def get_owned_class(db: Session, teacher: User, class_id: int) -> Classroom:
    """Return a class only if the user is its teacher.

    Args:
        db: Database session.
        teacher: Current user.
        class_id: Requested class.

    Returns:
        The class.

    Raises:
        PermissionDeniedError: If the user is not a teacher.
        NotFoundError: If the class does not exist or belongs to another teacher.
    """
    ensure_role(teacher, UserRole.TEACHER)
    classroom = db.get(Classroom, class_id)
    if classroom is None or classroom.teacher_id != teacher.id:
        raise NotFoundError("Class not found")
    return classroom


def list_students(db: Session, teacher: User, class_id: int) -> list[User]:
    """List the students of a class owned by the teacher (CLS-03).

    Args:
        db: Database session.
        teacher: Current user; must own the class.
        class_id: Class identifier.

    Returns:
        The students, sorted by display name.
    """
    get_owned_class(db, teacher, class_id)
    statement = (
        select(User)
        .join(ClassMembership, col(ClassMembership.student_id) == col(User.id))
        .where(ClassMembership.class_id == class_id)
        .order_by(col(User.display_name))
    )
    return list(db.exec(statement).all())


def to_class_out(classroom: Classroom, viewer: User) -> ClassOut:
    """Build the public view of a class, hiding the join code from students.

    Args:
        classroom: Class to expose.
        viewer: Current user.

    Returns:
        The response schema.
    """
    out = ClassOut.model_validate(classroom)
    if classroom.teacher_id != viewer.id:
        out.join_code = None
    return out
