"""Personal review sessions built from a student's weak skills (REM-01..03)."""

from datetime import datetime

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now


class Remediation(SQLModel, table=True):
    """A theory reminder and a private session of targeted exercises for one student.

    It is started from one class session, on skills the student chose among those
    not yet mastered there (REM-01, D-58).

    The session is a regular `ExerciseSession`, visible only to this student,
    so its attempts update mastery like any other (REM-03).
    """

    id: int | None = Field(default=None, primary_key=True)
    class_id: int = Field(foreign_key="classroom.id", index=True, ondelete="CASCADE")
    student_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    session_id: int = Field(
        foreign_key="exercisesession.id", unique=True, index=True, ondelete="CASCADE"
    )
    source_session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    """Class session the review was started from; its documents and progress are shared."""
    skills: list[str] = Field(sa_column=Column(JSON, nullable=False))
    reminder: str | None = None
    citations: list[str] = Field(sa_column=Column(JSON, nullable=False))
    model: str | None = None
    prompt_version: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
