"""Request and response schemas of teacher feedback (FB-01..03)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.feedback import MAX_FEEDBACK_COMMENT_LENGTH, FeedbackKind, Rating


class FeedbackRequest(BaseModel):
    """A rating of one AI output; sending it again replaces the previous one."""

    kind: FeedbackKind
    target_id: int
    rating: Rating
    comment: str = Field(default="", max_length=MAX_FEEDBACK_COMMENT_LENGTH)


class FeedbackOut(BaseModel):
    """A stored rating, as shown back to its teacher."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: FeedbackKind
    target_id: int
    rating: Rating
    comment: str
    updated_at: datetime


class TutorReplyReview(BaseModel):
    """A tutor reply with its question and exercise, for the teacher's review."""

    message_id: int
    student_name: str
    exercise_prompt: str
    question: str
    reply: str
    citations: list[str]
    model: str | None
    created_at: datetime
