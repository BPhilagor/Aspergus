"""Response schemas for teacher documents."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentKind


class DocumentOut(BaseModel):
    """A document as listed to teachers and students."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    title: str
    filename: str
    kind: DocumentKind
    size_bytes: int
    created_at: datetime
    chunk_count: int = 0


class ChunkOut(BaseModel):
    """A citable chunk of a document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    index: int
    text: str
    citation: str = ""
