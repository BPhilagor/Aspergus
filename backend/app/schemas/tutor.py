"""Request and response schemas for the tutor."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.llm.client import ChatMessage
from app.models.tutor import MAX_QUESTION_LENGTH


class TutorQuestion(BaseModel):
    """A student's question to the tutor."""

    question: str = Field(min_length=1, max_length=MAX_QUESTION_LENGTH)


class CitationOut(BaseModel):
    """A course excerpt cited by the tutor (TUT-03, DOC-05)."""

    citation: str
    document_id: int
    document_title: str
    index: int
    text: str


class TutorMessageOut(BaseModel):
    """One message of the tutor conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    citations: list[str]
    model: str | None
    created_at: datetime


class TutorReply(BaseModel):
    """The tutor's answer, its sources and what was sent to the model (PRIV-03)."""

    message: TutorMessageOut
    sources: list[CitationOut]
    sent_to_model: list[ChatMessage]


class TutorDelta(BaseModel):
    """A piece of a streamed tutor reply, ready to display (TUT-05)."""

    text: str
