"""Conversations with the global assistant (AST-01, D-60).

One user has a current conversation; starting a new one keeps the old messages,
so teachers can still review the replies given during an exercise (TUT-06).
"""

from datetime import datetime
from enum import StrEnum
from typing import Final

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.core.clock import utc_now

MAX_MESSAGE_LENGTH: Final[int] = 1000
MAX_PAGE_PATH_LENGTH: Final[int] = 200


class AssistantRole(StrEnum):
    """Author of an assistant message."""

    USER = "user"
    ASSISTANT = "assistant"


class AssistantConversation(SQLModel, table=True):
    """A conversation of one user with the assistant; the latest is the current one."""

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utc_now)


class AssistantMessage(SQLModel, table=True):
    """A user message or an assistant reply.

    Texts are stored as shown to the user (real names); only their sanitized
    form is ever sent to the model. `attempt_id` is set when the message was
    written next to an exercise, so the reply follows the tutor rules.
    """

    id: int | None = Field(default=None, primary_key=True)
    conversation_id: int = Field(
        foreign_key="assistantconversation.id", index=True, ondelete="CASCADE"
    )
    user_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    role: str
    content: str
    page_path: str = Field(max_length=MAX_PAGE_PATH_LENGTH)
    attempt_id: int | None = Field(
        default=None, foreign_key="attempt.id", index=True, ondelete="CASCADE"
    )
    citations: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    actions: list[dict[str, object]] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
    model: str | None = None
    prompt_version: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
