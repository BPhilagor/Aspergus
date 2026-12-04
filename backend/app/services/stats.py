"""Mastery and class statistics computed from answered attempts (STAT-01, 02, 04).

Dashboards are scoped to one session, by default the session in which the
students answered most recently, so the teacher sees the result of what they
just assigned. Mastery itself is always the mean score of the most recent
attempts on a skill, so it rises again after successful remediation (REM-03);
a correct answer scores 1, minus a penalty per hint used, and a wrong answer 0.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable
from enum import StrEnum
from statistics import fmean
from typing import Final

from sqlmodel import Session, col, select

from app.models.remediation import Remediation
from app.models.session import Attempt, Exercise, ExerciseSession
from app.models.user import User, UserRole
from app.schemas.stats import (
    ClassStats,
    MasteryLevel,
    MisconceptionStat,
    MyStatsOut,
    SkillStat,
    StudentStats,
    WrongAnswerStat,
)
from app.services.auth import ensure_role
from app.services.classes import get_class_for_user, get_owned_class, list_students
from app.services.exceptions import NotFoundError
from app.services.exercise_engine import answer_label, load_template

HINT_PENALTY: Final[float] = 0.15
MIN_CORRECT_SCORE: Final[float] = 0.5
MASTERY_WINDOW: Final[int] = 5
HISTORY_LENGTH: Final[int] = 12
"""Number of recent attempt scores returned per student and skill."""
WEAK_BELOW: Final[float] = 0.5
MASTERED_FROM: Final[float] = 0.8
MAX_WEAK_SKILLS: Final[int] = 3
MAX_MISCONCEPTIONS: Final[int] = 5
MAX_WRONG_ANSWERS: Final[int] = 5
MIN_REPEATED_WRONG_ANSWERS: Final[int] = 2
RATIO_DECIMALS: Final[int] = 3


class StatsScope(StrEnum):
    """Which attempts the statistics are computed on."""

    ALL = "all"
    """Every answered attempt of the class, whatever the session."""

    LATEST = "latest"
    """The session in which the students answered most recently."""


StatsFilter = StatsScope | int
"""Statistics scope: one of the scopes, or the identifier of a single session."""


def attempt_score(attempt: Attempt) -> float:
    """Score one answered attempt between 0 and 1.

    Args:
        attempt: Answered attempt.

    Returns:
        0 if wrong; 1 minus `HINT_PENALTY` per hint if correct, at least `MIN_CORRECT_SCORE`.
    """
    if not attempt.correct:
        return 0.0
    return max(MIN_CORRECT_SCORE, 1.0 - HINT_PENALTY * attempt.hints_used)


def mastery_level(mastery: float) -> MasteryLevel:
    """Map a mastery value to its band.

    Args:
        mastery: Value between 0 and 1.

    Returns:
        The band.
    """
    if mastery < WEAK_BELOW:
        return MasteryLevel.WEAK
    if mastery < MASTERED_FROM:
        return MasteryLevel.DEVELOPING
    return MasteryLevel.MASTERED


def _skill_stat(skill: str, attempts: list[Attempt]) -> SkillStat:
    """Summarize the attempts of one student on one skill.

    Args:
        skill: Skill tag.
        attempts: Answered attempts, oldest first (at least one).

    Returns:
        Counts, success rate and recency-based mastery.
    """
    correct = sum(1 for a in attempts if a.correct)
    mastery = fmean(attempt_score(a) for a in attempts[-MASTERY_WINDOW:])
    return SkillStat(
        skill=skill,
        attempts=len(attempts),
        correct=correct,
        success_rate=round(correct / len(attempts), RATIO_DECIMALS),
        mastery=round(mastery, RATIO_DECIMALS),
        level=mastery_level(mastery),
        history=[round(attempt_score(a), RATIO_DECIMALS) for a in attempts[-HISTORY_LENGTH:]],
    )


def skill_stats(attempts: Iterable[Attempt]) -> list[SkillStat]:
    """Compute per-skill results of one student.

    Args:
        attempts: The student's answered attempts, oldest first.

    Returns:
        One entry per skill, sorted by skill tag.
    """
    by_skill: dict[str, list[Attempt]] = defaultdict(list)
    for attempt in attempts:
        by_skill[attempt.skill].append(attempt)
    return [_skill_stat(skill, items) for skill, items in sorted(by_skill.items())]


def class_skill_stats(students: list[StudentStats]) -> list[SkillStat]:
    """Aggregate students' results per skill.

    The success rate counts every attempt; mastery is the mean of the
    students' masteries, so each student weighs the same.

    Args:
        students: Per-student results.

    Returns:
        One entry per skill, sorted by skill tag.
    """
    by_skill: dict[str, list[SkillStat]] = defaultdict(list)
    for student in students:
        for stat in student.skills:
            by_skill[stat.skill].append(stat)
    result = []
    for skill, stats in sorted(by_skill.items()):
        attempts = sum(s.attempts for s in stats)
        correct = sum(s.correct for s in stats)
        mastery = fmean(s.mastery for s in stats)
        result.append(
            SkillStat(
                skill=skill,
                attempts=attempts,
                correct=correct,
                success_rate=round(correct / attempts, RATIO_DECIMALS),
                mastery=round(mastery, RATIO_DECIMALS),
                level=mastery_level(mastery),
            )
        )
    return result


def weak_skills(skills: list[SkillStat]) -> list[str]:
    """Pick the class skills that most need work.

    Args:
        skills: Class-level results.

    Returns:
        Up to `MAX_WEAK_SKILLS` tags not yet mastered, weakest first.
    """
    candidates = [s for s in skills if s.level != MasteryLevel.MASTERED]
    candidates.sort(key=lambda s: (s.mastery, s.skill))
    return [s.skill for s in candidates[:MAX_WEAK_SKILLS]]


def misconception_stats(attempts: list[Attempt]) -> list[MisconceptionStat]:
    """Count the misconceptions of wrong MCQ answers.

    Args:
        attempts: Answered attempts of the class.

    Returns:
        The most frequent misconceptions, with the number of students concerned.
    """
    counts: Counter[tuple[str, str]] = Counter()
    students: dict[tuple[str, str], set[int]] = defaultdict(set)
    for attempt in attempts:
        if attempt.misconception:
            key = (attempt.misconception, attempt.skill)
            counts[key] += 1
            students[key].add(attempt.student_id)
    return [
        MisconceptionStat(
            misconception=tag, skill=skill, count=count, students=len(students[(tag, skill)])
        )
        for (tag, skill), count in counts.most_common(MAX_MISCONCEPTIONS)
    ]


def _answer_text(exercise: Exercise, answer: str) -> str:
    """Show an MCQ answer as its option text, and other answers as typed.

    Args:
        exercise: Exercise answered.
        answer: Stored answer.

    Returns:
        Text readable by the teacher.
    """
    return answer_label(load_template(exercise.template), answer)


def wrong_answer_stats(
    attempts: list[Attempt], exercises: dict[int, Exercise]
) -> list[WrongAnswerStat]:
    """Find the wrong answers given several times to the same exercise.

    Args:
        attempts: Answered attempts of the class.
        exercises: Exercises by id.

    Returns:
        The most frequent repeated wrong answers.
    """
    counts = Counter(
        (a.exercise_id, a.answer) for a in attempts if a.correct is False and a.answer is not None
    )
    result: list[WrongAnswerStat] = []
    for (exercise_id, answer), count in counts.most_common():
        if count < MIN_REPEATED_WRONG_ANSWERS or len(result) == MAX_WRONG_ANSWERS:
            break
        exercise = exercises[exercise_id]
        result.append(
            WrongAnswerStat(
                exercise_id=exercise_id,
                skill=exercise.skill,
                prompt=str(exercise.template.get("prompt", "")),
                answer=_answer_text(exercise, answer),
                count=count,
            )
        )
    return result


def _class_attempts(
    db: Session,
    class_id: int,
    student_id: int | None = None,
    session_id: int | None = None,
) -> list[Attempt]:
    """Load the answered attempts of a class, oldest first.

    Args:
        db: Database session.
        class_id: Class identifier (authorization is the caller's job).
        student_id: Restrict to one student.
        session_id: Restrict to one session; `None` keeps every session.

    Returns:
        The attempts.
    """
    statement = (
        select(Attempt)
        .join(ExerciseSession, col(ExerciseSession.id) == col(Attempt.session_id))
        .where(ExerciseSession.class_id == class_id, col(Attempt.answered_at).is_not(None))
        .order_by(col(Attempt.answered_at), col(Attempt.id))
    )
    if student_id is not None:
        statement = statement.where(Attempt.student_id == student_id)
    if session_id is not None:
        statement = statement.where(Attempt.session_id == session_id)
    return list(db.exec(statement).all())


def _latest_answered_session(
    db: Session, class_id: int, student_id: int | None, *, only_class_sessions: bool = False
) -> int | None:
    """Session that holds the most recent answered attempt of the class.

    Args:
        db: Database session.
        class_id: Class identifier.
        student_id: Restrict to one student.
        only_class_sessions: Ignore the private remediation sessions (D-44).

    Returns:
        The session identifier, or `None` when nothing was answered yet.
    """
    statement = (
        select(Attempt.session_id)
        .join(ExerciseSession, col(ExerciseSession.id) == col(Attempt.session_id))
        .where(ExerciseSession.class_id == class_id, col(Attempt.answered_at).is_not(None))
        .order_by(col(Attempt.answered_at).desc(), col(Attempt.id).desc())
        .limit(1)
    )
    if student_id is not None:
        statement = statement.where(Attempt.student_id == student_id)
    if only_class_sessions:
        statement = statement.where(col(Attempt.session_id).not_in(select(Remediation.session_id)))
    return db.exec(statement).first()


def _validate_class_session(db: Session, class_id: int, session_id: int) -> int:
    """Check that a requested session belongs to the class.

    Args:
        db: Database session.
        class_id: Class identifier.
        session_id: Requested session.

    Returns:
        The session identifier.

    Raises:
        NotFoundError: If the session does not exist or is in another class.
    """
    session = db.get(ExerciseSession, session_id)
    if session is None or session.class_id != class_id:
        raise NotFoundError("Session not found in this class")
    return session_id


def _resolve_scope(
    db: Session,
    class_id: int,
    student_id: int | None,
    scope: StatsFilter,
    *,
    only_class_sessions: bool = False,
) -> int | None:
    """Session the statistics are scoped to, or `None` when every session counts.

    Args:
        db: Database session.
        class_id: Class identifier.
        student_id: Restrict the latest session to one student.
        scope: Requested scope.
        only_class_sessions: The default "latest" ignores private remediation sessions.

    Returns:
        The session identifier, or `None`.
    """
    if scope is StatsScope.ALL:
        return None
    if isinstance(scope, int):
        return _validate_class_session(db, class_id, scope)
    return _latest_answered_session(
        db, class_id, student_id, only_class_sessions=only_class_sessions
    )


def _scoped_attempts(
    db: Session,
    class_id: int,
    student_id: int | None,
    scope: StatsFilter,
    *,
    only_class_sessions: bool = False,
) -> tuple[list[Attempt], int | None]:
    """Attempts the statistics are computed on, with the session they come from.

    Args:
        db: Database session.
        class_id: Class identifier.
        student_id: Restrict to one student.
        scope: Requested scope.
        only_class_sessions: The default "latest" ignores private remediation sessions.

    Returns:
        The answered attempts, oldest first, and the session they belong to.
        Both are empty when a session was requested but nothing was answered in it.
    """
    session_id = _resolve_scope(
        db, class_id, student_id, scope, only_class_sessions=only_class_sessions
    )
    if scope is not StatsScope.ALL and session_id is None:
        return [], None
    return _class_attempts(db, class_id, student_id, session_id), session_id


def _student_stats(student: User, attempts: list[Attempt]) -> StudentStats:
    """Build one student's results.

    Args:
        student: The student.
        attempts: Their answered attempts, oldest first.

    Returns:
        The per-skill results.
    """
    if student.id is None:
        raise ValueError("Student must be persisted")
    return StudentStats(
        student_id=student.id,
        display_name=student.display_name,
        answered=len(attempts),
        skills=skill_stats(attempts),
    )


def class_stats(
    db: Session, teacher: User, class_id: int, *, scope: StatsFilter = StatsScope.LATEST
) -> ClassStats:
    """Compute the dashboard of a class (STAT-01, STAT-02).

    The default scope ignores the students' private remediation sessions, which the
    teacher's session list does not show either (D-44, D-56).

    Args:
        db: Database session.
        teacher: Current user; must own the class.
        class_id: Class identifier.
        scope: Sessions to compute on, by default the class session answered most recently.

    Returns:
        Class and per-student results, weak skills, misconceptions and wrong answers.
    """
    get_owned_class(db, teacher, class_id)
    attempts, session_id = _scoped_attempts(db, class_id, None, scope, only_class_sessions=True)
    by_student: dict[int, list[Attempt]] = defaultdict(list)
    for attempt in attempts:
        by_student[attempt.student_id].append(attempt)
    students = [
        _student_stats(s, by_student.get(s.id or 0, []))
        for s in list_students(db, teacher, class_id)
    ]
    skills = class_skill_stats(students)
    exercise_ids = {a.exercise_id for a in attempts}
    exercises = {
        e.id: e
        for e in db.exec(select(Exercise).where(col(Exercise.id).in_(exercise_ids))).all()
        if e.id is not None
    }
    return ClassStats(
        class_id=class_id,
        session_id=session_id,
        answered=len(attempts),
        skills=skills,
        students=students,
        weak_skills=weak_skills(skills),
        misconceptions=misconception_stats(attempts),
        wrong_answers=wrong_answer_stats(attempts, exercises),
    )


def my_stats(
    db: Session, student: User, class_id: int, *, scope: StatsFilter = StatsScope.LATEST
) -> MyStatsOut:
    """Return the student's own mastery per skill in a class (STAT-04).

    The default scope includes the student's private remediation session, so
    practising a gap changes what they see (REM-03).

    Args:
        db: Database session.
        student: Current user; must be a member of the class.
        class_id: Class identifier.
        scope: Sessions to compute on, by default the session they answered last.

    Returns:
        The student's per-skill results and the session they come from.
    """
    ensure_role(student, UserRole.STUDENT)
    get_class_for_user(db, student, class_id)
    if student.id is None:
        raise ValueError("Student must be persisted")
    attempts, session_id = _scoped_attempts(db, class_id, student.id, scope)
    stats = _student_stats(student, attempts)
    return MyStatsOut(**stats.model_dump(), session_id=session_id)
