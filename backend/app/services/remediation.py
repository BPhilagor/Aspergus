"""Remediation: a theory reminder and targeted practice on weak skills (REM-01..03).

Exercises come from **validated** templates of the class (teacher-written or
approved generated ones), so remediation never shows unreviewed LLM output
(GEN-04). Parametric templates give new values on every attempt. The reminder
is written by the model from course excerpts; if the model is unavailable, the
review is still created without it.
"""

import logging
from collections.abc import Sequence
from typing import Final

from sqlmodel import Session, col, select

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.prompts import load_prompt
from app.llm.retrieval import retrieve, skill_words
from app.models.remediation import Remediation
from app.models.session import Attempt, Exercise, ExerciseSession
from app.models.user import Language, User, UserRole
from app.schemas.remediation import RemediationOut, RemediationRequest
from app.schemas.stats import MasteryLevel, SkillStat
from app.services.auth import ensure_role
from app.services.citations import (
    NO_EXCERPT,
    cited_labels,
    format_excerpts,
    retrieved_labels,
    sources_for_labels,
)
from app.services.documents import session_chunks
from app.services.exceptions import (
    ErrorCode,
    ExternalServiceError,
    InvalidInputError,
    NotFoundError,
)
from app.services.privacy import class_pseudonymizer
from app.services.sessions import get_visible_session
from app.services.stats import required_attempts, skill_stats, student_session_attempts

logger = logging.getLogger(__name__)

EXERCISES_PER_SKILL: Final[int] = 3
MAX_EXAMPLES_PER_SKILL: Final[int] = 2
REMINDER_TEMPERATURE: Final[float] = 0.4
REMINDER_MAX_TOKENS: Final[int] = 500
SYSTEM_PROMPT: Final[str] = "remediation_system"
CONTEXT_PROMPT: Final[str] = "remediation_context"
REVIEW_TITLE_PREFIX: Final[str] = "Review: "


def pick_exercises(candidates: Sequence[Exercise], missed: set[int], count: int) -> list[Exercise]:
    """Pick practice exercises for one skill, missed ones first, cycling if too few.

    Args:
        candidates: Validated exercises of the skill, in class order.
        missed: Ids of exercises the student answered wrongly.
        count: Number wanted.

    Returns:
        Up to `count` exercises (empty if there is no candidate).
    """
    if not candidates:
        return []
    ordered = sorted(candidates, key=lambda e: e.id not in missed)
    return [ordered[i % len(ordered)] for i in range(count)]


def _class_exercises(db: Session, class_id: int, skills: list[str]) -> list[Exercise]:
    """Load the validated exercises of the class's regular sessions for some skills.

    Args:
        db: Database session.
        class_id: Class identifier.
        skills: Skill tags.

    Returns:
        The exercises, in session and position order.
    """
    statement = (
        select(Exercise)
        .join(ExerciseSession, col(ExerciseSession.id) == col(Exercise.session_id))
        .where(
            ExerciseSession.class_id == class_id,
            col(ExerciseSession.id).not_in(select(Remediation.session_id)),
            col(Exercise.validated).is_(True),
            col(Exercise.skill).in_(skills),
        )
        .order_by(col(Exercise.session_id), col(Exercise.position))
    )
    return list(db.exec(statement).all())


def _student_mistakes(
    db: Session, student_id: int, skills: list[str]
) -> tuple[set[int], list[str]]:
    """Find the exercises a student missed and their misconceptions.

    Args:
        db: Database session.
        student_id: Student identifier.
        skills: Skill tags.

    Returns:
        Ids of missed exercises, and distinct misconception tags.
    """
    statement = select(Attempt).where(
        Attempt.student_id == student_id,
        col(Attempt.correct).is_(False),
        col(Attempt.skill).in_(skills),
    )
    wrong = db.exec(statement).all()
    misconceptions = list(dict.fromkeys(a.misconception for a in wrong if a.misconception))
    return {a.exercise_id for a in wrong}, misconceptions


def _bullets(items: list[str]) -> str:
    """Render a bullet list, or a "none" marker.

    Args:
        items: Lines.

    Returns:
        The list text.
    """
    return "\n".join(f"- {item}" for item in items) or NO_EXCERPT


def _template_texts(exercises: list[Exercise], field: str) -> list[str]:
    """Collect a text field of the chosen templates, without duplicates.

    Args:
        exercises: Chosen exercises.
        field: ``"prompt"`` or ``"hints"``.

    Returns:
        The texts.
    """
    texts: list[str] = []
    for exercise in exercises:
        value = exercise.template.get(field)
        texts.extend(str(v) for v in (value if isinstance(value, list) else [value]) if v)
    return list(dict.fromkeys(texts))


