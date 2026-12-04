import json
from pathlib import Path

from sqlmodel import Session

from app.core.config import Settings
from app.models.user import Language
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.schemas.tutor import TutorDelta, TutorReply
from app.services.documents import UploadedFile, upload_document
from app.services.sessions import add_exercises, create_session, parse_templates, update_session
from app.services.solving import next_exercise, submit_answer
from app.services.tutor import (
    REDACTED,
    ask_tutor,
    list_messages,
    redact_solution,
    split_safe,
    start_tutor_stream,
)
from tests.factories import make_class, numeric_raw
from tests.llm.fakes import fake_client

SETTINGS = Settings(llm_model_chat="apertus-chat-test")
COURSE = (
    "Pour additionner deux fractions, on cherche un dénominateur commun.\n\n"
    "Les triangles ont trois côtés."
)
# 3/4 + 1/8 = 0.875, fixed values so the solution is known.
FIXED = numeric_raw(
    params={
        "a": {"kind": "choice", "values": [3]},
        "b": {"kind": "choice", "values": [4]},
        "c": {"kind": "choice", "values": [1]},
        "d": {"kind": "choice", "values": [8]},
    },
)


def setup(db: Session, tmp_path: Path):  # type: ignore[no-untyped-def]
    teacher, student, classroom = make_class(db)
    student.display_name = "Léa Müller"
    student.language = Language.DE
    db.add(student)
    db.commit()
    assert classroom.id is not None
    upload_document(db, teacher, classroom.id, UploadedFile("cours.txt", COURSE.encode()), tmp_path)
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    add_exercises(db, teacher, session.id, parse_templates([FIXED]))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    attempt_id = next_exercise(db, student, session.id).attempt_id
    assert attempt_id is not None
    return student, attempt_id


def test_redact_solution_hides_only_the_solution() -> None:
    text = "Is it 0.875 or 0,875 or 7/8? Look at 4 and 8."
    assert (
        redact_solution(text, 0.875)
        == f"Is it {REDACTED} or {REDACTED} or {REDACTED}? Look at 4 and 8."
    )
    assert redact_solution(text, None) == text


def test_pending_tutor_never_sees_or_reveals_the_solution(db: Session, tmp_path: Path) -> None:
    student, attempt_id = setup(db, tmp_path)
    reply = "Léa, schau [doc:1#0]. Die Antwort ist 0,875. Falsch: [doc:9#9]."
    llm, transport = fake_client([reply])

    result = ask_tutor(
        db, llm, SETTINGS, student=student, attempt_id=attempt_id, question="Ich bin Léa, hilfe?"
    )

    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert "Léa" not in sent and "Müller" not in sent
    assert "Student_" in sent
    assert "0.875" not in sent and "0,875" not in sent
    assert "German" in sent
    assert "[doc:1#0]" in sent
    assert transport.payloads[0]["model"] == "apertus-chat-test"
    assert REDACTED in result.message.content
    assert "0,875" not in result.message.content
    assert result.message.citations == ["doc:1#0"]
    assert result.sources[0].document_title == "cours.txt"
    assert "dénominateur" in result.sources[0].text
    assert "Student_" not in str(result.sent_to_model) or "Léa" not in str(result.sent_to_model)


def test_after_answering_the_tutor_gets_the_explanation(db: Session, tmp_path: Path) -> None:
    student, attempt_id = setup(db, tmp_path)
    submit_answer(db, student, attempt_id, "1")
    llm, transport = fake_client(["Die Lösung war 0,875."])
    result = ask_tutor(db, llm, SETTINGS, student=student, attempt_id=attempt_id, question="Warum?")
    assert "0,875" in json.dumps(transport.payloads[0], ensure_ascii=False)
    assert "0,875" in result.message.content


def test_history_is_stored_and_replayed(db: Session, tmp_path: Path) -> None:
    student, attempt_id = setup(db, tmp_path)
    llm, transport = fake_client(["Erste Antwort", "Zweite Antwort"])
    ask_tutor(db, llm, SETTINGS, student=student, attempt_id=attempt_id, question="Frage 1")
    ask_tutor(db, llm, SETTINGS, student=student, attempt_id=attempt_id, question="Frage 2")
    second = json.dumps(transport.payloads[1], ensure_ascii=False)
    assert "Frage 1" in second and "Erste Antwort" in second
    history = list_messages(db, student, attempt_id)
    assert [m.role for m in history] == ["student", "tutor", "student", "tutor"]


def test_split_safe_never_cuts_numbers_or_pseudonyms() -> None:
    assert split_safe("Look at 3 / 4, and") == ("Look at 3 / 4, ", "and")
    assert split_safe("Look at 3 / 4 and") == ("Look at ", "3 / 4 and")
    assert split_safe("Hi Student_12 ") == ("Hi ", "Student_12 ")
    assert split_safe("3 ") == ("", "3 ")
    assert split_safe("word") == ("", "word")


def test_streamed_reply_matches_the_stored_one(db: Session, tmp_path: Path) -> None:
    student, attempt_id = setup(db, tmp_path)
    pseudonym = f"Student_{student.id}"
    reply = f"{pseudonym}, schau [doc:1#0]. Ist es 0,875 oder 7 / 8? Nein."
    llm, _ = fake_client([reply])

    items = list(
        start_tutor_stream(db, llm, SETTINGS, student=student, attempt_id=attempt_id, question="?")
    )

    *deltas, final = items
    assert all(isinstance(item, TutorDelta) for item in deltas)
    assert isinstance(final, TutorReply)
    shown = "".join(d.text for d in deltas if isinstance(d, TutorDelta))
    assert shown == final.message.content
    assert shown.startswith("Léa Müller, schau")
    assert "0,875" not in shown and "7 / 8" not in shown
    assert final.message.citations == ["doc:1#0"]
    assert [m.role for m in list_messages(db, student, attempt_id)] == ["student", "tutor"]
