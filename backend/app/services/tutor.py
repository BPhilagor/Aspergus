"""Tutor rules applied by the assistant next to an exercise (TUT-01..04, TUT-06).

While the exercise is pending, the model never receives the solution or the
explanation, and any number equal to the solution is redacted from its reply.
After the answer, it receives both, so it can explain the mistake.
"""

import re
from dataclasses import dataclass
from typing import Final

from sqlmodel import Session

from app.llm.privacy import Pseudonymizer
from app.llm.prompts import load_prompt
from app.llm.retrieval import RetrievedChunk, retrieve, skill_words
from app.models.session import Attempt, ExerciseSession
from app.models.user import User
from app.schemas.exercise import ExerciseInstance
from app.services.citations import NO_EXCERPT, format_excerpts
from app.services.documents import session_chunks
from app.services.exceptions import InvalidInputError, NotFoundError
from app.services.exercise_engine import expected_answer, parse_numeric_answer
from app.services.solving import get_own_attempt, rebuild_instance
from app.services.translation_store import template_localizer

REDACTED: Final[str] = "[…]"
NUMBER_PATTERN: Final[re.Pattern[str]] = re.compile(r"-?\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?")
ANSWER_EPSILON: Final[float] = 1e-6
SAFE_CUT_PATTERN: Final[re.Pattern[str]] = re.compile(r"(?<=[^\d/\s])\s+")


def redact_solution(text: str, solution: float | None) -> str:
    """Hide every number in a reply that equals the solution (TUT-02 guard).

    Args:
        text: Model reply.
        solution: Numeric solution, or None for MCQs.

    Returns:
        The reply with matching numbers replaced by `REDACTED`.
    """
    if solution is None:
        return text

    def replace(match: re.Match[str]) -> str:
        try:
            value = parse_numeric_answer(match.group(0))
        except InvalidInputError:
            return match.group(0)
        return REDACTED if abs(value - solution) < ANSWER_EPSILON else match.group(0)

    return NUMBER_PATTERN.sub(replace, text)


def retrieval_query(instance: ExerciseInstance, question: str) -> str:
    """Build the BM25 query from the exercise and the question.

    The skill tag and the teacher's hints are included because they are
    usually written in the course language, while the student may ask in
    another language (TUT-04).

    Args:
        instance: Current instance.
        question: Student question.

    Returns:
        The query text.
    """
    return " ".join(
        [instance.prompt, skill_words(instance.template.skill), *instance.hints, question]
    )


def _student_status(attempt: Attempt, instance: ExerciseInstance) -> str:
    """Describe where the student stands, without the solution while pending.

    Args:
        attempt: Current attempt.
        instance: Rebuilt instance.

    Returns:
        A short status text for the context message.
    """
    if attempt.answered_at is None:
        return "has not answered yet. You do not know the final answer: do not compute it for them."
    verdict = "correct" if attempt.correct else "wrong"
    return (
        f"answered '{attempt.answer}', which is {verdict}. The expected answer was "
        f"{expected_answer(instance)}. Explanation: {instance.explanation}"
    )


def context_message(
    attempt: Attempt, instance: ExerciseInstance, retrieved: list[RetrievedChunk]
) -> str:
    """Build the context message: exercise, hints, status and excerpts.

    Args:
        attempt: Current attempt.
        instance: Rebuilt instance.
        retrieved: Relevant course chunks.

    Returns:
        The rendered context.
    """
    template = instance.template
    options = "\n".join(f"- {o.text}" for o in instance.options)
    return load_prompt("tutor_context").render(
        exercise_type=template.type,
        skill=template.skill,
        prompt=instance.prompt,
        options=f"Options:\n{options}\n" if options else "",
        hints="\n".join(f"- {h}" for h in instance.hints) or NO_EXCERPT,
        status=_student_status(attempt, instance),
        excerpts=format_excerpts(retrieved),
    )


def split_safe(buffer: str) -> tuple[str, str]:
    """Split streamed text into a part safe to show now and a part kept back.

    The cut is made after the last whitespace that follows neither a digit nor
    a slash, so a number (``3 / 4``) or a pseudonym (``Student_12``) is never
    split between two segments.

    Args:
        buffer: Text received and not shown yet.

    Returns:
        The safe prefix (possibly empty) and the rest.
    """
    cut = 0
    for match in SAFE_CUT_PATTERN.finditer(buffer):
        cut = match.end()
    return buffer[:cut], buffer[cut:]


@dataclass(frozen=True)
class ExerciseContext:
    """What the assistant knows about the exercise the student is solving."""

    attempt_id: int
    session_id: int
    text: str
    """Rendered exercise context, without the solution while pending."""
    retrieved: list[RetrievedChunk]
    solution: float | None
    """Numeric solution to redact while the attempt is pending, else None."""

    def display_text(self, model_text: str, privacy: Pseudonymizer) -> str:
        """Turn model text into what the student sees: solution redacted, names restored.

        Args:
            model_text: Raw model text (a whole reply or a safe segment of it).
            privacy: Pseudonymizer of the request.

        Returns:
            The text to display.
        """
        return privacy.reidentify(redact_solution(model_text, self.solution))


def exercise_context(db: Session, student: User, attempt_id: int, question: str) -> ExerciseContext:
    """Check access and describe the student's current exercise.

    Args:
        db: Database session.
        student: Current user; must own the attempt.
        attempt_id: Attempt shown by the player.
        question: The student's message, used to find course excerpts.

    Returns:
        The exercise context.

    Raises:
        NotFoundError: If the attempt is not the student's.
    """
    attempt, exercise = get_own_attempt(db, student, attempt_id)
    session = db.get(ExerciseSession, attempt.session_id)
    if session is None or session.id is None:
        raise NotFoundError("Session not found")
    instance = rebuild_instance(attempt, exercise, template_localizer(db, student))
    retrieved = retrieve(
        session_chunks(db, attempt.session_id), retrieval_query(instance, question)
    )
    pending = attempt.answered_at is None
    return ExerciseContext(
        attempt_id=attempt_id,
        session_id=session.id,
        text=context_message(attempt, instance, retrieved),
        retrieved=retrieved,
        solution=instance.numeric_answer if pending else None,
    )