def reminder_messages(
    student: User,
    skills: list[str],
    misconceptions: list[str],
    exercises: list[Exercise],
    excerpts: str,
) -> list[ChatMessage]:
    """Build the messages asking for the theory reminder.

    Args:
        student: The student (reply language).
        skills: Skills to review.
        misconceptions: The student's typical mistakes.
        exercises: Practice exercises (examples and hints).
        excerpts: Rendered course excerpts.

    Returns:
        The messages to send (before sanitization by the client).
    """
    examples = _template_texts(exercises, "prompt")[: MAX_EXAMPLES_PER_SKILL * len(skills)]
    context = load_prompt(CONTEXT_PROMPT).render(
        skills=", ".join(skills),
        misconceptions=_bullets(misconceptions),
        examples=_bullets(examples),
        hints=_bullets(_template_texts(exercises, "hints")),
        excerpts=excerpts,
    )
    system = load_prompt(SYSTEM_PROMPT).render(language=LANGUAGE_NAMES[student.language])
    return [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=context),
    ]


def _ask_reminder(
    db: Session, llm: LLMClient, settings: Settings, *, class_id: int, messages: list[ChatMessage]
) -> tuple[str, str, list[ChatMessage]] | None:
    """Ask the model for the reminder; a model failure is not fatal.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (generation model ID).
        class_id: Class of the student (privacy layer).
        messages: Prompt.

    Returns:
        The reminder (names restored), the model ID and the sanitized payload,
        or None if the model is unavailable.
    """
    privacy = class_pseudonymizer(db, class_id)
    try:
        result = llm.complete(
            messages,
            settings.llm_model_generation,
            privacy,
            REMINDER_TEMPERATURE,
            REMINDER_MAX_TOKENS,
        )
    except ExternalServiceError:
        logger.warning("Reminder unavailable for class_id=%s; review created without it", class_id)
        return None
    return privacy.reidentify(result.content.strip()), result.model, result.sent_messages


def _create_session(
    db: Session, class_id: int, skills: list[str], exercises: list[Exercise]
) -> ExerciseSession:
    """Create the private, published session holding copies of the chosen exercises.

    Args:
        db: Database session.
        class_id: Class identifier.
        skills: Reviewed skills (for the title).
        exercises: Chosen exercises, in order.

    Returns:
        The flushed session.
    """
    language = Language(str(exercises[0].template.get("language")))
    session = ExerciseSession(
        class_id=class_id,
        title=REVIEW_TITLE_PREFIX + ", ".join(skills),
        language=language,
        published=True,
    )
    db.add(session)
    db.flush()
    if session.id is None:
        raise RuntimeError("Session id not assigned")
    db.add_all(
        Exercise(
            session_id=session.id,
            position=position,
            template=dict(source.template),
            skill=source.skill,
            origin=source.origin,
            validated=True,
        )
        for position, source in enumerate(exercises)
    )
    return session


def reviewable_skills(skills: list[SkillStat]) -> set[str]:
    """Skills a student may choose to review: those not mastered yet.

    Args:
        skills: The student's per-skill results in a session.

    Returns:
        Their tags.
    """
    return {s.skill for s in skills if s.level != MasteryLevel.MASTERED}


def _chosen_skills(
    db: Session, student_id: int, session_id: int, requested: list[str]
) -> list[str]:
    """Validate the skills a student asked to review in a session.

    Args:
        db: Database session.
        student_id: Student identifier.
        session_id: Source session.
        requested: Skills chosen by the student.

    Returns:
        The distinct chosen skills, in the requested order.

    Raises:
        InvalidInputError: If nothing needs review, or a skill is mastered or unknown.
    """
    attempts = student_session_attempts(db, student_id, session_id)
    allowed = reviewable_skills(skill_stats(attempts, required_attempts(db, session_id)))
    if not allowed:
        raise InvalidInputError(
            "Every practised skill is mastered: nothing to review", ErrorCode.NOTHING_TO_REVIEW
        )
    chosen = list(dict.fromkeys(requested))
    if not set(chosen) <= allowed:
        raise InvalidInputError(
            "Only skills not yet mastered in this session can be reviewed",
            ErrorCode.SKILL_NOT_REVIEWABLE,
        )
    return chosen


