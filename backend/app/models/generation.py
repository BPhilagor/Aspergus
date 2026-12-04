"""Runs of the exercise generator, kept for review and the feedback dataset (GEN, FB-02)."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now


class GenerationRun(SQLModel, table=True):
    """One call of the generator: what was asked, which model answered, what was kept.

    `request` holds the teacher's sanitized request; `rejected` lists the
    templates the verifier refused, with their issues.
    """

    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    teacher_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    model: str
    prompt_version: str
    request: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
    rejected: list[dict[str, Any]] = Field(sa_column=Column(JSON, nullable=False))
    created_count: int
    llm_calls: int
    created_at: datetime = Field(default_factory=utc_now)


class GeneratedTemplate(SQLModel, table=True):
    """The template exactly as accepted from the model, before any teacher edit.

    Kept for the feedback dataset (FB-02): the teacher's edited version is the
    correction, this one is the model output.
    """

    exercise_id: int = Field(foreign_key="exercise.id", primary_key=True, ondelete="CASCADE")
    generation_id: int = Field(foreign_key="generationrun.id", index=True, ondelete="CASCADE")
    template: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
