"""Teacher feedback on AI outputs, the source of the open dataset (FB-01..03)."""

from datetime import datetime
from enum import StrEnum
from typing import Any, Final

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now

MAX_FEEDBACK_COMMENT_LENGTH: Final[int] = 2000


class FeedbackKind(StrEnum):
    """Which AI output is rated."""

    EXERCISE = "exercise"
    TUTOR_REPLY = "tutor_reply"


class Rating(StrEnum):
    """Thumbs up or down."""

    UP = "up"
    DOWN = "down"


class Feedback(SQLModel, table=True):
    """One teacher's rating of one AI output, with a snapshot of what was rated.

    `input` and `output` are pseudonymized at save time (FB-02), so the
    export never needs the live data again.
    """

    __table_args__ = (UniqueConstraint("teacher_id", "kind", "target_id"),)

    id: int | None = Field(default=None, primary_key=True)
    class_id: int = Field(foreign_key="classroom.id", index=True, ondelete="CASCADE")
    teacher_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    kind: FeedbackKind
    target_id: int
    rating: Rating
    comment: str = Field(default="", max_length=MAX_FEEDBACK_COMMENT_LENGTH)
    model: str | None = None
    prompt_version: str | None = None
    input: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
    output: Any = Field(sa_column=Column(JSON, nullable=False))
    correction: Any = Field(default=None, sa_column=Column(JSON, nullable=True))
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
