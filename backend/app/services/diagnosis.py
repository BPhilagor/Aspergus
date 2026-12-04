"""Diagnosis agent: a short summary of class gaps for the teacher (STAT-03).

The statistics are computed by code (`services/stats.py`); the model only
turns them into words. Student names are pseudonymized before sending and
restored in the reply for the teacher (PRIV-01, PRIV-02).
"""

import logging
from typing import Final

from sqlmodel import Session

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.prompts import load_prompt
from app.models.user import User
from app.schemas.diagnosis import DiagnosisOut
from app.schemas.stats import ClassStats, MasteryLevel
from app.services.exceptions import InvalidInputError
from app.services.privacy import class_pseudonymizer
from app.services.stats import StatsScope, class_stats

logger = logging.getLogger(__name__)

DIAGNOSIS_TEMPERATURE: Final[float] = 0.3
DIAGNOSIS_MAX_TOKENS: Final[int] = 400
SYSTEM_PROMPT: Final[str] = "diagnosis_system"
CONTEXT_PROMPT: Final[str] = "diagnosis_context"
PERCENT: Final[int] = 100
NONE: Final[str] = "(none)"


def _lines(items: list[str]) -> str:
    """Render a bullet list, or a "none" marker.

    Args:
        items: Lines to render.

    Returns:
        The list text.
    """
    return "\n".join(f"- {item}" for item in items) or NONE


def diagnosis_context(stats: ClassStats) -> str:
    """Describe the class statistics for the model.

    Args:
        stats: Class statistics computed by code.

    Returns:
        The rendered context message.
    """
    skills = [
        f"{s.skill}: mastery {round(s.mastery * PERCENT)}, success "
        f"{round(s.success_rate * PERCENT)}%, {s.attempts} attempts"
        for s in stats.skills
    ]
    misconceptions = [
        f"{m.misconception} (skill {m.skill}): {m.count} times, {m.students} students"
        for m in stats.misconceptions
    ]
    wrong = [
        f'"{w.answer}" given {w.count} times to: {w.prompt} (skill {w.skill})'
        for w in stats.wrong_answers
    ]
    students = []
    for student in stats.students:
        weak = [s.skill for s in student.skills if s.level == MasteryLevel.WEAK]
        if weak:
            students.append(f"{student.display_name}: {', '.join(weak)}")
    return load_prompt(CONTEXT_PROMPT).render(
        answered=str(stats.answered),
        skills=_lines(skills),
        weak_skills=", ".join(stats.weak_skills) or NONE,
        misconceptions=_lines(misconceptions),
        wrong_answers=_lines(wrong),
        students=_lines(students),
    )


def diagnose_class(
    db: Session, llm: LLMClient, settings: Settings, *, teacher: User, class_id: int
) -> DiagnosisOut:
    """Summarize the gaps of a class in the teacher's language.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (generation model ID).
        teacher: Current user; must own the class.
        class_id: Class identifier.

    Returns:
        The summary with real names restored, and the sanitized payload.

    Raises:
        InvalidInputError: If the class has no answers yet (no model call).
    """
    stats = class_stats(db, teacher, class_id, scope=StatsScope.ALL)
    if stats.answered == 0:
        raise InvalidInputError("The class has no answers to analyse yet")
    system = load_prompt(SYSTEM_PROMPT).render(language=LANGUAGE_NAMES[teacher.language])
    messages = [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=diagnosis_context(stats)),
    ]
    privacy = class_pseudonymizer(db, class_id)
    result = llm.complete(
        messages,
        settings.llm_model_generation,
        privacy,
        DIAGNOSIS_TEMPERATURE,
        DIAGNOSIS_MAX_TOKENS,
    )
    logger.info("Diagnosed class_id=%s model=%s", class_id, result.model)
    return DiagnosisOut(
        summary=privacy.reidentify(result.content.strip()),
        model=result.model,
        prompt_version=load_prompt(SYSTEM_PROMPT).label,
        sent_to_model=result.sent_messages,
    )
