import json
from pathlib import Path

from sqlmodel import Session

from app.core.config import Settings
from app.models.user import Language, User
from app.schemas.assistant import (
    AssistantActions,
    AssistantDelta,
    AssistantReply,
    AssistantStatus,
    FillFormAction,
    NavigateAction,
)
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.assistant import list_messages, new_conversation, reply_language
from app.services.documents import UploadedFile, upload_document
from app.services.sessions import add_exercises, create_session, parse_templates, update_session
from app.services.solving import next_exercise, submit_answer
from app.services.tutor import REDACTED, redact_solution, split_safe
from tests.factories import NO_PLAN, make_class, make_user, numeric_raw, run_assistant
from tests.llm.fakes import fake_client

SETTINGS = Settings(llm_model_chat="apertus-chat-test", llm_model_agent="apertus-agent-test")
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
CREATE_SESSION_FORM: dict[str, object] = {
    "id": "create_session",
    "title": "Create a session",
    "route": "/classes/{id}",
    "mounted": True,
    "fields": [
        {"name": "title", "kind": "text", "value": ""},
        {"name": "language", "kind": "select", "options": ["fr", "de"], "value": "fr"},
    ],
}


def setup(db: Session, tmp_path: Path) -> tuple[User, User, int, int, int]:
    teacher, student, classroom = make_class(db)
    student.display_name = "Léa Müller"
    student.language = Language.DE
    db.add(student)
    db.commit()
    assert classroom.id is not None
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    upload_document(db, teacher, session.id, UploadedFile("cours.txt", COURSE.encode()), tmp_path)
    add_exercises(db, teacher, session.id, parse_templates([FIXED]))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    attempt_id = next_exercise(db, student, session.id).attempt_id
    assert attempt_id is not None
    return teacher, student, classroom.id, session.id, attempt_id


def player(session_id: int) -> str:
    return f"/sessions/{session_id}/play"


def test_redact_solution_hides_only_the_solution() -> None:
    text = "Ist es 0,875 oder 7/8 oder 0.5? Nicht 875."
    assert redact_solution(text, 0.875) == f"Ist es {REDACTED} oder {REDACTED} oder 0.5? Nicht 875."
    assert redact_solution(text, None) == text


def test_split_safe_never_cuts_numbers_or_pseudonyms() -> None:
    assert split_safe("Look at 3 / 4, and") == ("Look at 3 / 4, ", "and")
    assert split_safe("Look at 3 / 4 and") == ("Look at ", "3 / 4 and")
    assert split_safe("Hi Student_12 ") == ("Hi ", "Student_12 ")
    assert split_safe("3 ") == ("", "3 ")
    assert split_safe("word") == ("", "word")


