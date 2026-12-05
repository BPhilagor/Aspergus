"""Request and response schemas of the exercise generator (GEN-01..05)."""

from enum import StrEnum
from typing import Annotated, Final

from pydantic import BaseModel, Field, field_validator

from app.llm.client import ChatMessage
from app.models.user import Language
from app.schemas.citation import CitationOut
from app.schemas.exercise import MAX_DIFFICULTY, MIN_DIFFICULTY, SKILL_PATTERN, ExerciseType
from app.schemas.session import ExerciseOut

MAX_OBJECTIVES_LENGTH: Final[int] = 1000
MAX_GENERATED_EXERCISES: Final[int] = 10
DEFAULT_GENERATED_EXERCISES: Final[int] = 5
DEFAULT_GENERATED_DIFFICULTY: Final[int] = 2
MAX_TARGET_SKILLS: Final[int] = 5
MAX_SKILL_LENGTH: Final[int] = 80
GENERATED_TYPES: Final[tuple[ExerciseType, ...]] = (ExerciseType.NUMERIC, ExerciseType.MCQ)
"""Types the generator may produce: its format reference only describes these."""

SkillTag = Annotated[str, Field(pattern=SKILL_PATTERN, max_length=MAX_SKILL_LENGTH)]


class GenerationRequest(BaseModel):
    """What the teacher asks the generator for (GEN-01, GEN-05)."""

    objectives: str = Field(min_length=1, max_length=MAX_OBJECTIVES_LENGTH)
    skills: list[SkillTag] = Field(default_factory=list, max_length=MAX_TARGET_SKILLS)
    count: int = Field(default=DEFAULT_GENERATED_EXERCISES, ge=1, le=MAX_GENERATED_EXERCISES)
    difficulty: int = Field(
        default=DEFAULT_GENERATED_DIFFICULTY, ge=MIN_DIFFICULTY, le=MAX_DIFFICULTY
    )
    types: list[ExerciseType] = Field(
        default_factory=lambda: list(GENERATED_TYPES),
        min_length=1,
        max_length=len(GENERATED_TYPES),
    )
    language: Language | None = Field(
        default=None, description="Language of the exercises; defaults to the session language"
    )
    use_documents: bool = True

    @field_validator("types")
    @classmethod
    def _check_generated_types(cls, value: list[ExerciseType]) -> list[ExerciseType]:
        """Reject types the generator cannot produce (see `GENERATED_TYPES`)."""
        if unsupported := [t for t in value if t not in GENERATED_TYPES]:
            raise ValueError(f"the generator cannot produce {', '.join(unsupported)}")
        return value


class GeneratedBatch(BaseModel):
    """Structured output expected from the model: raw templates, checked one by one later.

    Templates stay raw here so that one invalid item does not force the model
    to regenerate the whole batch: the verifier handles items separately.
    """

    exercises: list[dict[str, object]] = Field(min_length=1, max_length=MAX_GENERATED_EXERCISES)


class IssueOut(BaseModel):
    """One problem found by the verifier, located inside the template."""

    loc: list[str | int]
    message: str


class RejectedExercise(BaseModel):
    """A generated template refused by the verifier, even after repair (GEN-02)."""

    index: int
    skill: str | None
    prompt: str | None
    issues: list[IssueOut]


class GenerationStage(StrEnum):
    """Step of a running generation, shown to the teacher while waiting."""

    WRITING = "writing"
    VERIFYING = "verifying"
    REPAIRING = "repairing"
    SAVING = "saving"


class GenerationProgress(BaseModel):
    """Progress of a running generation (``progress`` event of the stream)."""

    stage: GenerationStage
    tokens: int
    """Text pieces received from the model so far, about one token each."""


class GenerationOut(BaseModel):
    """Result of a generation run, for the teacher's review (GEN-04)."""

    id: int
    model: str
    prompt_version: str
    exercises: list[ExerciseOut]
    rejected: list[RejectedExercise]
    repaired: int
    sources: list[CitationOut]
    sent_to_model: list[ChatMessage]
