"""Schemas of course translation (TRL-01, D-66)."""

from pydantic import BaseModel

from app.models.user import Language


class TranslatedTexts(BaseModel):
    """Structured output of the translation model: the texts, in the order given."""

    texts: list[str]


class TranslationStatusOut(BaseModel):
    """Whether a course is shown to the student in their language, and what is left."""

    source_language: Language
    target_language: Language
    needed: bool
    """The student reads this course in another language than it was written in."""
    missing: int
    """Texts not translated yet; the first opening translates them."""
    failed: int = 0
    """Texts the model could not translate this time; they stay in the original."""


class DocumentChunkText(BaseModel):
    """One chunk of a course document, as the student reads it."""

    index: int
    citation: str
    text: str
    translated: bool


class DocumentTextOut(TranslationStatusOut):
    """A course document as text, translated when the student reads another language."""

    document_id: int
    title: str
    chunks: list[DocumentChunkText]
