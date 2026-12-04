"""Exercise generator agent (GEN-01..05).

Pipeline: retrieve course excerpts, ask the generation model for templates
(structured output, GEN-03), verify each template by code (GEN-02), send the
rejected ones back once for repair, then store the accepted ones as
unvalidated LLM exercises that the teacher must approve (GEN-04).
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final

from sqlmodel import Session

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.privacy import Pseudonymizer, map_strings
from app.llm.prompts import load_prompt, load_prompt_asset
from app.llm.retrieval import RetrievedChunk, retrieve, skill_words
from app.llm.structured import StructuredResult, complete_structured
from app.models.generation import GeneratedTemplate, GenerationRun
from app.models.session import ExerciseOrigin
from app.models.user import Language, User
from app.schemas.exercise import ExerciseTemplate, ExerciseType
from app.schemas.generation import (
    GeneratedBatch,
    GenerationOut,
    GenerationProgress,
    GenerationRequest,
    GenerationStage,
    IssueOut,
    RejectedExercise,
)
from app.services.citations import format_excerpts, retrieved_labels, sources_for_labels
from app.services.documents import class_chunks
from app.services.exceptions import ExternalServiceError, FieldIssue
from app.services.exercise_engine import TemplateError
from app.services.privacy import class_pseudonymizer
from app.services.sessions import add_exercises, get_owned_session, to_exercise_out
from app.services.verifier import check_generated

logger = logging.getLogger(__name__)

GENERATION_TEMPERATURE: Final[float] = 0.7
GENERATION_MAX_TOKENS: Final[int] = 4000
GENERATION_TOP_K: Final[int] = 5
PROGRESS_EVERY_TOKENS: Final[int] = 10
"""Report progress every this many tokens, so the stream stays light."""
SYSTEM_PROMPT: Final[str] = "generator_system"
REQUEST_PROMPT: Final[str] = "generator_request"
REPAIR_PROMPT: Final[str] = "generator_repair"
FORMAT_REFERENCE: Final[str] = "exercise_format_reference.txt"
ANY_SKILL: Final[str] = "(choose them)"
DUPLICATE_MESSAGE: Final[str] = "Same prompt as another generated exercise"
JSON_INDENT: Final[int] = 2


@dataclass(frozen=True)
class _Target:
    """What every generated template must match."""

    language: Language
    types: list[ExerciseType]
    allowed_refs: frozenset[str]


@dataclass
class _Failure:
    """A rejected template and why."""

    index: int
    raw: dict[str, object]
    issues: tuple[FieldIssue, ...]


@dataclass
class _Outcome:
    """Templates accepted so far, rejected ones, and prompts already used."""

    accepted: list[ExerciseTemplate] = field(default_factory=list)
    failures: list[_Failure] = field(default_factory=list)
    prompts: set[str] = field(default_factory=set)


def generation_query(request: GenerationRequest) -> str:
    """Build the retrieval query from the objectives and skill tags.

    Args:
        request: Teacher's request.

    Returns:
        The query text.
    """
    return " ".join([request.objectives, *(skill_words(s) for s in request.skills)])


def build_generation_messages(
    request: GenerationRequest, language: Language, retrieved: list[RetrievedChunk]
) -> list[ChatMessage]:
    """Assemble the system rules and the teacher's request.

    Args:
        request: Teacher's request.
        language: Language of the exercises.
        retrieved: Course excerpts to ground the exercises.

    Returns:
        The messages to send (before sanitization by the client).
    """
    system = load_prompt(SYSTEM_PROMPT).render(format_reference=load_prompt_asset(FORMAT_REFERENCE))
    user = load_prompt(REQUEST_PROMPT).render(
        count=str(request.count),
        objectives=request.objectives,
        skills=", ".join(request.skills) or ANY_SKILL,
        types=", ".join(request.types),
        language_name=LANGUAGE_NAMES[language],
        language=language,
        difficulty=str(request.difficulty),
        excerpts=format_excerpts(retrieved),
    )
    return [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=user),
    ]


def _verify(raw: dict[str, object], target: _Target, outcome: _Outcome) -> ExerciseTemplate:
    """Verify one template and drop references to excerpts it was not given.

    Args:
        raw: Template from the model.
        target: Requested language, types and allowed excerpt labels.
        outcome: Results so far, used to reject duplicates.

    Returns:
        The accepted template.

    Raises:
        TemplateError: If the template is invalid or a duplicate.
    """
    template = check_generated(raw, language=target.language, types=target.types)
    if template.prompt in outcome.prompts:
        raise TemplateError(
            DUPLICATE_MESSAGE, details=(FieldIssue(loc=("prompt",), message=DUPLICATE_MESSAGE),)
        )
    refs = [ref for ref in template.source_refs if ref in target.allowed_refs]
    return template.model_copy(update={"source_refs": refs})


def verify_batch(
    items: list[tuple[int, dict[str, object]]], target: _Target, outcome: _Outcome
) -> None:
    """Verify templates, adding each one to the accepted or failed list.

    Args:
        items: Templates with their index in the original batch.
        target: Requested language, types and allowed excerpt labels.
        outcome: Updated in place.
    """
    for index, raw in items:
        try:
            template = _verify(raw, target, outcome)
        except TemplateError as error:
            issues = error.details or (FieldIssue(loc=(), message=error.message),)
            outcome.failures.append(_Failure(index=index, raw=raw, issues=issues))
            continue
        outcome.accepted.append(template)
        outcome.prompts.add(template.prompt)


def _repair_message(failures: list[_Failure]) -> ChatMessage:
    """Describe the rejected templates and their issues to the model.

    Args:
        failures: Rejected templates.

    Returns:
        The repair request.
    """
    blocks = []
    for number, failure in enumerate(failures, start=1):
        problems = "\n".join(
            f"- {'.'.join(str(part) for part in issue.loc) or 'template'}: {issue.message}"
            for issue in failure.issues
        )
        template = json.dumps(failure.raw, ensure_ascii=False, indent=JSON_INDENT)
        blocks.append(f"Exercise {number}:\n{template}\nProblems:\n{problems}")
    content = load_prompt(REPAIR_PROMPT).render(
        failures="\n\n".join(blocks), count=str(len(failures))
    )
    return ChatMessage(role=ChatRole.USER, content=content)


type ProgressSink = Callable[[GenerationProgress], None]
"""Receives the progress of a generation."""


class _ProgressReporter:
    """Counts the model's tokens and reports the current stage to a sink."""

    def __init__(self, sink: ProgressSink | None) -> None:
        """Start at the writing stage.

        Args:
            sink: Receiver of progress updates; ``None`` reports nothing.
        """
        self._sink = sink
        self._stage = GenerationStage.WRITING
        self._tokens = 0

    @property
    def on_delta(self) -> Callable[[str], None] | None:
        """Delta callback for the client, or ``None`` to call the model without streaming."""
        return self._count if self._sink else None

    def stage(self, stage: GenerationStage) -> None:
        """Enter a stage and report it.

        Args:
            stage: New stage.
        """
        self._stage = stage
        self._emit()

    def _count(self, _delta: str) -> None:
        """Count one streamed delta, reporting every `PROGRESS_EVERY_TOKENS`.

        Args:
            _delta: Text delta (only counted).
        """
        self._tokens += 1
        if self._tokens % PROGRESS_EVERY_TOKENS == 0:
            self._emit()

    def _emit(self) -> None:
        """Send the current stage and token count to the sink."""
        if self._sink:
            self._sink(GenerationProgress(stage=self._stage, tokens=self._tokens))