def test_next_to_a_pending_exercise_the_solution_never_leaks(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id, attempt_id = setup(db, tmp_path)
    reply = "Léa, schau [doc:1#0]. Die Antwort ist 0,875. Falsch: [doc:9#9]."
    llm, transport = fake_client([NO_PLAN, reply])

    *_, final = run_assistant(
        db, llm, SETTINGS, student, "Ich bin Léa, hilfe?", player(session_id), attempt_id=attempt_id
    )

    assert isinstance(final, AssistantReply)
    planner, answer = (json.dumps(p, ensure_ascii=False) for p in transport.payloads)
    for sent in (planner, answer):
        assert "Léa" not in sent and "Müller" not in sent and "Student_" in sent
        assert "0.875" not in sent and "0,875" not in sent
    assert "German" in answer and "[doc:1#0]" in answer
    assert [p["model"] for p in transport.payloads] == ["apertus-agent-test", "apertus-chat-test"]
    assert REDACTED in final.message.content and "0,875" not in final.message.content
    assert final.message.citations == ["doc:1#0"]
    assert final.sources[0].document_title == "cours.txt"
    assert len(final.sent_to_model) == len(transport.payloads[0]["messages"]) + len(  # type: ignore[arg-type]
        transport.payloads[1]["messages"]  # type: ignore[arg-type]
    )


def test_after_answering_the_reply_gets_the_explanation(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id, attempt_id = setup(db, tmp_path)
    submit_answer(db, student, attempt_id, "1")
    llm, transport = fake_client([NO_PLAN, "Die Lösung war 0,875."])
    *_, final = run_assistant(
        db, llm, SETTINGS, student, "Warum?", player(session_id), attempt_id=attempt_id
    )
    assert "0,875" in json.dumps(transport.payloads[1], ensure_ascii=False)
    assert isinstance(final, AssistantReply) and "0,875" in final.message.content


def test_streamed_reply_matches_the_stored_one(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id, attempt_id = setup(db, tmp_path)
    reply = f"Student_{student.id}, schau [doc:1#0]. Ist es 0,875 oder 7 / 8? Nein."
    llm, _ = fake_client([NO_PLAN, reply])

    *deltas, final = run_assistant(
        db, llm, SETTINGS, student, "?", player(session_id), attempt_id=attempt_id
    )

    assert all(isinstance(item, AssistantDelta) for item in deltas)
    assert isinstance(final, AssistantReply)
    shown = "".join(d.text for d in deltas if isinstance(d, AssistantDelta))
    assert shown == final.message.content
    assert shown.startswith("Léa Müller, schau")
    assert "0,875" not in shown and "7 / 8" not in shown


def test_history_is_replayed_until_a_new_conversation(db: Session, tmp_path: Path) -> None:
    _, student, *_ = setup(db, tmp_path)
    llm, transport = fake_client([NO_PLAN, "Erste Antwort", NO_PLAN, "Zweite Antwort"])
    run_assistant(db, llm, SETTINGS, student, "Frage 1", "/classes")
    run_assistant(db, llm, SETTINGS, student, "Frage 2", "/classes")
    second = json.dumps(transport.payloads[3], ensure_ascii=False)
    assert "Frage 1" in second and "Erste Antwort" in second
    history = list_messages(db, student)
    assert [m.role for m in history] == ["user", "assistant", "user", "assistant"]
    assert history[0].page_path == "/classes"
    new_conversation(db, student)
    assert list_messages(db, student) == []


def test_planner_reads_a_page_then_fills_a_form(db: Session, tmp_path: Path) -> None:
    teacher, _, class_id, session_id, _ = setup(db, tmp_path)
    read = json.dumps({"tool": {"name": "read_page", "path": f"/sessions/{session_id}/edit"}})
    fill = json.dumps(
        {
            "tool": None,
            "actions": [
                {"type": "navigate", "path": "/nowhere"},
                {
                    "type": "fill_form",
                    "form": "create_session",
                    "values": {"title": "Brüche für Student_2", "language": "DE", "x": 1},
                },
            ],
        }
    )
    llm, transport = fake_client([read, fill, "Formular vorbereitet."])

    items = run_assistant(
        db,
        llm,
        SETTINGS,
        teacher,
        "Neue Sitzung",
        f"/classes/{class_id}",
        forms=[CREATE_SESSION_FORM],
    )

    status, actions, *_, final = items
    assert status == AssistantStatus(tool="read_page", target=f"/sessions/{session_id}/edit")
    assert isinstance(actions, AssistantActions)
    assert actions.actions == [
        FillFormAction(
            form="create_session", values={"title": "Brüche für Léa Müller", "language": "de"}
        )
    ]
    second_plan = json.dumps(transport.payloads[1], ensure_ascii=False)
    assert "Tool result" in second_plan and "numeric" in second_plan
    assert isinstance(final, AssistantReply)
    assert final.message.actions == actions.actions
    reply_context = json.dumps(transport.payloads[2], ensure_ascii=False)
    assert "Prefilled the form 'Create a session'" in reply_context
    assert "Léa" not in reply_context


def test_after_a_navigation_the_reply_sees_the_new_page(db: Session, tmp_path: Path) -> None:
    _, student, class_id, session_id, _ = setup(db, tmp_path)
    plan = json.dumps({"tool": None, "actions": [{"type": "navigate", "path": player(session_id)}]})
    llm, transport = fake_client([plan, "C'est parti !"])

    items = run_assistant(db, llm, SETTINGS, student, "Lance la séance", f"/classes/{class_id}")

    assert items[0] == AssistantActions(actions=[NavigateAction(path=player(session_id))])
    planner_context = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert f'"player_path": "{player(session_id)}"' in planner_context.replace('\\"', '"')
    reply_context = transport.payloads[1]["messages"][1]["content"]  # type: ignore[index]
    assert "Opened this page for the user" in reply_context
    assert '"page": "session_player"' in reply_context
    last = transport.payloads[1]["messages"][-1]["content"]  # type: ignore[index]
    assert last.startswith("Lance la séance\n\n(Already done by you")
    assert "Opened this page for the user" in last


def test_tools_respect_access_rules_and_are_not_repeated(db: Session, tmp_path: Path) -> None:
    _, student, *_ = setup(db, tmp_path)
    stranger = make_user(db, "x@x.ch", student.role)
    read = json.dumps({"tool": {"name": "read_page", "path": "/classes/1"}})
    llm, transport = fake_client([read, read, "Keine Daten."])

    items = run_assistant(db, llm, SETTINGS, stranger, "Klasse?", "/classes")

    assert [type(item) for item in items[:1]] == [AssistantStatus]
    assert "Not available" in json.dumps(transport.payloads[1], ensure_ascii=False)
    assert len(transport.payloads) == 3


def test_an_invalid_plan_means_no_action_but_a_reply(db: Session, tmp_path: Path) -> None:
    teacher, *_ = setup(db, tmp_path)
    llm, _ = fake_client(
        ["no json", "still none", "nope", NavigateAction(path="/x").model_dump_json()]
    )

    items = run_assistant(db, llm, SETTINGS, teacher, "Hallo", "/classes")

    assert [type(item) for item in items][-1] is AssistantReply
    assert not any(isinstance(item, AssistantActions) for item in items)


def test_the_reply_follows_the_language_of_the_message() -> None:
    assert reply_language("Ich möchte heute üben, bitte", Language.FR) == "German"
    assert reply_language("42 ?", Language.IT) == "Italian"


def test_a_navigation_to_a_page_the_user_may_not_see_is_dropped(
    db: Session, tmp_path: Path
) -> None:
    _, student, *_ = setup(db, tmp_path)
    plan = json.dumps({"tool": None, "actions": [{"type": "navigate", "path": "/sessions/999"}]})
    llm, _ = fake_client([plan, "Désolé."])

    items = run_assistant(db, llm, SETTINGS, student, "Ouvre la séance", "/classes")

    assert not any(isinstance(item, AssistantActions) for item in items)
