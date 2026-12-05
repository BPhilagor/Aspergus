import json
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.core.config import Settings
from app.models.classroom import Classroom
from app.models.session import Exercise
from app.models.user import Language, User, UserRole
from app.schemas.assistant import FillFormAction, NavigateAction
from app.schemas.remediation import RemediationRequest
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.schemas.stats import (
    MasteryLevel,
    SessionStatus,
    SkillStat,
    SkillTargetIn,
    SkillTargetsRequest,
)
from app.services.assistant_pages import read_page
from app.services.assistant_review import resume_open_review
from app.services.classes import join_class
from app.services.documents import UploadedFile, upload_document
from app.services.exceptions import (
    ErrorCode,
    InvalidInputError,
    NotFoundError,
    PermissionDeniedError,
)
from app.services.progress import session_progress
from app.services.remediation import (
    EXERCISES_PER_SKILL,
    get_remediation,
    list_remediations,
    pick_exercises,
    reviewable_skills,
    start_remediation,
)
from app.services.sessions import (
    add_exercises,
    create_session,
    get_visible_session,
    list_sessions,
    parse_templates,
    update_session,
)
from app.services.skill_targets import list_skill_targets, update_skill_targets
from app.services.solving import next_exercise, submit_answer
from tests.factories import make_class, make_published_session, make_user, mcq_raw, numeric_raw
from tests.llm.fakes import TransientLLMError, fake_client

SETTINGS = Settings(llm_model_generation="apertus-gen-test")
COMPARISON = RemediationRequest(skills=["fractions.comparison"])
COURSE = (
    "Pour comparer des fractions de même numérateur, "
    "le plus grand dénominateur donne la plus petite fraction."
)


def stat(skill: str, mastery: float) -> SkillStat:
    level = MasteryLevel.MASTERED if mastery >= 0.8 else MasteryLevel.WEAK
    return SkillStat(
        skill=skill,
        attempts=1,
        correct=0,
        success_rate=0,
        mastery=mastery,
        level=level,
        required=1,
    )


def test_reviewable_skills_are_those_not_mastered() -> None:
    skills = [stat("a", 0.4), stat("b", 0.1), stat("c", 1.0)]
    assert reviewable_skills(skills) == {"a", "b"}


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
    session = create_session(
        db, teacher, classroom.id, SessionCreateRequest(title="S", language=Language.DE)
    )
    assert session.id is not None
    upload_document(db, teacher, session.id, UploadedFile("cours.txt", COURSE.encode()), tmp_path)
    add_exercises(db, teacher, session.id, parse_templates([mcq_raw(), numeric_raw()]))
    update_session(db, teacher, session.id, SessionUpdateRequest(published=True))
    attempt = next_exercise(db, student, session.id)
    assert attempt.attempt_id is not None
    submit_answer(db, student, attempt.attempt_id, "b")
    return teacher, student, classroom.id, session.id


