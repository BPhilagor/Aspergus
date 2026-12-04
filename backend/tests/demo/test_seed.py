import random
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.demo.content import EXERCISES, STUDENTS
from app.demo.seed import PARTIAL_STUDENTS, TEACHER_EMAIL, demo_answer, seed_demo
from app.models.classroom import Classroom
from app.models.session import Attempt, Exercise
from app.models.user import User
from app.services.exceptions import ConflictError
from app.services.exercise_engine import check_answer, instantiate, load_template, parse_template
from app.services.stats import class_stats

NOW = datetime(2026, 12, 5, 9, tzinfo=UTC)
PASSWORD = "demo-password"


def seed(db: Session, tmp_path: Path) -> None:
    seed_demo(db, PASSWORD, tmp_path, clock=lambda: NOW)


def test_seed_creates_a_class_with_clear_gaps(db: Session, tmp_path: Path) -> None:
    seed(db, tmp_path)
    teacher = db.exec(select(User).where(User.email == TEACHER_EMAIL)).one()
    classroom = db.exec(select(Classroom)).one()
    assert classroom.id is not None
    stats = class_stats(db, teacher, classroom.id)

    full = (len(STUDENTS) - PARTIAL_STUDENTS) * len(EXERCISES)
    partial = PARTIAL_STUDENTS * (len(EXERCISES) // 2)
    assert stats.answered == full + partial
    assert len(stats.students) == len(STUDENTS)
    assert stats.weak_skills[0] == "fractions.addition_different_denominators"
    tags = {m.misconception for m in stats.misconceptions}
    assert "fractions.adds_denominators" in tags
    assert all(a.answered_at is not None and a.answered_at < NOW for a in db.exec(select(Attempt)))
    assert len(list(tmp_path.iterdir())) == 1


def test_seed_is_reproducible_and_refuses_to_run_twice(db: Session, tmp_path: Path) -> None:
    seed(db, tmp_path)
    first = [(a.answer, a.correct) for a in db.exec(select(Attempt).order_by(Attempt.id))]
    with pytest.raises(ConflictError):
        seed(db, tmp_path)
    assert len(first) == len(db.exec(select(Attempt)).all())


@pytest.mark.parametrize("demo", EXERCISES, ids=lambda d: str(d.template["skill"]))
def test_demo_answers_are_judged_as_intended(demo) -> None:  # type: ignore[no-untyped-def]
    template = parse_template(demo.template)
    exercise = Exercise(session_id=1, position=0, template=demo.template, skill=template.skill)
    rng = random.Random(1)
    for correct in (True, False):
        seed_value, answer = demo_answer(exercise, demo, rng, correct)
        instance = instantiate(load_template(demo.template), random.Random(seed_value))
        assert check_answer(instance, answer).correct is correct
