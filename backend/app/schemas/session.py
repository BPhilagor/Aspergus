"""Request and response schemas for exercise sessions and exercises."""

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from app.models.session import (
    MAX_SESSION_DESCRIPTION_LENGTH,
    MAX_SESSION_TITLE_LENGTH,
    ExerciseOrigin,
)
from app.models.user import Language
from app.schemas.exercise import ExerciseTemplate, PublicExercise
from app.schemas.stats import SessionStatus

MAX_TEMPLATES_PER_REQUEST: Final[int] = 50


class SessionCreateRequest(BaseModel):
    """Payload to create a session in a class."""

    title: str = Field(min_length=1, max_length=MAX_SESSION_TITLE_LENGTH)
    description: str = Field(default="", max_length=MAX_SESSION_DESCRIPTION_LENGTH)
    language: Language


class SessionUpdateRequest(BaseModel):
    """Partial update of a session. Omitted fields are left unchanged."""

    title: str | None = Field(default=None, min_length=1, max_length=MAX_SESSION_TITLE_LENGTH)
    description: str | None = Field(default=None, max_length=MAX_SESSION_DESCRIPTION_LENGTH)
    language: Language | None = None
    published: bool | None = None


class SessionOut(BaseModel):
    """Public view of a session."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    title: str
    description: str
    language: Language
    published: bool
    exercise_count: int = 0
    answered: int | None = Field(
        default=None, description="Exercises the viewing student has answered (UI-06)"
    )
    round_number: int | None = Field(
        default=None, description="Round the viewing student is in, starting at 1 (SOLVE-07)"
    )
    best_correct: int | None = Field(
        default=None,
        description="Best number of correct answers in a single round of this student (SOLVE-07)",
    )
    status: SessionStatus | None = Field(
        default=None, description="Where the viewing student stands: not done, to review, done"
    )
    review_of: int | None = Field(
        default=None, description="Class session a review session was started from (REM-01)"
    )


class ExercisesCreateRequest(BaseModel):
    """Raw templates to add to a session (manual form or `.json` import).

    Templates are validated by the exercise engine, so errors come back with
    their index in the list, for example ``["templates", 2, "numeric", "skill"]``.
    """

    templates: list[object] = Field(min_length=1, max_length=MAX_TEMPLATES_PER_REQUEST)


class ExerciseUpdateRequest(BaseModel):
    """Replacement template for an exercise."""

    template: object


class ExerciseOut(BaseModel):
    """An exercise as seen by the teacher who owns it."""

    id: int
    session_id: int
    position: int
    origin: ExerciseOrigin
    validated: bool
    template: ExerciseTemplate


class ExercisePreview(BaseModel):
    """A sample instance shown to the teacher, with its solution (SES-05)."""

    exercise: PublicExercise
    hints: list[str]
    explanation: str
    expected: str
