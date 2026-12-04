"""Socratic tutor next to the current exercise (TUT-01..04, TUT-06).

While the exercise is pending, the model never receives the solution or the
explanation, and any number equal to the solution is redacted from its reply.
After the answer, it receives both, so it can explain the mistake.
"""

import logging
import re
from typing import Final

from sqlmodel import Session, col, select

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.prompts import load_prompt
from app.llm.retrieval import RetrievedChunk, retrieve
from app.models.document import Document
from app.models.session import Attempt, ExerciseSession
from app.models.tutor import TutorMessage
from app.models.user import Language, User
from app.schemas.exercise import ExerciseInstance
from app.schemas.tutor import CitationOut, TutorMessageOut, TutorReply
from app.services.documents import citation_for, class_chunks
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
CITATION_PATTERN: Final[re.Pattern[str]] = re.compile(r"\[(doc:\d+#\d+)\]")
ANSWER_EPSILON: Final[float] = 1e-6
LANGUAGE_NAMES: Final[dict[Language, str]] = {
    Language.FR: "French",
    Language.DE: "German",
    Language.IT: "Italian",
    Language.EN: "English",
}
NO_EXCERPT: Final[str] = "(none)"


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
    skill_words = instance.template.skill.replace(".", " ").replace("_", " ")
    return " ".join([instance.prompt, skill_words, *instance.hints, question])


def _format_excerpts(retrieved: list[RetrievedChunk]) -> str:
    """Render retrieved chunks with their citation labels.

    Args:
        retrieved: Chunks selected for the question.

    Returns:
        One labelled excerpt per paragraph, or a "none" marker.
    """
    if not retrieved:
        return NO_EXCERPT
    return "\n\n".join(
        f"[{citation_for(r.chunk.document_id, r.chunk.index)}] {r.chunk.text}" for r in retrieved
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


def _context_message(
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
        excerpts=_format_excerpts(retrieved),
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


def _build_messages(
    student: User, context: str, history: list[TutorMessage], question: str
) -> list[ChatMessage]:
    """Assemble the chat: system rules, exercise context, recent history, question.

    Args:
        student: Current user (for the reply language, TUT-04).
        context: Rendered context message.
        history: Previous messages of the conversation.
        question: New question.

    Returns:
        The messages to send (before sanitization by the client).
    """
    system = load_prompt("tutor_system").render(language=LANGUAGE_NAMES[student.language])
    messages = [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=context),
    ]
    for message in history[-MAX_HISTORY_MESSAGES:]:
        role = ChatRole.USER if message.role == TutorRole.STUDENT else ChatRole.ASSISTANT
        messages.append(ChatMessage(role=role, content=message.content))
    messages.append(ChatMessage(role=ChatRole.USER, content=question))
    return messages


def _sources(db: Session, labels: list[str], retrieved: list[RetrievedChunk]) -> list[CitationOut]:
    """Resolve the citation labels used in a reply into displayable sources.

    Args:
        db: Database session.
        labels: Labels cited in the reply, already filtered to retrieved ones.
        retrieved: Chunks given to the model.

    Returns:
        One source per cited label, in citation order.
    """
    by_label = {citation_for(r.chunk.document_id, r.chunk.index): r.chunk for r in retrieved}
    sources = []
    for label in labels:
        chunk = by_label[label]
        document = db.get(Document, chunk.document_id)
        title = document.title if document else ""
        sources.append(
            CitationOut(
                citation=label,
                document_id=chunk.document_id,
                document_title=title,
                index=chunk.index,
                text=chunk.text,
            )
        )
    return sources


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
    attempt, exercise = get_own_attempt(db, student, attempt_id)
    session = db.get(ExerciseSession, attempt.session_id)
    if session is None or student.id is None:
        raise NotFoundError("Session not found")
    instance = rebuild_instance(attempt, exercise)
    retrieved = retrieve(class_chunks(db, session.class_id), retrieval_query(instance, question))
    history = _history(db, attempt_id)
    messages = _build_messages(
        student, _context_message(attempt, instance, retrieved), history, question
    )
    privacy = class_pseudonymizer(db, session.class_id)
    result = llm.complete(
        messages, settings.llm_model_chat, privacy, TUTOR_TEMPERATURE, TUTOR_MAX_TOKENS
    )
    pending = attempt.answered_at is None
    text = redact_solution(result.content, instance.numeric_answer if pending else None)
    allowed = {citation_for(r.chunk.document_id, r.chunk.index) for r in retrieved}
    labels = list(dict.fromkeys(c for c in CITATION_PATTERN.findall(text) if c in allowed))
    reply = _store_exchange(
        db,
        attempt_id,
        student.id,
        question=question,
        reply=privacy.reidentify(text),
        labels=labels,
        model=result.model,
    )
    logger.info("Tutor reply attempt_id=%s citations=%d", attempt_id, len(labels))
    return TutorReply(
        message=TutorMessageOut.model_validate(reply),
        sources=_sources(db, labels, retrieved),
        sent_to_model=result.sent_messages,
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
