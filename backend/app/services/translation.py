"""Translation of course content by the model, stored once (TRL-01, D-66).

The first time a student opens a course written in another language, its
exercises, title and documents are translated and stored; later openings, and
the review copies of the same exercises, read the stored texts. Only texts are
translated: values, solutions and grading stay those of the original.
"""

import json
import logging
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Final, Self

from pydantic import model_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.privacy import Pseudonymizer
from app.llm.prompts import load_prompt
from app.llm.structured import complete_structured
from app.models.document import Document
from app.models.session import ExerciseSession
from app.models.translation import Translation, TranslationKind
from app.models.user import Language, User
from app.schemas.exercise import PLACEHOLDER_PATTERN
from app.schemas.translation import (
    DocumentChunkText,
    DocumentTextOut,
    TranslatedTexts,
    TranslationStatusOut,
)
from app.services.documents import get_visible_document, list_chunks
from app.services.exceptions import ExternalServiceError, NotFoundError
from app.services.exercise_engine import load_template
from app.services.privacy import class_pseudonymizer
from app.services.sessions import get_visible_session, session_texts
from app.services.solving import student_exercises
from app.services.translation_store import (
    needs_translation,
    source_hash,
    stored_texts,
    template_texts,
)

logger = logging.getLogger(__name__)

TRANSLATION_PROMPT: Final[str] = "translation"
TRANSLATION_TEMPERATURE: Final[float] = 0.1
TRANSLATION_MAX_TOKENS: Final[int] = 2000
MAX_PARALLEL_TRANSLATIONS: Final[int] = 4
"""Model calls run at the same time; each source is one call."""
PROMPT_EXAMPLES: Final[dict[str, str]] = {"a": "{a}", "total": "{total}"}
"""Placeholders quoted as examples in the prompt, kept as they are."""


@dataclass(frozen=True)
class _Source:
    """Texts translated and stored together."""

    kind: TranslationKind
    texts: list[str]
    language: Language


@dataclass(frozen=True)
class _ModelCall:
    """Client, model and privacy layer of a translation."""

    llm: LLMClient
    model: str
    privacy: Pseudonymizer


def _checked_schema(sources: list[str]) -> type[TranslatedTexts]:
    """Output schema that also checks the count and the placeholders of the texts.

    A failed check is fed back to the model by `complete_structured`.

    Args:
        sources: Texts sent for translation.

    Returns:
        A schema validating translations of exactly these texts.
    """
    expected = [sorted(PLACEHOLDER_PATTERN.findall(text)) for text in sources]

    class CheckedTexts(TranslatedTexts):
        @model_validator(mode="after")
        def _same_shape(self) -> Self:
            if len(self.texts) != len(sources):
                raise ValueError(f"Return exactly {len(sources)} texts, not {len(self.texts)}")
            for index, (text, placeholders) in enumerate(zip(self.texts, expected, strict=True)):
                if sorted(PLACEHOLDER_PATTERN.findall(text)) != placeholders:
                    raise ValueError(f"Text {index} must keep the placeholders {placeholders}")
            return self

    return CheckedTexts


def translate_texts(call: _ModelCall, texts: list[str], language: Language) -> list[str]:
    """Translate texts with the model, keeping their placeholders.

    Args:
        call: Client, model and privacy layer.
        texts: Texts to translate.
        language: Target language.

    Returns:
        The translations, in the same order, with real names restored.

    Raises:
        ExternalServiceError: If the model fails or keeps answering invalid output.
    """
    system = load_prompt(TRANSLATION_PROMPT).render(
        language=LANGUAGE_NAMES[language], **PROMPT_EXAMPLES
    )
    messages = [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=json.dumps({"texts": texts}, ensure_ascii=False)),
    ]
    result = complete_structured(
        call.llm,
        messages,
        _checked_schema(texts),
        call.model,
        call.privacy,
        temperature=TRANSLATION_TEMPERATURE,
        max_tokens=TRANSLATION_MAX_TOKENS,
    )
    return [call.privacy.reidentify(text) for text in result.value.texts]


def _missing(db: Session, sources: Iterable[_Source], language: Language) -> list[_Source]:
    """Sources in another language with no stored translation, without duplicates."""
    seen: set[str] = set()
    missing: list[_Source] = []
    for source in sources:
        key = source_hash(source.kind, source.texts)
        if source.language == language or key in seen:
            continue
        seen.add(key)
        if stored_texts(db, source.kind, source.texts, language) is None:
            missing.append(source)
    return missing


def _try_translate(call: _ModelCall, source: _Source, language: Language) -> list[str] | None:
    """Translate one source, or `None` when the model fails (the original is shown)."""
    try:
        return translate_texts(call, source.texts, language)
    except ExternalServiceError:
        logger.warning("Translation failed: kind=%s language=%s", source.kind, language)
        return None


