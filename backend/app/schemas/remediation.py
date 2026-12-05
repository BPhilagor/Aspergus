"""Request and response schemas of remediation (REM-01..03)."""

from datetime import datetime
from typing import Final

from pydantic import BaseModel, Field

from app.llm.client import ChatMessage
from app.schemas.citation import CitationOut

MAX_REMEDIATION_SKILLS: Final[int] = 10


class RemediationRequest(BaseModel):
    """Skills the student chose to review, among those not mastered in the session."""

    skills: list[str] = Field(min_length=1, max_length=MAX_REMEDIATION_SKILLS)


class RemediationOut(BaseModel):
    """A review: reminder, cited excerpts and the private session to practise in."""

    id: int
    class_id: int
    session_id: int
    source_session_id: int
    skills: list[str]
    reminder: str | None
    sources: list[CitationOut]
    model: str | None
    exercise_count: int
    created_at: datetime
    sent_to_model: list[ChatMessage] = Field(
        default_factory=list, description="Only filled in the response that creates the review"
    )
