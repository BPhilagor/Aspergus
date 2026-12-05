"""Practice plan: from the class results to a draft practice session (STAT-05).

The statistics are computed by code; the model chooses what to train and
writes the objectives. Code checks that the chosen skills exist in the class,
creates the draft session, and the teacher then runs the exercise generator,
whose solutions are computed and checked by code (D-68).
"""

import difflib
import logging
import re
from typing import Final, Self

from pydantic import model_validator
from sqlmodel import Session

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.privacy import PSEUDONYM_PREFIX, Pseudonymizer
from app.llm.prompts import load_prompt
from app.llm.structured import complete_structured
from app.models.session import ExerciseSession
from app.models.user import Language, User
from app.schemas.exercise import MAX_DIFFICULTY, MIN_DIFFICULTY
from app.schemas.generation import MAX_TARGET_SKILLS
from app.schemas.practice import PracticePlan, PracticePlanOut
from app.schemas.session import SessionCreateRequest
from app.schemas.stats import ClassStats
from app.services.diagnosis import diagnosis_context
from app.services.exceptions import InvalidInputError
from app.services.privacy import class_pseudonymizer
from app.services.sessions import create_session
from app.services.stats import StatsFilter, StatsScope, class_stats

logger = logging.getLogger(__name__)

PLAN_PROMPT: Final[str] = "practice_plan"
PLAN_TEMPERATURE: Final[float] = 0.3
PLAN_MAX_TOKENS: Final[int] = 600
SKILL_MATCH_CUTOFF: Final[float] = 0.8
"""Similarity above which a misspelled skill tag is read as the closest class skill."""
SENTENCE_END: Final[re.Pattern[str]] = re.compile(r"(?<=[.!?])\s+")


def closest_skill(tag: str, allowed: list[str]) -> str:
    """Map a skill tag to the class skill it most likely means.

    The model sometimes corrects the spelling of a tag, which then matches nothing.

    Args:
        tag: Tag written by the model.
        allowed: Skill tags of the class.

    Returns:
        The tag itself if it is allowed or has no close match, else the closest allowed tag.
    """
    if tag in allowed:
        return tag
    matches = difflib.get_close_matches(tag, allowed, n=1, cutoff=SKILL_MATCH_CUTOFF)
    return matches[0] if matches else tag


def without_student_sentences(text: str) -> str:
    """Drop the sentences that mention a student pseudonym.

    Args:
        text: Text written by the model.

    Returns:
        The other sentences, joined by spaces.
    """
    sentences = SENTENCE_END.split(text.strip())
    return " ".join(s for s in sentences if PSEUDONYM_PREFIX not in s)


def checked_plan_schema(skills: list[str]) -> type[PracticePlan]:
    """Plan schema that also requires known skills and no student in the session texts.

    The title and objectives end up in exercises seen by every student, so they
    must not name anyone; the rationale, for the teacher only, may.

    Misspelled skills and sentences naming a student are repaired first; a failed
    check is then fed back to the model by `complete_structured`.

    Args:
        skills: Skill tags present in the class results.

    Returns:
        A schema accepting only these skills.
    """
    allowed = set(skills)

    class CheckedPlan(PracticePlan):
        @model_validator(mode="before")
        @classmethod
        def _repair(cls, data: object) -> object:
            if not isinstance(data, dict):
                return data
            repaired = dict(data)
            if isinstance(repaired.get("skills"), list):
                repaired["skills"] = [
                    closest_skill(tag, skills) if isinstance(tag, str) else tag
                    for tag in repaired["skills"]
                ]
            if isinstance(repaired.get("objectives"), str):
                repaired["objectives"] = without_student_sentences(repaired["objectives"])
            return repaired

        @model_validator(mode="after")
        def _known_skills(self) -> Self:
            if unknown := [skill for skill in self.skills if skill not in allowed]:
                raise ValueError(f"Unknown skills {unknown}: choose only among {sorted(allowed)}")
            if PSEUDONYM_PREFIX in self.title or PSEUDONYM_PREFIX in self.objectives:
                raise ValueError("The title and objectives must not mention any student")
            return self

    return CheckedPlan


def _plan_messages(stats: ClassStats, language: Language) -> list[ChatMessage]:
    """Build the planner prompt from the class statistics.

    Args:
        stats: Class statistics computed by code.
        language: Language of the planned session.

    Returns:
        The system and user messages.
    """
    system = load_prompt(PLAN_PROMPT).render(
        language=LANGUAGE_NAMES[language],
        max_skills=str(MAX_TARGET_SKILLS),
        skills=", ".join(s.skill for s in stats.skills),
        min_difficulty=str(MIN_DIFFICULTY),
        max_difficulty=str(MAX_DIFFICULTY),
    )
    return [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=diagnosis_context(stats)),
    ]


def _reidentified(plan: PracticePlan, privacy: Pseudonymizer) -> PracticePlan:
    """Restore real names in the texts of a plan, for the teacher.

    Args:
        plan: Plan written with pseudonyms.
        privacy: The class pseudonymizer used for the call.

    Returns:
        The plan with real names.
    """
    return plan.model_copy(
        update={
            "title": privacy.reidentify(plan.title),
            "objectives": privacy.reidentify(plan.objectives),
            "rationale": privacy.reidentify(plan.rationale),
        }
    )


def plan_practice_session(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    teacher: User,
    class_id: int,
    scope: StatsFilter = StatsScope.LATEST,
) -> PracticePlanOut:
    """Plan a practice session from the class results and create it as a draft.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (generation model ID).
        teacher: Current user; must own the class.
        class_id: Class identifier.
        scope: Results to plan from, by default the session answered most recently.

    Returns:
        The plan with real names, the draft session's id and the sanitized payload.

    Raises:
        InvalidInputError: If the scope has no answers yet (no model call).
        ExternalServiceError: If the model fails or keeps returning an invalid plan.
    """
    stats = class_stats(db, teacher, class_id, scope=scope)
    if stats.answered == 0:
        raise InvalidInputError("The class has no answers to plan from in this scope yet")
    source = db.get(ExerciseSession, stats.session_id) if stats.session_id else None
    language = source.language if source else teacher.language
    privacy = class_pseudonymizer(db, class_id)
    result = complete_structured(
        llm,
        _plan_messages(stats, language),
        checked_plan_schema([s.skill for s in stats.skills]),
        settings.llm_model_generation,
        privacy,
        temperature=PLAN_TEMPERATURE,
        max_tokens=PLAN_MAX_TOKENS,
    )
    plan = _reidentified(result.value, privacy)
    session = create_session(
        db, teacher, class_id, SessionCreateRequest(title=plan.title, language=language)
    )
    if session.id is None:
        raise ValueError("Session must be persisted")
    logger.info("Planned practice session_id=%s class_id=%s", session.id, class_id)
    return PracticePlanOut(
        **plan.model_dump(),
        session_id=session.id,
        language=language,
        source_session_id=stats.session_id,
        model=result.raw.model,
        prompt_version=load_prompt(PLAN_PROMPT).label,
        sent_to_model=result.raw.sent_messages,
    )
