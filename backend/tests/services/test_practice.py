import json

import pytest
from sqlmodel import Session, select

from app.core.config import Settings
from app.models.session import ExerciseSession
from app.services.exceptions import ExternalServiceError, InvalidInputError
from app.services.practice import (
    closest_skill,
    plan_practice_session,
    without_student_sentences,
)
from tests.llm.fakes import fake_client
from tests.services.test_diagnosis import setup

SETTINGS = Settings(llm_model_generation="apertus-gen-test")


def plan_reply(
    skills: list[str],
    objectives: str = "Comparer des fractions de même numérateur.",
    rationale: str = "Student_2 confond les dénominateurs.",
) -> str:
    """A planner reply in JSON."""
    return json.dumps(
        {
            "title": "Comparer des fractions",
            "objectives": objectives,
            "skills": skills,
            "difficulty": 2,
            "rationale": rationale,
        }
    )


def test_plan_creates_a_draft_session_and_restores_names(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    llm, transport = fake_client([plan_reply(["fractions.comparison"])])

    plan = plan_practice_session(db, llm, SETTINGS, teacher=teacher, class_id=class_id)

    session = db.get(ExerciseSession, plan.session_id)
    assert session is not None and session.title == "Comparer des fractions"
    assert not session.published
    assert session.language == plan.language
    assert plan.rationale == "Léa Müller confond les dénominateurs."
    assert plan.prompt_version == "practice_plan@1"
    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert "Léa" not in sent
    assert "fractions.comparison" in sent


def test_plan_feeds_back_unknown_skills(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    llm, transport = fake_client(
        [plan_reply(["geometry.area"]), plan_reply(["fractions.comparison"])]
    )

    plan = plan_practice_session(db, llm, SETTINGS, teacher=teacher, class_id=class_id)

    assert plan.skills == ["fractions.comparison"]
    assert "Unknown skills" in json.dumps(transport.payloads[1])


def test_plan_fails_cleanly_when_the_model_keeps_inventing_skills(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    llm, _ = fake_client([plan_reply(["geometry.area"])] * 3)
    with pytest.raises(ExternalServiceError):
        plan_practice_session(db, llm, SETTINGS, teacher=teacher, class_id=class_id)
    assert len(db.exec(select(ExerciseSession)).all()) == 1


def test_plan_without_answers_does_not_call_the_model(db: Session) -> None:
    teacher, class_id = setup(db, answered=False)
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError):
        plan_practice_session(db, llm, SETTINGS, teacher=teacher, class_id=class_id)
    assert transport.payloads == []


def test_plan_drops_objective_sentences_that_name_a_student(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    objectives = "Comparer des fractions. Vérifier que Student_2 progresse."
    llm, _ = fake_client([plan_reply(["fractions.comparison"], objectives=objectives)])

    plan = plan_practice_session(db, llm, SETTINGS, teacher=teacher, class_id=class_id)

    assert plan.objectives == "Comparer des fractions."


def test_plan_reads_a_misspelled_skill_as_the_class_skill(db: Session) -> None:
    teacher, class_id = setup(db, answered=True)
    llm, _ = fake_client([plan_reply(["fractions.comparaison"])])

    plan = plan_practice_session(db, llm, SETTINGS, teacher=teacher, class_id=class_id)

    assert plan.skills == ["fractions.comparison"]


def test_closest_skill_keeps_unrelated_tags() -> None:
    assert closest_skill("culinaire", ["culineaire"]) == "culineaire"
    assert closest_skill("geometry.area", ["culineaire"]) == "geometry.area"


def test_without_student_sentences_rejects_objectives_naming_only_students() -> None:
    assert without_student_sentences("Aider Student_2. Et Student_3!") == ""