@dataclass(frozen=True)
class _ModelCall:
    """Everything needed to call the generation model."""

    llm: LLMClient
    model: str
    privacy: Pseudonymizer
    progress: _ProgressReporter


def _ask(call: _ModelCall, messages: list[ChatMessage]) -> StructuredResult[GeneratedBatch]:
    """Ask the model for a batch of templates.

    Args:
        call: Client, model and privacy layer.
        messages: Conversation.

    Returns:
        The batch, the raw completion (with the sanitized messages) and the tries.
    """
    return complete_structured(
        call.llm,
        messages,
        GeneratedBatch,
        call.model,
        call.privacy,
        temperature=GENERATION_TEMPERATURE,
        max_tokens=GENERATION_MAX_TOKENS,
        on_delta=call.progress.on_delta,
    )


def _restore_names(call: _ModelCall, raws: list[dict[str, object]]) -> list[dict[str, object]]:
    """Put real names back where the model copied pseudonyms (PRIV-02).

    The model only sees pseudonyms, for example when a rejected template that
    mentions a student's first name is sent back for repair. Exercises must show
    what the model meant, never ``Student_7``.

    Args:
        call: Model call, with the class pseudonymizer.
        raws: Raw templates from the model.

    Returns:
        The templates with every pseudonym replaced by the real name.
    """
    return [
        restored
        for raw in raws
        if isinstance(restored := map_strings(raw, call.privacy.reidentify), dict)
    ]


def _repair(
    call: _ModelCall, conversation: list[ChatMessage], target: _Target, outcome: _Outcome
) -> tuple[int, int]:
    """Send the rejected templates back once and verify the corrections.

    A failure of the repair call keeps the templates already accepted.

    Args:
        call: Client, model and privacy layer.
        conversation: Messages of the first call and its answer.
        target: Requested language, types and allowed excerpt labels.
        outcome: Updated in place; failures fixed by the model are removed.

    Returns:
        The number of repaired templates and of model calls made.
    """
    failures, outcome.failures = outcome.failures, []
    call.progress.stage(GenerationStage.REPAIRING)
    try:
        repair = _ask(call, [*conversation, _repair_message(failures)])
    except ExternalServiceError:
        logger.warning("Repair call failed; keeping %d rejected templates", len(failures))
        outcome.failures = failures
        return 0, 0
    batch = repair.value
    call.progress.stage(GenerationStage.VERIFYING)
    accepted_before = len(outcome.accepted)
    corrected = _restore_names(call, batch.exercises)
    verify_batch(
        [(f.index, raw) for f, raw in zip(failures, corrected, strict=False)], target, outcome
    )
    outcome.failures += failures[len(batch.exercises) :]
    return len(outcome.accepted) - accepted_before, repair.tries


