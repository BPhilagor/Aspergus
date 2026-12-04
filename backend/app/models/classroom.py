"""Classes and their student memberships."""

from datetime import datetime
from typing import Final

from sqlmodel import Field, SQLModel, UniqueConstraint

from app.core.clock import utc_now

MAX_CLASS_NAME_LENGTH: Final[int] = 120
JOIN_CODE_LENGTH: Final[int] = 6


class Classroom(SQLModel, table=True):
    """A class owned by a teacher. Students join it with its join code."""

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=MAX_CLASS_NAME_LENGTH)
    teacher_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    join_code: str = Field(index=True, unique=True, max_length=JOIN_CODE_LENGTH)
    created_at: datetime = Field(default_factory=utc_now)


class ClassMembership(SQLModel, table=True):
    """Membership of a student in a class."""

    __table_args__ = (UniqueConstraint("class_id", "student_id"),)

    id: int | None = Field(default=None, primary_key=True)
    class_id: int = Field(foreign_key="classroom.id", index=True, ondelete="CASCADE")
    student_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    joined_at: datetime = Field(default_factory=utc_now)
