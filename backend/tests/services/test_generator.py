import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlmodel import Session, select

from app.core.config import Settings
from app.models.generation import GenerationRun
from app.models.session import Exercise, ExerciseOrigin
from app.models.user import Language, User, UserRole
from app.schemas.exercise import ExerciseType
from app.schemas.generation import GenerationRequest
from app.schemas.session import SessionCreateRequest
from app.services.documents import UploadedFile, upload_document
from app.services.exceptions import NotFoundError
from app.services.generator import generate_exercises, generation_query
from app.services.sessions import create_session
from tests.factories import make_class, make_user, mcq_raw, numeric_raw
from tests.llm.fakes import TransientLLMError, fake_client

SETTINGS = Settings(llm_model_generation="apertus-gen-test")
COURSE = "Pour additionner deux fractions, on cherche un dénominateur commun."


def batch(*templates: dict[str, object]) -> str:
    return json.dumps({"exercises": list(templates)})


def setup(db: Session, tmp_path: Path) -> tuple[User, int]:
    teacher, student, classroom = make_class(db)
    student.display_name = "Léa Müller"
    db.add(student)
    db.commit()
    assert classroom.id is not None
    upload_document(db, teacher, classroom.id, UploadedFile("cours.txt", COURSE.encode()), tmp_path)
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.FR)
    )
    assert session.id is not None
    return teacher, session.id


def request(**overrides: object) -> GenerationRequest:
    values: dict[str, object] = {
        "objectives": "Additionner des fractions. Léa Müller a du mal.",
        "skills": ["fractions.addition"],
        "count": 2,
    }
    values.update(overrides)
    return GenerationRequest.model_validate(values)


def test_generation_query_uses_objectives_and_skill_words() -> None:
    assert generation_query(request()) == (
        "Additionner des fractions. Léa Müller a du mal. fractions addition"
    )


def test_generate_stores_unvalidated_llm_exercises(db: Session, tmp_path: Path) -> None:
    teacher, session_id = setup(db, tmp_path)
    good = numeric_raw(source_refs=["doc:1#0", "doc:99#9"])
    llm, transport = fake_client([batch(good)])
    result = generate_exercises(
        db, llm, SETTINGS, teacher=teacher, session_id=session_id, request=request()
    )
    assert [e.origin for e in result.exercises] == [ExerciseOrigin.LLM]
    assert result.exercises[0].validated is False
    assert result.exercises[0].template.source_refs == ["doc:1#0"]
    assert [s.citation for s in result.sources] == ["doc:1#0"]
    assert result.rejected == []
    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert transport.payloads[0]["model"] == "apertus-gen-test"
    assert "Léa" not in sent
    assert "[doc:1#0]" in sent
    stored = db.exec(select(Exercise)).one()
    run = db.exec(select(GenerationRun)).one()
    assert stored.generation_id == run.id
    assert run.created_count == 1
    assert "Léa" not in json.dumps(run.request, ensure_ascii=False)


def test_generate_repairs_rejected_templates_once(db: Session, tmp_path: Path) -> None:
    teacher, session_id = setup(db, tmp_path)
    wrong_language = numeric_raw(language="de", prompt="Rechne {a}/{b} + {c}/{d}.")
    fixed = numeric_raw(prompt="Calcule la somme {a}/{b} + {c}/{d}.")
    llm, transport = fake_client([batch(numeric_raw(), wrong_language), batch(fixed)])
    result = generate_exercises(
        db, llm, SETTINGS, teacher=teacher, session_id=session_id, request=request()
    )
    assert len(result.exercises) == 2
    assert result.repaired == 1
    repair_prompt = transport.payloads[1]["messages"][-1]["content"]  # type: ignore[index]
    assert "language: Must be 'fr'" in repair_prompt


def test_generate_restores_names_the_model_copied_from_pseudonyms(
    db: Session, tmp_path: Path
) -> None:
    teacher, session_id = setup(db, tmp_path)
    student = db.exec(select(User).where(User.role == UserRole.STUDENT)).one()
    pseudonym = f"Student_{student.id}"
    wrong_language = numeric_raw(language="de", prompt="Léa rechnet {a}/{b} + {c}/{d}.")
    fixed = numeric_raw(prompt=f"{pseudonym} calcule {{a}}/{{b}} + {{c}}/{{d}}.")
    llm, transport = fake_client([batch(numeric_raw(), wrong_language), batch(fixed)])
    result = generate_exercises(
        db, llm, SETTINGS, teacher=teacher, session_id=session_id, request=request()
    )
    assert "Léa" not in json.dumps(transport.payloads[1], ensure_ascii=False)
    prompts = [exercise.template.prompt for exercise in result.exercises]
    assert any(prompt.startswith("Léa Müller calcule") for prompt in prompts)
    assert not any(pseudonym in prompt for prompt in prompts)


def test_generate_rejects_duplicates_still_invalid_after_repair(
    db: Session, tmp_path: Path
) -> None:
    teacher, session_id = setup(db, tmp_path)
    llm, _ = fake_client([batch(numeric_raw(), numeric_raw()), batch(numeric_raw(difficulty=9))])
    result = generate_exercises(
        db, llm, SETTINGS, teacher=teacher, session_id=session_id, request=request()
    )
    assert len(result.exercises) == 1
    assert [r.index for r in result.rejected] == [1]
    assert ["numeric", "difficulty"] in [i.loc for i in result.rejected[0].issues]


def test_generate_keeps_accepted_templates_when_repair_fails(db: Session, tmp_path: Path) -> None:
    teacher, session_id = setup(db, tmp_path)
    down = [TransientLLMError("down")] * 3
    llm, _ = fake_client([batch(numeric_raw(), mcq_raw()), *down])
    result = generate_exercises(
        db,
        llm,
        SETTINGS,
        teacher=teacher,
        session_id=session_id,
        request=request(types=[ExerciseType.NUMERIC]),
    )
    assert len(result.exercises) == 1
    assert [i.loc for i in result.rejected[0].issues] == [["language"], ["type"]]


def test_generate_uses_requested_language_and_count(db: Session, tmp_path: Path) -> None:
    teacher, session_id = setup(db, tmp_path)
    german = mcq_raw()
    llm, transport = fake_client([batch(german, german, german)])
    result = generate_exercises(
        db,
        llm,
        SETTINGS,
        teacher=teacher,
        session_id=session_id,
        request=request(language="de", count=1, use_documents=False),
    )
    assert len(result.exercises) == 1
    assert result.rejected == []
    request_text = transport.payloads[0]["messages"][1]["content"]  # type: ignore[index]
    assert "German" in request_text
    assert "(none)" in request_text


def test_generate_requires_session_owner(db: Session, tmp_path: Path) -> None:
    _, session_id = setup(db, tmp_path)
    other = make_user(db, "other@x.ch", UserRole.TEACHER)
    llm, transport = fake_client([])
    with pytest.raises(NotFoundError):
        generate_exercises(
            db, llm, SETTINGS, teacher=other, session_id=session_id, request=request()
        )
    assert transport.payloads == []


def test_generator_refuses_short_text_requests() -> None:
    with pytest.raises(ValidationError):
        GenerationRequest(objectives="Capitals", types=[ExerciseType.SHORT_TEXT])
    assert ExerciseType.SHORT_TEXT not in GenerationRequest(objectives="x").types
