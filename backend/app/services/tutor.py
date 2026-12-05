"""Socratic tutor next to the current exercise (TUT-01..04, TUT-06).

While the exercise is pending, the model never receives the solution or the
explanation, and any number equal to the solution is redacted from its reply.
After the answer, it receives both, so it can explain the mistake.
"""

import logging
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final

from sqlmodel import Session, col, select

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, ChatStream, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.privacy import Pseudonymizer
from app.llm.prompts import load_prompt
from app.llm.retrieval import RetrievedChunk, retrieve, skill_words
from app.models.session import Attempt, ExerciseSession
from app.models.tutor import TutorMessage
from app.models.user import User
from app.schemas.exercise import ExerciseInstance
from app.schemas.tutor import TutorDelta, TutorMessageOut, TutorReply
from app.services.citations import (
    NO_EXCERPT,
    cited_labels,
    format_excerpts,
    retrieved_labels,
    sources_for_labels,
)
from app.services.documents import session_chunks
from app.services.exceptions import InvalidInputError, NotFoundError
from app.services.exercise_engine import expected_answer, parse_numeric_answer
from app.services.privacy import class_pseudonymizer
from app.services.solving import get_own_attempt, rebuild_instance

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES: Final[int] = 8
TUTOR_TEMPERATURE: Final[float] = 0.4
TUTOR_MAX_TOKENS: Final[int] = 300
REDACTED: Final[str] = "[…]"
NUMBER_PATTERN: Final[re.Pattern[str]] = re.compile(r"-?\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?")
ANSWER_EPSILON: Final[float] = 1e-6
SAFE_CUT_PATTERN: Final[re.Pattern[str]] = re.compile(r"(?<=[^\d/\s])\s+")


class TutorRole:
    """Roles stored in `TutorMessage.role`."""

    STUDENT: Final[str] = "student"
    TUTOR: Final[str] = "tutor"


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


def list_messages(db: Session, student: User, attempt_id: int) -> list[TutorMessageOut]:
    """Return the tutor conversation of an attempt.

    Args:
        db: Database session.
        student: Current user; must own the attempt.
        attempt_id: Attempt identifier.

    Returns:
        The messages, oldest first.
    """
    get_own_attempt(db, student, attempt_id)
    return [TutorMessageOut.model_validate(m) for m in _history(db, attempt_id)]


def _history(db: Session, attempt_id: int) -> list[TutorMessage]:
    """Load the stored conversation of an attempt.

    Args:
        db: Database session.
        attempt_id: Attempt identifier.

    Returns:
        Messages, oldest first.
    """
    statement = (
        select(TutorMessage)
        .where(TutorMessage.attempt_id == attempt_id)
        .order_by(col(TutorMessage.id))
    )
    return list(db.exec(statement).all())


def build_tutor_messages(
    language_name: str, context: str, history: list[TutorMessage], question: str
) -> list[ChatMessage]:
    """Assemble the chat: system rules, exercise context, recent history, question.

    Args:
        language_name: English name of the reply language (TUT-04), for example "German".
        context: Rendered context message.
        history: Previous messages of the conversation.
        question: New question.

    Returns:
        The messages to send (before sanitization by the client).
    """
    system = load_prompt("tutor_system").render(language=language_name)
    messages = [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=context),
    ]
    for message in history[-MAX_HISTORY_MESSAGES:]:
        role = ChatRole.USER if message.role == TutorRole.STUDENT else ChatRole.ASSISTANT
        messages.append(ChatMessage(role=role, content=message.content))
    messages.append(ChatMessage(role=ChatRole.USER, content=question))
    return messages


@dataclass(frozen=True)
class _TutorTurn:
    """Everything needed to ask the model and store one exchange."""

    attempt_id: int
    student_id: int
    question: str
    messages: list[ChatMessage]
    retrieved: list[RetrievedChunk]
    privacy: Pseudonymizer
    solution: float | None
    """Numeric solution to redact while the attempt is pending, else None."""

    def display_text(self, model_text: str) -> str:
        """Turn model text into what the student sees: solution redacted, names restored.

        Args:
            model_text: Raw model text (a whole reply or a safe segment of it).

        Returns:
            The text to display.
        """
        return self.privacy.reidentify(redact_solution(model_text, self.solution))


def _prepare_turn(db: Session, student: User, attempt_id: int, question: str) -> _TutorTurn:
    """Check access and assemble the context of a tutor question.

    Args:
        db: Database session.
        student: Current user; must own the attempt.
        attempt_id: Attempt the question is about.
        question: The student's question.

    Returns:
        The prepared turn.

    Raises:
        NotFoundError: If the attempt is not the student's.
    """
    attempt, exercise = get_own_attempt(db, student, attempt_id)
    session = db.get(ExerciseSession, attempt.session_id)
    if session is None or student.id is None:
        raise NotFoundError("Session not found")
    instance = rebuild_instance(attempt, exercise)
    retrieved = retrieve(
        session_chunks(db, attempt.session_id), retrieval_query(instance, question)
    )
    context = context_message(attempt, instance, retrieved)
    pending = attempt.answered_at is None
    return _TutorTurn(
        attempt_id=attempt_id,
        student_id=student.id,
        question=question,
        messages=build_tutor_messages(
            LANGUAGE_NAMES[student.language], context, _history(db, attempt_id), question
        ),
        retrieved=retrieved,
        privacy=class_pseudonymizer(db, session.class_id),
        solution=instance.numeric_answer if pending else None,
    )


