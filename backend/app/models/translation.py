"""Stored translations of course content, made once by the model and reused (TRL-01)."""

from datetime import datetime
from enum import StrEnum
from typing import Final

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now
from app.models.user import Language

SOURCE_HASH_LENGTH: Final[int] = 64
"""Length of a SHA-256 hex digest."""


class TranslationKind(StrEnum):
    """What a translation holds; the texts and their order depend on it."""

    EXERCISE = "exercise"
    """Prompt, explanation, hints and option texts of an exercise template."""

    CHUNK = "chunk"
    """One chunk of a course document."""

    SESSION = "session"
    """Title and description of a session."""


class Translation(SQLModel, table=True):
    """The texts of one source, translated into one language.

    Keyed by a hash of the source texts, not by row id: the copies of an
    exercise made for reviews reuse the translation, and an edited source gets
    a new one.
    """

    __table_args__ = (UniqueConstraint("kind", "source_hash", "target_language"),)

    id: int | None = Field(default=None, primary_key=True)
    kind: TranslationKind
    source_hash: str = Field(max_length=SOURCE_HASH_LENGTH, index=True)
    target_language: Language
    texts: list[str] = Field(sa_column=Column(JSON, nullable=False))
    model: str
    prompt_version: str
    created_at: datetime = Field(default_factory=utc_now)
