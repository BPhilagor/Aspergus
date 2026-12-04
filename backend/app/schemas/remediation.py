"""Response schema of remediation (REM-01..03)."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.llm.client import ChatMessage
from app.schemas.tutor import CitationOut


class RemediationOut(BaseModel):
    """A review: reminder, cited excerpts and the private session to practise in."""

    id: int
    class_id: int
    session_id: int
    skills: list[str]
    reminder: str | None
    sources: list[CitationOut]
    model: str | None
    exercise_count: int
    created_at: datetime
    sent_to_model: list[ChatMessage] = Field(
        default_factory=list, description="Only filled in the response that creates the review"
    )