def ask_tutor(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    student: User,
    attempt_id: int,
    question: str,
) -> TutorReply:
    """Answer a student's question about their current exercise.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (chat model ID).
        student: Current user; must own the attempt.
        attempt_id: Attempt the question is about.
        question: The student's question.

    Returns:
        The stored reply, its sources and the sanitized messages sent.
    """
    turn = _prepare_turn(db, student, attempt_id, question)
    result = llm.complete(
        turn.messages, settings.llm_model_chat, turn.privacy, TUTOR_TEMPERATURE, TUTOR_MAX_TOKENS
    )
    return _finish_turn(db, turn, result.content, result.model, result.sent_messages)


def start_tutor_stream(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    student: User,
    attempt_id: int,
    question: str,
) -> Iterator[TutorDelta | TutorReply]:
    """Answer a student's question as a stream of text deltas (TUT-05).

    Access is checked now, so errors surface before streaming starts. The
    deltas are cut at safe points (see `split_safe`), so the solution redaction
    and the name restoration give exactly the same text as `ask_tutor`.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (chat model ID).
        student: Current user; must own the attempt.
        attempt_id: Attempt the question is about.
        question: The student's question.

    Returns:
        An iterator of `TutorDelta`s ending with the stored `TutorReply`.

    Raises:
        NotFoundError: If the attempt is not the student's.
    """
    turn = _prepare_turn(db, student, attempt_id, question)
    stream = llm.stream(
        turn.messages, settings.llm_model_chat, turn.privacy, TUTOR_TEMPERATURE, TUTOR_MAX_TOKENS
    )
    return _stream_events(db, turn, stream)


def _stream_events(
    db: Session, turn: _TutorTurn, stream: ChatStream
) -> Iterator[TutorDelta | TutorReply]:
    """Relay safe segments of a model stream, then store the exchange.

    Args:
        db: Database session.
        turn: Prepared turn.
        stream: Model stream, not iterated yet.

    Yields:
        Display-ready deltas, then the stored reply.
    """
    pending = ""
    for delta in stream:
        safe, pending = split_safe(pending + delta)
        if safe:
            yield TutorDelta(text=turn.display_text(safe))
    if pending:
        yield TutorDelta(text=turn.display_text(pending))
    yield _finish_turn(db, turn, stream.content, stream.model, stream.sent_messages)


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


def _finish_turn(
    db: Session,
    turn: _TutorTurn,
    model_text: str,
    model: str,
    sent_messages: list[ChatMessage],
) -> TutorReply:
    """Store the exchange and build the reply.

    Args:
        db: Database session.
        turn: Prepared turn.
        model_text: Full model reply.
        model: Model ID used.
        sent_messages: Sanitized messages sent (PRIV-03).

    Returns:
        The stored reply, its sources and the sanitized messages sent.
    """
    redacted = redact_solution(model_text, turn.solution)
    labels = cited_labels(redacted, retrieved_labels(turn.retrieved))
    reply = _store_exchange(
        db,
        turn.attempt_id,
        turn.student_id,
        question=turn.question,
        reply=turn.privacy.reidentify(redacted),
        labels=labels,
        model=model,
    )
    logger.info("Tutor reply attempt_id=%s citations=%d", turn.attempt_id, len(labels))
    return TutorReply(
        message=TutorMessageOut.model_validate(reply),
        sources=sources_for_labels(db, labels),
        sent_to_model=sent_messages,
    )


def _store_exchange(
    db: Session,
    attempt_id: int,
    student_id: int,
    *,
    question: str,
    reply: str,
    labels: list[str],
    model: str,
) -> TutorMessage:
    """Persist the question and the reply.

    Args:
        db: Database session.
        attempt_id: Attempt identifier.
        student_id: Student identifier.
        question: Student question.
        reply: Tutor reply, re-identified for display.
        labels: Cited chunk labels.
        model: Model ID used.

    Returns:
        The stored reply.
    """
    db.add(
        TutorMessage(
            attempt_id=attempt_id, student_id=student_id, role=TutorRole.STUDENT, content=question
        )
    )
    message = TutorMessage(
        attempt_id=attempt_id,
        student_id=student_id,
        role=TutorRole.TUTOR,
        content=reply,
        citations=labels,
        model=model,
        prompt_version=load_prompt("tutor_system").label,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message
