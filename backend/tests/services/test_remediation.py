import json
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.core.config import Settings
from app.models.classroom import Classroom
from app.models.session import Exercise
from app.models.user import Language, User, UserRole
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.schemas.stats import MasteryLevel, SkillStat
from app.services.classes import join_class
from app.services.documents import UploadedFile, upload_document
from app.services.exceptions import ErrorCode, InvalidInputError, NotFoundError
from app.services.remediation import (
    EXERCISES_PER_SKILL,
    get_remediation,
    list_remediations,
    pick_exercises,
    start_remediation,
    target_skills,
)
from app.services.sessions import (
    add_exercises,
    create_session,
    get_visible_session,
    list_sessions,
    parse_templates,
    update_session,
)
from app.services.solving import next_exercise, submit_answer
from app.services.stats import StatsScope, my_stats
from tests.factories import make_class, make_user, mcq_raw, numeric_raw
from tests.llm.fakes import TransientLLMError, fake_client

SETTINGS = Settings(llm_model_generation="apertus-gen-test")
COURSE = (
    "Pour comparer des fractions de même numérateur, "
    "le plus grand dénominateur donne la plus petite fraction."
)


def stat(skill: str, mastery: float) -> SkillStat:
    level = MasteryLevel.MASTERED if mastery >= 0.8 else MasteryLevel.WEAK
    return SkillStat(
        skill=skill, attempts=1, correct=0, success_rate=0, mastery=mastery, level=level
    )


def test_target_skills_are_weakest_not_mastered() -> None:
    skills = [stat("a", 0.4), stat("b", 0.1), stat("c", 1.0), stat("d", 0.3)]
    assert target_skills(skills) == ["b", "d"]


def test_pick_exercises_puts_missed_first_and_cycles() -> None:
    first, second = (
        Exercise(id=1, session_id=1, position=0, template={}, skill="s"),
        Exercise(id=2, session_id=1, position=1, template={}, skill="s"),
    )
    assert [e.id for e in pick_exercises([first, second], {2}, 3)] == [2, 1, 2]
    assert pick_exercises([], set(), 3) == []


def setup(db: Session, tmp_path: Path) -> tuple[User, User, int, int]:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    upload_document(db, teacher, classroom.id, UploadedFile("cours.txt", COURSE.encode()), tmp_path)
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.DE)
    )
    assert session.id is not None
    add_exercises(db, teacher, session.id, parse_templates([mcq_raw(), numeric_raw()]))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    attempt = next_exercise(db, student, session.id)
    assert attempt.attempt_id is not None
    submit_answer(db, student, attempt.attempt_id, "b")
    return teacher, student, classroom.id, session.id


def test_start_remediation_builds_reminder_and_private_session(db: Session, tmp_path: Path) -> None:
    teacher, student, class_id, _ = setup(db, tmp_path)
    llm, transport = fake_client(["Ein grösserer Nenner gibt kleinere Teile [doc:1#0] [doc:9#9]."])
    review = start_remediation(db, llm, SETTINGS, student=student, class_id=class_id)

    assert review.skills == ["fractions.comparison"]
    assert review.exercise_count == EXERCISES_PER_SKILL
    assert review.reminder is not None and "[doc:1#0]" in review.reminder
    assert [s.citation for s in review.sources] == ["doc:1#0"]
    assert review.sent_to_model
    sent = json.dumps(transport.payloads[0], ensure_ascii=False)
    assert "fractions.bigger_denominator" in sent
    assert "Welche Zahl ist grösser?" in sent

    assert [s.title for s in list_sessions(db, teacher, class_id)] == ["S"]
    assert get_visible_session(db, student, review.session_id).published
    other = make_user(db, "other@x.ch", UserRole.STUDENT)
    assert [r.id for r in list_remediations(db, student, class_id)] == [review.id]
    assert get_remediation(db, student, review.id).sources[0].document_title == "cours.txt"
    with pytest.raises(NotFoundError):
        get_remediation(db, other, review.id)


def test_remediation_attempts_update_mastery(db: Session, tmp_path: Path) -> None:
    _, student, class_id, _ = setup(db, tmp_path)
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(db, llm, SETTINGS, student=student, class_id=class_id)
    for _ in range(EXERCISES_PER_SKILL):
        served = next_exercise(db, student, review.session_id)
        assert served.attempt_id is not None
        submit_answer(db, student, served.attempt_id, "a")
    (skill,) = my_stats(db, student, class_id, scope=StatsScope.ALL).skills
    assert skill.attempts == 1 + EXERCISES_PER_SKILL
    assert skill.mastery == pytest.approx(0.75)


def test_remediation_without_model_still_gives_exercises(db: Session, tmp_path: Path) -> None:
    _, student, class_id, _ = setup(db, tmp_path)
    llm, _ = fake_client([TransientLLMError("down")] * 3)
    review = start_remediation(db, llm, SETTINGS, student=student, class_id=class_id)
    assert review.reminder is None
    assert review.model is None
    assert review.exercise_count == EXERCISES_PER_SKILL


def test_remediation_is_private_to_its_student(db: Session, tmp_path: Path) -> None:
    teacher, student, class_id, _ = setup(db, tmp_path)
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(db, llm, SETTINGS, student=student, class_id=class_id)
    other = make_user(db, "other@x.ch", UserRole.STUDENT)
    classroom = db.get(Classroom, class_id)
    assert classroom is not None
    join_class(db, other, classroom.join_code)
    assert [s.title for s in list_sessions(db, other, class_id)] == ["S"]
    with pytest.raises(NotFoundError):
        get_visible_session(db, other, review.session_id)
    assert get_visible_session(db, teacher, review.session_id).id == review.session_id


def test_nothing_to_review_when_everything_is_mastered(db: Session, tmp_path: Path) -> None:
    _, student, classroom = make_class(db)
    assert classroom.id is not None
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError) as caught:
        start_remediation(db, llm, SETTINGS, student=student, class_id=classroom.id)
    assert caught.value.code == ErrorCode.NOTHING_TO_REVIEW
    assert transport.payloads == []


def test_no_practice_exercise_when_the_class_has_no_validated_one(
    db: Session, tmp_path: Path
) -> None:
    _, student, class_id, _ = setup(db, tmp_path)
    for exercise in db.exec(select(Exercise)).all():
        exercise.validated = False
        db.add(exercise)
    db.commit()
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError) as caught:
        start_remediation(db, llm, SETTINGS, student=student, class_id=class_id)
    assert caught.value.code == ErrorCode.NO_PRACTICE_EXERCISE
    assert transport.payloads == []