def test_start_remediation_builds_reminder_and_private_session(db: Session, tmp_path: Path) -> None:
    teacher, student, class_id, session_id = setup(db, tmp_path)
    llm, transport = fake_client(["Ein grösserer Nenner gibt kleinere Teile [doc:1#0] [doc:9#9]."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )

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
    assert [r.id for r in list_remediations(db, student, session_id)] == [review.id]
    assert review.source_session_id == session_id
    assert get_remediation(db, student, review.id).sources[0].document_title == "cours.txt"
    with pytest.raises(NotFoundError):
        get_remediation(db, other, review.id)


def test_remediation_attempts_update_mastery(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id = setup(db, tmp_path)
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    for _ in range(EXERCISES_PER_SKILL):
        served = next_exercise(db, student, review.session_id)
        assert served.attempt_id is not None
        submit_answer(db, student, served.attempt_id, "a")
    progress = session_progress(db, student, session_id)
    (skill,) = progress.skills
    assert skill.attempts == 1 + EXERCISES_PER_SKILL
    assert (skill.required, skill.mastery) == (1, 1.0)
    assert [(s.kind, s.number) for s in progress.stages] == [("round", 1), ("review", 1)]
    assert progress.evolution[0].mastery == [0.0, 1.0]


def test_skill_targets_set_how_many_attempts_validate_a_skill(db: Session, tmp_path: Path) -> None:
    teacher, student, _, session_id = setup(db, tmp_path)
    targets = SkillTargetsRequest(targets=[SkillTargetIn(skill="fractions.comparison", required=4)])
    updated = update_skill_targets(db, teacher, session_id, targets)
    assert [(t.skill, t.exercise_count, t.required, t.default_required) for t in updated] == [
        ("fractions.addition", 1, 1, 1),
        ("fractions.comparison", 1, 4, 1),
    ]
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    for _ in range(EXERCISES_PER_SKILL):
        served = next_exercise(db, student, review.session_id)
        assert served.attempt_id is not None
        submit_answer(db, student, served.attempt_id, "a")
    (skill,) = session_progress(db, student, session_id).skills
    assert (skill.mastery, skill.history) == (0.75, [0.0, 1.0, 1.0, 1.0])
    with pytest.raises(PermissionDeniedError):
        list_skill_targets(db, student, session_id)
    with pytest.raises(InvalidInputError):
        update_skill_targets(
            db,
            teacher,
            session_id,
            SkillTargetsRequest(targets=[SkillTargetIn(skill="unknown", required=2)]),
        )


def test_remediation_without_model_still_gives_exercises(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id = setup(db, tmp_path)
    llm, _ = fake_client([TransientLLMError("down")] * 3)
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    assert review.reminder is None
    assert review.model is None
    assert review.exercise_count == EXERCISES_PER_SKILL


def test_remediation_is_private_to_its_student(db: Session, tmp_path: Path) -> None:
    teacher, student, class_id, session_id = setup(db, tmp_path)
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    other = make_user(db, "other@x.ch", UserRole.STUDENT)
    classroom = db.get(Classroom, class_id)
    assert classroom is not None
    join_class(db, other, classroom.join_code)
    assert [s.title for s in list_sessions(db, other, class_id)] == ["S"]
    with pytest.raises(NotFoundError):
        get_visible_session(db, other, review.session_id)
    assert get_visible_session(db, teacher, review.session_id).id == review.session_id


def test_nothing_to_review_before_any_answer(db: Session) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [mcq_raw()])
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError) as caught:
        start_remediation(
            db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
        )
    assert caught.value.code == ErrorCode.NOTHING_TO_REVIEW
    assert transport.payloads == []


def test_only_skills_not_mastered_in_the_session_can_be_chosen(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id = setup(db, tmp_path)
    llm, transport = fake_client([])
    request = RemediationRequest(skills=["fractions.addition"])
    with pytest.raises(InvalidInputError) as caught:
        start_remediation(
            db, llm, SETTINGS, student=student, session_id=session_id, request=request
        )
    assert caught.value.code == ErrorCode.SKILL_NOT_REVIEWABLE
    assert transport.payloads == []


def test_a_review_cannot_be_started_from_a_review(db: Session, tmp_path: Path) -> None:
    _, student, _, session_id = setup(db, tmp_path)
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    with pytest.raises(NotFoundError):
        start_remediation(
            db, llm, SETTINGS, student=student, session_id=review.session_id, request=COMPARISON
        )


def test_mastering_reviewed_skills_marks_the_finished_session_done(
    db: Session, tmp_path: Path
) -> None:
    _, student, _, session_id = setup(db, tmp_path)
    served = next_exercise(db, student, session_id)
    assert served.attempt_id is not None
    submit_answer(db, student, served.attempt_id, "1")
    assert session_progress(db, student, session_id).status == SessionStatus.TO_REVIEW
    llm, _ = fake_client(["Rappel."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    for _ in range(EXERCISES_PER_SKILL):
        served = next_exercise(db, student, review.session_id)
        assert served.attempt_id is not None
        submit_answer(db, student, served.attempt_id, "a")
    progress = session_progress(db, student, session_id)
    assert {s.skill: s.level for s in progress.skills}["fractions.comparison"] == "mastered"
    with pytest.raises(InvalidInputError) as caught:
        start_remediation(
            db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
        )
    assert caught.value.code == ErrorCode.SKILL_NOT_REVIEWABLE


def test_no_practice_exercise_when_the_class_has_no_validated_one(
    db: Session, tmp_path: Path
) -> None:
    _, student, _, session_id = setup(db, tmp_path)
    for exercise in db.exec(select(Exercise)).all():
        exercise.validated = False
        db.add(exercise)
    db.commit()
    llm, transport = fake_client([])
    with pytest.raises(InvalidInputError) as caught:
        start_remediation(
            db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
        )
    assert caught.value.code == ErrorCode.NO_PRACTICE_EXERCISE
    assert transport.payloads == []


def test_class_pages_show_the_assistant_what_to_review(db: Session, tmp_path: Path) -> None:
    _, student, class_id, session_id = setup(db, tmp_path)
    (summary,) = read_page(db, student, f"/classes/{class_id}")["sessions"]
    assert summary["skills_to_review"] == ["fractions.comparison"]
    assert "open_review_player_path" not in summary

    llm, _ = fake_client(["Rappel."])
    review = start_remediation(
        db, llm, SETTINGS, student=student, session_id=session_id, request=COMPARISON
    )
    (listed,) = read_page(db, student, "/classes")["classes"]
    (summary,) = listed["sessions"]
    assert summary["open_review_player_path"] == f"/sessions/{review.session_id}/play"

    new_review = [
        NavigateAction(path=f"/sessions/{session_id}"),
        FillFormAction(form="review_gaps", values={"skills": ["a.b"]}, submit=True),
    ]
    resumed = [NavigateAction(path=f"/sessions/{review.session_id}/play")]
    assert resume_open_review(db, student, "Ma révision", "/classes", new_review) == resumed
    assert resume_open_review(db, student, "Lance la séance", "/classes", new_review) == new_review
    unknown = [NavigateAction(path="/sessions/999/play")]
    assert resume_open_review(db, student, "Ma révision", "/classes", unknown) == unknown
