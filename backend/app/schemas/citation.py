"""Course excerpts cited by a model reply."""

from pydantic import BaseModel


class CitationOut(BaseModel):
    """A course excerpt cited by the assistant or a reminder (TUT-03, DOC-05)."""

    citation: str
    document_id: int
    document_title: str
    index: int
    text: str
