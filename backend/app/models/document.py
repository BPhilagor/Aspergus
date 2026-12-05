"""Teacher documents and their text chunks (DOC-01..03)."""

from datetime import datetime
from enum import StrEnum
from typing import Final

from sqlmodel import Field, SQLModel

from app.core.clock import utc_now

MAX_DOCUMENT_TITLE_LENGTH: Final[int] = 200


class DocumentKind(StrEnum):
    """Accepted document formats."""

    PDF = "pdf"
    MARKDOWN = "md"
    TEXT = "txt"


class Document(SQLModel, table=True):
    """A course document uploaded by a teacher to a session.

    The file is stored under a random name; the uploaded file name is only
    kept, sanitized, for display.
    """

    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="exercisesession.id", index=True, ondelete="CASCADE")
    title: str = Field(max_length=MAX_DOCUMENT_TITLE_LENGTH)
    filename: str = Field(max_length=MAX_DOCUMENT_TITLE_LENGTH)
    stored_name: str = Field(unique=True)
    kind: DocumentKind
    size_bytes: int
    created_at: datetime = Field(default_factory=utc_now)


class DocumentChunk(SQLModel, table=True):
    """A paragraph-sized piece of a document, cited as ``[doc:<document_id>#<index>]``."""

    id: int | None = Field(default=None, primary_key=True)
    document_id: int = Field(foreign_key="document.id", index=True, ondelete="CASCADE")
    index: int
    text: str
