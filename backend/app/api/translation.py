"""Course translation endpoints: status and on-demand translation (TRL-01, D-66).

The client first reads the status, which needs no model; only when texts are
missing does it ask for the translation, and tells the user it is under way.
"""

from fastapi import APIRouter

from app.api.deps import LLM, AppSettings, CurrentUser, DbSession
from app.schemas.translation import DocumentTextOut, TranslationStatusOut
from app.services import translation as translation_service

router = APIRouter(tags=["translation"])


@router.get("/sessions/{session_id}/translation")
def session_translation(session_id: int, db: DbSession, user: CurrentUser) -> TranslationStatusOut:
    """Tell whether the session is shown in the user's language and what is left to translate."""
    return translation_service.session_translation(db, user, session_id)


@router.post("/sessions/{session_id}/translation")
def translate_session(
    session_id: int, db: DbSession, user: CurrentUser, settings: AppSettings, llm: LLM
) -> TranslationStatusOut:
    """Translate and store the missing texts of a session (title, exercises)."""
    return translation_service.translate_session(db, llm, settings, user, session_id)


@router.get("/documents/{document_id}/text")
def document_text(document_id: int, db: DbSession, user: CurrentUser) -> DocumentTextOut:
    """Return a course document as text, with the translations already stored."""
    return translation_service.document_text(db, user, document_id)


@router.post("/documents/{document_id}/translation")
def translate_document(
    document_id: int, db: DbSession, user: CurrentUser, settings: AppSettings, llm: LLM
) -> DocumentTextOut:
    """Translate and store the missing chunks of a document, then return it as text."""
    return translation_service.translate_document(db, llm, settings, user, document_id)