def _store(
    db: Session, source: _Source, language: Language, texts: list[str], call: _ModelCall
) -> None:
    """Store a translation; one stored meanwhile by another request is kept."""
    db.add(
        Translation(
            kind=source.kind,
            source_hash=source_hash(source.kind, source.texts),
            target_language=language,
            texts=texts,
            model=call.model,
            prompt_version=load_prompt(TRANSLATION_PROMPT).label,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def _translate_missing(
    db: Session, call: _ModelCall, sources: list[_Source], language: Language
) -> int:
    """Translate and store the sources, several model calls at a time.

    Args:
        db: Database session, written from this thread only.
        call: Client, model and privacy layer.
        sources: Sources without a stored translation.
        language: Target language.

    Returns:
        How many sources could not be translated.
    """
    if not sources:
        return 0
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL_TRANSLATIONS) as pool:
        results = list(pool.map(lambda source: _try_translate(call, source, language), sources))
    for source, texts in zip(sources, results, strict=True):
        if texts is not None:
            _store(db, source, language, texts, call)
    failed = sum(1 for texts in results if texts is None)
    logger.info("Translated %d sources into %s, %d failed", len(sources) - failed, language, failed)
    return failed


def _session_sources(db: Session, session: ExerciseSession) -> list[_Source]:
    """Title, description and exercise texts of a session."""
    if session.id is None:
        raise ValueError("Session must be persisted")
    sources = [
        _Source(
            TranslationKind.SESSION,
            session_texts(session.title, session.description),
            session.language,
        )
    ]
    for exercise in student_exercises(db, session.id):
        template = load_template(exercise.template)
        sources.append(
            _Source(TranslationKind.EXERCISE, template_texts(template), template.language)
        )
    return sources


def _status(user: User, source: Language, missing: int, failed: int = 0) -> TranslationStatusOut:
    """Translation status of a course for the user."""
    return TranslationStatusOut(
        source_language=source,
        target_language=user.language,
        needed=needs_translation(user, source),
        missing=missing,
        failed=failed,
    )


def session_translation(db: Session, user: User, session_id: int) -> TranslationStatusOut:
    """Tell whether a session is shown translated and what is left to translate, with no model call.

    Args:
        db: Database session.
        user: Current user; teachers always read the original.
        session_id: Session identifier.

    Returns:
        The status.

    Raises:
        NotFoundError: If the session is not visible to the user.
    """
    session = get_visible_session(db, user, session_id)
    if not needs_translation(user, session.language):
        return _status(user, session.language, 0)
    return _status(
        user, session.language, len(_missing(db, _session_sources(db, session), user.language))
    )


def translate_session(
    db: Session, llm: LLMClient, settings: Settings, user: User, session_id: int
) -> TranslationStatusOut:
    """Translate and store what is missing of a session for the user's language.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings, for the translation model.
        user: Current user.
        session_id: Session identifier.

    Returns:
        The status after the translation; failed texts stay in the original.

    Raises:
        NotFoundError: If the session is not visible to the user.
    """
    session = get_visible_session(db, user, session_id)
    if not needs_translation(user, session.language):
        return _status(user, session.language, 0)
    missing = _missing(db, _session_sources(db, session), user.language)
    call = _ModelCall(
        llm, settings.llm_model_translation, class_pseudonymizer(db, session.class_id)
    )
    failed = _translate_missing(db, call, missing, user.language)
    return _status(user, session.language, failed, failed)


def _document_session(
    db: Session, user: User, document_id: int
) -> tuple[Document, ExerciseSession]:
    """A document the user may read, with its session."""
    document = get_visible_document(db, user, document_id)
    session = db.get(ExerciseSession, document.session_id)
    if session is None:
        raise NotFoundError("Session not found")
    return document, session


def _chunk_sources(db: Session, user: User, document_id: int, language: Language) -> list[_Source]:
    """One source per chunk of a document."""
    return [
        _Source(TranslationKind.CHUNK, [c.text], language)
        for c in list_chunks(db, user, document_id)
    ]


def document_text(db: Session, user: User, document_id: int, failed: int = 0) -> DocumentTextOut:
    """Return a course document as text, with the stored translations, with no model call.

    Args:
        db: Database session.
        user: Current user.
        document_id: Document identifier.
        failed: Chunks that failed in the translation just made, if any.

    Returns:
        The chunks, translated where a translation is stored.

    Raises:
        NotFoundError: If the document is not visible to the user.
    """
    document, session = _document_session(db, user, document_id)
    translate = needs_translation(user, session.language)
    chunks: list[DocumentChunkText] = []
    for chunk in list_chunks(db, user, document_id):
        stored = (
            stored_texts(db, TranslationKind.CHUNK, [chunk.text], user.language)
            if translate
            else None
        )
        text = stored[0] if stored else chunk.text
        chunks.append(
            DocumentChunkText(
                index=chunk.index, citation=chunk.citation, text=text, translated=bool(stored)
            )
        )
    missing = sum(1 for c in chunks if translate and not c.translated)
    status = _status(user, session.language, missing, failed)
    if document.id is None:
        raise ValueError("Document must be persisted")
    return DocumentTextOut(
        **status.model_dump(), document_id=document.id, title=document.title, chunks=chunks
    )


def translate_document(
    db: Session, llm: LLMClient, settings: Settings, user: User, document_id: int
) -> DocumentTextOut:
    """Translate and store the missing chunks of a document, then return it.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings, for the translation model.
        user: Current user.
        document_id: Document identifier.

    Returns:
        The document as text, translated where the model succeeded.

    Raises:
        NotFoundError: If the document is not visible to the user.
    """
    _, session = _document_session(db, user, document_id)
    if not needs_translation(user, session.language):
        return document_text(db, user, document_id)
    missing = _missing(db, _chunk_sources(db, user, document_id, session.language), user.language)
    call = _ModelCall(
        llm, settings.llm_model_translation, class_pseudonymizer(db, session.class_id)
    )
    failed = _translate_missing(db, call, missing, user.language)
    return document_text(db, user, document_id, failed)
