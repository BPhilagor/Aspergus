"""Tutor conversations, one per attempt (TUT-01)."""

from datetime import datetime
from typing import Final

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now

MAX_QUESTION_LENGTH: Final[int] = 1000


class TutorMessage(SQLModel, table=True):
    """A student question or a tutor reply about one attempt.

    Texts are stored as shown to the student (real names); only their
    sanitized form is ever sent to the model.
    """

    id: int | None = Field(default=None, primary_key=True)
    attempt_id: int = Field(foreign_key="attempt.id", index=True, ondelete="CASCADE")
    student_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    role: str
    content: str
    citations: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    model: str | None = None
    prompt_version: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
