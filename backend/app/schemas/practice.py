"""Schemas of the practice plan: a draft session built from the class results (STAT-05)."""

from typing import Final

from pydantic import BaseModel, Field

from app.llm.client import ChatMessage
from app.models.session import MAX_SESSION_TITLE_LENGTH
from app.models.user import Language
from app.schemas.exercise import MAX_DIFFICULTY, MIN_DIFFICULTY
from app.schemas.generation import MAX_OBJECTIVES_LENGTH, MAX_TARGET_SKILLS, SkillTag

MAX_RATIONALE_LENGTH: Final[int] = 600


class PracticePlan(BaseModel):
    """Structured output of the planner: what the practice session should train."""

    title: str = Field(min_length=1, max_length=MAX_SESSION_TITLE_LENGTH)
    objectives: str = Field(min_length=1, max_length=MAX_OBJECTIVES_LENGTH)
    skills: list[SkillTag] = Field(min_length=1, max_length=MAX_TARGET_SKILLS)
    difficulty: int = Field(ge=MIN_DIFFICULTY, le=MAX_DIFFICULTY)
    rationale: str = Field(min_length=1, max_length=MAX_RATIONALE_LENGTH)


class PracticePlanOut(PracticePlan):
    """The plan, the draft session created for it, and its provenance."""

    session_id: int
    language: Language
    source_session_id: int | None
    """Session whose results the plan is based on; `None` for the whole history."""
    model: str
    prompt_version: str
    sent_to_model: list[ChatMessage]
