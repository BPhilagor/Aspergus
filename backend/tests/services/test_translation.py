import json
from pathlib import Path

from sqlmodel import Session, select

from app.core.config import LLMCacheMode, Settings
from app.llm.client import LLMClient, ResponseCache
from app.models.session import ExerciseSession
from app.models.translation import Translation
from app.models.user import Language, User
from app.schemas.exercise import McqTemplate
from app.services.documents import UploadedFile, upload_document
from app.services.exercise_engine import load_template
from app.services.sessions import to_session_out
from app.services.solving import next_exercise
from app.services.translation import (
    document_text,
    session_translation,
    translate_document,
    translate_session,
)
from app.services.translation_store import apply_texts, template_localizer, template_texts
from tests.factories import make_class, make_published_session, mcq_raw, numeric_raw

SETTINGS = Settings(llm_model_translation="apertus-translation-test")
PREFIX = "[en] "


class TranslatingTransport:
    """Answers each request from its own content, so parallel calls stay deterministic."""

    def __init__(self, *, keep_placeholders: bool = True) -> None:
        self.keep_placeholders = keep_placeholders
        self.payloads: list[dict[str, object]] = []

    def send(self, payload: dict[str, object]) -> str:
        self.payloads.append(payload)
        messages = payload["messages"]
        assert isinstance(messages, list)
        texts = json.loads(messages[1]["content"])["texts"]
        translated = [
            PREFIX + (t if self.keep_placeholders else t.replace("{", "(")) for t in texts
        ]
        return json.dumps({"texts": translated})

    def stream(self, payload: dict[str, object]) -> object:
        raise NotImplementedError


def translating_client(**options: bool) -> tuple[LLMClient, TranslatingTransport]:
    transport = TranslatingTransport(**options)
    cache = ResponseCache(Path("/nonexistent"), LLMCacheMode.OFF)
    client = LLMClient(transport, cache, 0, backoff_seconds=0, sleep=lambda _: None)  # type: ignore[arg-type]
    return client, transport


def english_student(db: Session) -> tuple[User, User, int]:
    """A German session (one German and one French exercise) and an English-speaking student."""
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    student.language = Language.EN
    db.add(student)
    db.commit()
    session_id = make_published_session(db, teacher, classroom.id, [mcq_raw(), numeric_raw()])
    return teacher, student, session_id


def test_translated_texts_replace_only_the_texts_of_a_template() -> None:
    template = load_template(mcq_raw())
    texts = template_texts(template)
    assert texts == ["Welche Zahl ist grösser?", template.explanation, "1/2", "1/3"]

    translated = apply_texts(template, [PREFIX + t for t in texts])

    assert isinstance(translated, McqTemplate)
    assert translated.prompt == PREFIX + "Welche Zahl ist grösser?"
    assert [o.text for o in translated.options] == [PREFIX + "1/2", PREFIX + "1/3"]
    assert [o.correct for o in translated.options] == [True, False]
    assert translated.language == template.language


def test_a_session_is_translated_once_then_served_in_the_student_language(db: Session) -> None:
    teacher, student, session_id = english_student(db)
    status = session_translation(db, student, session_id)
    assert (status.needed, status.missing, status.target_language) == (True, 3, Language.EN)
    assert not session_translation(db, teacher, session_id).needed

    llm, transport = translating_client()
    done = translate_session(db, llm, SETTINGS, student, session_id)

    assert (done.missing, done.failed, len(transport.payloads)) == (0, 0, 3)
    assert session_translation(db, student, session_id).missing == 0
    translate_session(db, llm, SETTINGS, student, session_id)
    assert len(transport.payloads) == 3
    served = next_exercise(db, student, session_id).exercise
    assert served is not None and served.prompt.startswith(PREFIX)
    assert "{" not in served.prompt
    session = db.get(ExerciseSession, session_id)
    assert session is not None
    assert to_session_out(db, session, student).title == PREFIX + "S"
    assert to_session_out(db, session, teacher).title == "S"
    rows = db.exec(select(Translation)).all()
    assert {r.model for r in rows} == {"apertus-translation-test"}


def test_a_translation_losing_placeholders_is_rejected_and_the_original_kept(
    db: Session,
) -> None:
    _, student, session_id = english_student(db)
    llm, transport = translating_client(keep_placeholders=False)

    done = translate_session(db, llm, SETTINGS, student, session_id)

    assert (done.missing, done.failed) == (1, 1)
    assert "{a}" in json.dumps(transport.payloads[-1], ensure_ascii=False)
    assert "keep the placeholders" in json.dumps(transport.payloads[-1])
    numeric = load_template(numeric_raw())
    assert template_localizer(db, student)(numeric) == numeric
    assert len(db.exec(select(Translation)).all()) == 2


def test_a_document_is_read_as_text_and_translated_on_first_opening(
    db: Session, tmp_path: Path
) -> None:
    teacher, student, session_id = english_student(db)
    course = UploadedFile("cours.txt", "Ein grösserer Nenner gibt kleinere Teile.".encode())
    document = upload_document(db, teacher, session_id, course, tmp_path)
    assert document.id is not None

    before = document_text(db, student, document.id)
    assert (before.needed, before.missing, before.chunks[0].translated) == (True, 1, False)
    llm, _ = translating_client()
    after = translate_document(db, llm, SETTINGS, student, document.id)

    assert after.missing == 0
    assert after.chunks[0].text == PREFIX + "Ein grösserer Nenner gibt kleinere Teile."
    assert after.chunks[0].citation == f"doc:{document.id}#0"
    assert document_text(db, teacher, document.id).chunks[0].translated is False
