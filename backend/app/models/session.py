"""Exercise sessions, their exercises and student attempts."""

from datetime import datetime
from enum import StrEnum
from typing import Any, Final

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now
from app.models.user import Language

MAX_SESSION_TITLE_LENGTH: Final[int] = 120
MAX_SESSION_DESCRIPTION_LENGTH: Final[int] = 2000
MAX_ANSWER_LENGTH: Final[int] = 100
MAX_SKILL_LENGTH: Final[int] = 100


class ExerciseOrigin(StrEnum):
    """Who wrote an exercise (GEN-04)."""

    TEACHER = "teacher"
    LLM = "llm"


class ExerciseSession(SQLModel, table=True):
    """An ordered set of exercises published by a teacher to a class."""

    id: int | None = Field(default=None, primary_key=True)
    class_id: int = Field(foreign_key="classroom.id", index=True, ondelete="CASCADE")
    title: str = Field(max_length=MAX_SESSION_TITLE_LENGTH)
    description: str = Field(default="", max_length=MAX_SESSION_DESCRIPTION_LENGTH)
    language: Language
    published: bool = False
    created_at: datetime = Field(default_factory=utc_now)


class Exercise(SQLModel, table=True):
    """An exercise template inside a session (stored as validated JSON)."""

    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    position: int
    template: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
    skill: str = Field(index=True)
    origin: ExerciseOrigin = ExerciseOrigin.TEACHER
    validated: bool = True
    generation_id: int | None = Field(
        default=None, foreign_key="generationrun.id", index=True, ondelete="SET NULL"
    )
    created_at: datetime = Field(default_factory=utc_now)


class Attempt(SQLModel, table=True):
    """One instance served to a student, and their answer once given (SOLVE-04).

    The instance is reproduced from `seed`, so the exact same values and option
    order are used when the answer is checked.
    """

    id: int | None = Field(default=None, primary_key=True)
    student_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    exercise_id: int = Field(foreign_key="exercise.id", index=True, ondelete="CASCADE")
    session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    skill: str = Field(index=True)
    seed: int
    values: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
    answer: str | None = Field(default=None, max_length=MAX_ANSWER_LENGTH)
    correct: bool | None = None
    misconception: str | None = None
    hints_used: int = 0
    served_at: datetime = Field(default_factory=utc_now)
    answered_at: datetime | None = None


class SessionRound(SQLModel, table=True):
    """A student restarting a session: a new round begins (SOLVE-07).

    Attempts of the round are those with an id above `after_attempt_id`; earlier
    attempts stay in the statistics. Without any row, the first round starts at 0.
    """

    id: int | None = Field(default=None, primary_key=True)
    student_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    after_attempt_id: int
    started_at: datetime = Field(default_factory=utc_now)


class SessionSkill(SQLModel, table=True):
    """How many attempts a skill of a session needs to be validated (D-59).

    A row exists only when the teacher changed the default, which is the number
    of validated exercises of the skill in the session.
    """

    __table_args__ = (UniqueConstraint("session_id", "skill"),)

    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    skill: str = Field(max_length=MAX_SKILL_LENGTH)
    required: int