def _source_session(db: Session, student: User, session_id: int) -> ExerciseSession:
    """Load the class session a student starts a review from.

    Args:
        db: Database session.
        student: Current user; must be a student who can see the session.
        session_id: Requested session.

    Returns:
        The session.

    Raises:
        NotFoundError: If it is not visible, or is itself a review session.
    """
    ensure_role(student, UserRole.STUDENT)
    session = get_visible_session(db, student, session_id)
    is_review = db.exec(select(Remediation.id).where(Remediation.session_id == session_id)).first()
    if is_review is not None:
        raise NotFoundError("Session not found")
    return session


def start_remediation(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    student: User,
    session_id: int,
    request: RemediationRequest,
) -> RemediationOut:
    """Build a review of the skills a student chose in a session (REM-01, REM-02).

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (model ID).
        student: Current user; must see the session.
        session_id: Class session the review is started from.
        request: Skills to review, all not mastered in that session.

    Returns:
        The review with its reminder (if the model answered) and its session.

    Raises:
        InvalidInputError: If a skill cannot be reviewed or no exercise exists for it.
    """
    source = _source_session(db, student, session_id)
    if student.id is None:
        raise ValueError("Student must be persisted")
    skills = _chosen_skills(db, student.id, session_id, request.skills)
    class_id = source.class_id
    missed, misconceptions = _student_mistakes(db, student.id, skills)
    available = _class_exercises(db, class_id, skills)
    exercises = [
        exercise
        for skill in skills
        for exercise in pick_exercises(
            [e for e in available if e.skill == skill], missed, EXERCISES_PER_SKILL
        )
    ]
    if not exercises:
        raise InvalidInputError(
            "No validated exercise of the class practises these skills",
            ErrorCode.NO_PRACTICE_EXERCISE,
        )
    query = " ".join(skill_words(tag) for tag in [*skills, *misconceptions])
    retrieved = retrieve(session_chunks(db, session_id), query)
    messages = reminder_messages(
        student, skills, misconceptions, exercises, format_excerpts(retrieved)
    )
    answer = _ask_reminder(db, llm, settings, class_id=class_id, messages=messages)
    session = _create_session(db, class_id, skills, exercises)
    if session.id is None:
        raise RuntimeError("Session id not assigned")
    review = Remediation(
        class_id=class_id,
        student_id=student.id,
        session_id=session.id,
        source_session_id=session_id,
        skills=skills,
        reminder=answer[0] if answer else None,
        citations=cited_labels(answer[0], retrieved_labels(retrieved)) if answer else [],
        model=answer[1] if answer else None,
        prompt_version=load_prompt(SYSTEM_PROMPT).label if answer else None,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    logger.info("Remediation id=%s skills=%d exercises=%d", review.id, len(skills), len(exercises))
    out = to_remediation_out(db, review)
    return out.model_copy(update={"sent_to_model": answer[2] if answer else []})


def to_remediation_out(db: Session, review: Remediation) -> RemediationOut:
    """Build the public view of a review.

    Args:
        db: Database session.
        review: Stored review.

    Returns:
        The response schema, with sources resolved from the stored citations.
    """
    if review.id is None:
        raise ValueError("Remediation must be persisted")
    count = len(db.exec(select(Exercise.id).where(Exercise.session_id == review.session_id)).all())
    return RemediationOut(
        id=review.id,
        class_id=review.class_id,
        session_id=review.session_id,
        source_session_id=review.source_session_id,
        skills=review.skills,
        reminder=review.reminder,
        sources=sources_for_labels(db, review.citations),
        model=review.model,
        exercise_count=count,
        created_at=review.created_at,
    )


def get_remediation(db: Session, student: User, remediation_id: int) -> RemediationOut:
    """Return one of the student's reviews.

    Args:
        db: Database session.
        student: Current user.
        remediation_id: Review identifier.

    Returns:
        The review.

    Raises:
        NotFoundError: If it does not exist or belongs to someone else.
    """
    review = db.get(Remediation, remediation_id)
    if review is None or review.student_id != student.id:
        raise NotFoundError("Review not found")
    return to_remediation_out(db, review)


def list_remediations(db: Session, student: User, session_id: int) -> list[RemediationOut]:
    """List the student's reviews started from a session, newest first.

    Args:
        db: Database session.
        student: Current user; must be a student who can see the session.
        session_id: Source session.

    Returns:
        The reviews.
    """
    _source_session(db, student, session_id)
    statement = (
        select(Remediation)
        .where(Remediation.source_session_id == session_id, Remediation.student_id == student.id)
        .order_by(col(Remediation.id).desc())
    )
    return [to_remediation_out(db, r) for r in db.exec(statement).all()]