def _rejected_out(failure: _Failure) -> RejectedExercise:
    """Build the teacher's view of a rejected template.

    Args:
        failure: Rejected template.

    Returns:
        Its index, skill and prompt when present, and its issues.
    """
    skill, prompt = failure.raw.get("skill"), failure.raw.get("prompt")
    return RejectedExercise(
        index=failure.index,
        skill=skill if isinstance(skill, str) else None,
        prompt=prompt if isinstance(prompt, str) else None,
        issues=[IssueOut(loc=list(i.loc), message=i.message) for i in failure.issues],
    )


def generate_exercises(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    teacher: User,
    session_id: int,
    request: GenerationRequest,
    progress: ProgressSink | None = None,
) -> GenerationOut:
    """Generate, verify and store exercises for the teacher's review.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (generation model ID).
        teacher: Current user; must own the session.
        session_id: Session receiving the exercises.
        request: Objectives, skills, count, difficulty, types and language.
        progress: Receives the stage and token count while the model writes
            (the model is then called in streaming mode).

    Returns:
        The stored exercises (unvalidated), the rejected templates and the sources.
    """
    session = get_owned_session(db, teacher, session_id)
    language = request.language or session.language
    chunks = class_chunks(db, session.class_id) if request.use_documents else []
    retrieved = retrieve(chunks, generation_query(request), GENERATION_TOP_K)
    target = _Target(
        language=language,
        types=request.types,
        allowed_refs=retrieved_labels(retrieved),
    )
    reporter = _ProgressReporter(progress)
    call = _ModelCall(
        llm, settings.llm_model_generation, class_pseudonymizer(db, session.class_id), reporter
    )
    messages = build_generation_messages(request, language, retrieved)
    reporter.stage(GenerationStage.WRITING)
    first = _ask(call, messages)
    llm_calls = first.tries
    reporter.stage(GenerationStage.VERIFYING)
    outcome = _Outcome()
    verify_batch(
        list(enumerate(_restore_names(call, first.value.exercises[: request.count]))),
        target,
        outcome,
    )
    repaired = 0
    if outcome.failures:
        conversation = [*messages, ChatMessage(role=ChatRole.ASSISTANT, content=first.raw.content)]
        repaired, repair_calls = _repair(call, conversation, target, outcome)
        llm_calls += repair_calls
    reporter.stage(GenerationStage.SAVING)
    run = _store_run(
        db,
        call=call,
        teacher=teacher,
        session_id=session_id,
        request=request,
        outcome=outcome,
        llm_calls=llm_calls,
    )
    if run.id is None:
        raise RuntimeError("Generation run id not assigned")
    exercises = add_exercises(
        db, teacher, session_id, outcome.accepted, origin=ExerciseOrigin.LLM, generation_id=run.id
    )
    db.add_all(
        GeneratedTemplate(exercise_id=e.id, generation_id=run.id, template=dict(e.template))
        for e in exercises
        if e.id is not None
    )
    db.commit()
    logger.info(
        "Generated session_id=%s model=%s accepted=%d rejected=%d calls=%d",
        session_id,
        call.model,
        len(outcome.accepted),
        len(outcome.failures),
        llm_calls,
    )
    used = {ref for template in outcome.accepted for ref in template.source_refs}
    return GenerationOut(
        id=run.id,
        model=run.model,
        prompt_version=run.prompt_version,
        exercises=[to_exercise_out(e) for e in exercises],
        rejected=[_rejected_out(f) for f in outcome.failures],
        repaired=repaired,
        sources=sources_for_labels(db, sorted(used)),
        sent_to_model=first.raw.sent_messages,
    )


def _store_run(
    db: Session,
    *,
    call: _ModelCall,
    teacher: User,
    session_id: int,
    request: GenerationRequest,
    outcome: _Outcome,
    llm_calls: int,
) -> GenerationRun:
    """Record the run (committed with the exercises by `add_exercises`).

    Args:
        db: Database session.
        call: Model and privacy layer.
        teacher: Current user.
        session_id: Target session.
        request: Teacher's request; the objectives are stored sanitized.
        outcome: Accepted and rejected templates.
        llm_calls: Number of model calls made.

    Returns:
        The flushed run, with its id.
    """
    if teacher.id is None:
        raise RuntimeError("Teacher must be persisted")
    sanitized = request.model_copy(update={"objectives": call.privacy.sanitize(request.objectives)})
    run = GenerationRun(
        session_id=session_id,
        teacher_id=teacher.id,
        model=call.model,
        prompt_version=load_prompt(SYSTEM_PROMPT).label,
        request=sanitized.model_dump(mode="json"),
        rejected=[_rejected_out(f).model_dump(mode="json") for f in outcome.failures],
        created_count=len(outcome.accepted),
        llm_calls=llm_calls,
    )
    db.add(run)
    db.flush()
    return run
