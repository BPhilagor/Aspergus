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
from app.schemas.stats import ClassStats, StudentStats
from app.services.exceptions import InvalidInputError
from app.services.privacy import class_pseudonymizer
from app.services.stats import StatsFilter, StatsScope, class_stats

logger = logging.getLogger(__name__)

DIAGNOSIS_TEMPERATURE: Final[float] = 0.3
DIAGNOSIS_MAX_TOKENS: Final[int] = 400
SYSTEM_PROMPT: Final[str] = "diagnosis_system"
CONTEXT_PROMPT: Final[str] = "diagnosis_context"
PERCENT: Final[int] = 100
NONE: Final[str] = "(none)"
MAX_LISTED_ABSENT: Final[int] = 8
"""Above this many students without answers, only their number is given."""


def _lines(items: list[str]) -> str:
    """Render a bullet list, or a "none" marker.

    Args:
        items: Lines to render.

    Returns:
        The list text.
    """
    return "\n".join(f"- {item}" for item in items) or NONE


def _class_skill_lines(stats: ClassStats) -> list[str]:
    """Describe the class results per skill, with how many students they cover.

    Args:
        stats: Class statistics computed by code.

    Returns:
        One line per skill.
    """
    class_size = len(stats.students)
    lines = []
    for skill in stats.skills:
        tried = sum(
            1 for student in stats.students if any(s.skill == skill.skill for s in student.skills)
        )
        lines.append(
            f"{skill.skill}: mastery {round(skill.mastery * PERCENT)}, success "
            f"{round(skill.success_rate * PERCENT)}%, {skill.attempts} attempts, "
            f"answered by {tried} of {class_size} students"
        )
    return lines


def _student_line(student: StudentStats, class_skills: list[str]) -> str:
    """Describe one student's results per skill and the skills they have not tried.

    Args:
        student: The student's results; they answered at least once.
        class_skills: Skill tags of the class results, in order.

    Returns:
        The student's line.
    """
    results = [
        f"{s.skill}: {s.level.value}, mastery {round(s.mastery * PERCENT)}, "
        f"{s.correct}/{s.attempts} correct"
        for s in student.skills
    ]
    tried = {s.skill for s in student.skills}
    untried = [skill for skill in class_skills if skill not in tried]
    return (
        f"{student.display_name} (answers: {student.answered}): {'; '.join(results)}. "
        f"Not tried: {', '.join(untried) or NONE}"
    )


def _absent_text(absent: list[str]) -> str:
    """List the students without answers, or only count them when they are many.

    Args:
        absent: Names of the students who have not answered.

    Returns:
        The rendered list or count.
    """
    if len(absent) > MAX_LISTED_ABSENT:
        return f"{len(absent)} students (too many to name: most of the class has not started)"
    return _lines(absent)


def diagnosis_context(stats: ClassStats) -> str:
    """Describe the class statistics for the model, student by student.

    Args:
        stats: Class statistics computed by code.

    Returns:
        The rendered context message.
    """
    misconceptions = [
        f"{m.misconception} (skill {m.skill}): {m.count} times, {m.students} students"
        for m in stats.misconceptions
    ]
    wrong = [
        f'"{w.answer}" given {w.count} times to: {w.prompt} (skill {w.skill})'
        for w in stats.wrong_answers
    ]
    participants = [s for s in stats.students if s.answered > 0]
    absent = [s.display_name for s in stats.students if s.answered == 0]
    class_skills = [s.skill for s in stats.skills]
    return load_prompt(CONTEXT_PROMPT).render(
        class_size=str(len(stats.students)),
        participants=str(len(participants)),
        participant_names=", ".join(s.display_name for s in participants) or NONE,
        absent=_absent_text(absent),
        answered=str(stats.answered),
        skills=_lines(_class_skill_lines(stats)),
        weak_skills=", ".join(stats.weak_skills) or NONE,
        misconceptions=_lines(misconceptions),
        wrong_answers=_lines(wrong),
        students=_lines([_student_line(s, class_skills) for s in participants]),
    )


def diagnose_class(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    teacher: User,
    class_id: int,
    scope: StatsFilter = StatsScope.LATEST,
) -> DiagnosisOut:
    """Summarize the gaps of a class in the teacher's language.

    The statistics are those of the dashboard scope the teacher is looking at (D-67).

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (generation model ID).
        teacher: Current user; must own the class.
        class_id: Class identifier.
        scope: Sessions to analyse, by default the class session answered most recently.

    Returns:
        The summary with real names restored, and the sanitized payload.

    Raises:
        InvalidInputError: If the scope has no answers yet (no model call).
    """
    stats = class_stats(db, teacher, class_id, scope=scope)
    if stats.answered == 0:
        raise InvalidInputError("The class has no answers to analyse in this scope yet")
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
    logger.info(
        "Diagnosed class_id=%s session_id=%s model=%s", class_id, stats.session_id, result.model
    )
    return DiagnosisOut(
        summary=privacy.reidentify(result.content.strip()),
        model=result.model,
        prompt_version=load_prompt(SYSTEM_PROMPT).label,
        sent_to_model=result.sent_messages,
    )
