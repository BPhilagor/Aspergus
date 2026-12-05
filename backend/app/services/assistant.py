"""The global assistant: a planner with read-only tools, then a streamed reply (AST-01..06).

For each message, the planner (JSON validated against `AgentStep`) may read
pages or course excerpts, then proposes actions (open a page, fill a shared
form). The actions are checked and sent to the browser before the reply is
streamed. Next to an exercise, the tutor rules apply (TUT-01..04): no solution
in the context and the solution redacted from the reply.
"""

import json
import logging
from collections.abc import Generator, Iterator
from dataclasses import dataclass, field
from typing import Final

from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.core.config import Settings
from app.llm.client import ChatMessage, ChatRole, LLMClient
from app.llm.constants import LANGUAGE_NAMES
from app.llm.language import detect_language
from app.llm.privacy import Pseudonymizer, map_strings
from app.llm.prompts import load_prompt
from app.llm.retrieval import RetrievedChunk, retrieve
from app.llm.structured import complete_structured
from app.models.assistant import AssistantConversation, AssistantMessage, AssistantRole
from app.models.user import Language, User, UserRole
from app.schemas.assistant import (
    AgentStep,
    AssistantAction,
    AssistantActions,
    AssistantDelta,
    AssistantMessageOut,
    AssistantReply,
    AssistantRequest,
    AssistantStatus,
    FillFormAction,
    NavigateAction,
    SharedFormSpec,
    ToolCall,
    ToolName,
)
from app.services.assistant_actions import check_actions, describe_action
from app.services.assistant_pages import read_page, session_of_page
from app.services.assistant_review import resume_open_review
from app.services.citations import (
    NO_EXCERPT,
    cited_labels,
    format_excerpts,
    retrieved_labels,
    sources_for_labels,
)
from app.services.documents import session_chunks
from app.services.exceptions import DomainError, ErrorCode, ExternalServiceError
from app.services.privacy import user_pseudonymizer
from app.services.sessions import course_session_id, get_visible_session
from app.services.site_map import PAGE_DESCRIPTIONS, ROLE_PAGES, ROUTE_TEMPLATES
from app.services.tutor import ExerciseContext, exercise_context, split_safe

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES: Final[int] = 8
MAX_TOOL_CALLS: Final[int] = 3
MAX_DATA_CHARS: Final[int] = 6000
PLANNER_TEMPERATURE: Final[float] = 0.1
PLANNER_MAX_TOKENS: Final[int] = 700
REPLY_TEMPERATURE: Final[float] = 0.4
REPLY_MAX_TOKENS: Final[int] = 400
NOTHING: Final[str] = "(none)"
TRUNCATED: Final[str] = " …(truncated)"
ROLE_NAMES: Final[dict[UserRole, str]] = {
    UserRole.TEACHER: "teacher",
    UserRole.STUDENT: "student",
}
PLANNER_PROMPT: Final[str] = "assistant_planner"
REPLY_PROMPT: Final[str] = "assistant_system"
DONE_PROMPT: Final[str] = "assistant_done"


@dataclass
class _Turn:
    """Everything known about one message before the model is called."""

    user: User
    request: AssistantRequest
    conversation_id: int
    privacy: Pseudonymizer
    page_data: str
    exercise: ExerciseContext | None
    history: list[AssistantMessage]
    retrieved: list[RetrievedChunk] = field(default_factory=list)
    tool_results: list[str] = field(default_factory=list)
    new_page: str = ""
    """Data of the page opened by a navigate action, for the reply."""
    sent: list[ChatMessage] = field(default_factory=list)


def current_conversation(db: Session, user: User) -> AssistantConversation:
    """Return the user's latest conversation, creating the first one.

    Args:
        db: Database session.
        user: Current user.

    Returns:
        The current conversation.
    """
    conversation = db.exec(
        select(AssistantConversation)
        .where(AssistantConversation.user_id == user.id)
        .order_by(col(AssistantConversation.id).desc())
    ).first()
    return conversation or new_conversation(db, user)


def new_conversation(db: Session, user: User) -> AssistantConversation:
    """Start a new conversation; the old messages are kept for teachers (TUT-06).

    Args:
        db: Database session.
        user: Current user.

    Returns:
        The new, empty conversation.
    """
    if user.id is None:
        raise ValueError("Unsaved user")
    conversation = AssistantConversation(user_id=user.id)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def _history(db: Session, conversation_id: int | None) -> list[AssistantMessage]:
    """Return the messages of a conversation, oldest first."""
    return list(
        db.exec(
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conversation_id)
            .order_by(col(AssistantMessage.id))
        ).all()
    )


def list_messages(db: Session, user: User) -> list[AssistantMessageOut]:
    """Return the messages of the user's current conversation.

    Args:
        db: Database session.
        user: Current user.

    Returns:
        The messages, oldest first.
    """
    conversation = current_conversation(db, user)
    return [AssistantMessageOut.model_validate(m) for m in _history(db, conversation.id)]


def _as_text(data: object) -> str:
    """Serialize tool or page data for a prompt, within a size limit."""
    text = json.dumps(data, ensure_ascii=False, default=str)
    return text if len(text) <= MAX_DATA_CHARS else text[:MAX_DATA_CHARS] + TRUNCATED


def _page_data(db: Session, user: User, path: str) -> str:
    """Read a page for the model, turning an access error into a short note."""
    try:
        return _as_text(read_page(db, user, path))
    except DomainError as error:
        return f"Not available: {error}"


def _exercise(db: Session, user: User, request: AssistantRequest) -> ExerciseContext | None:
    """Return the exercise shown by the player, if the student is on one."""
    if request.page.attempt_id is None or user.role != UserRole.STUDENT:
        return None
    return exercise_context(db, user, request.page.attempt_id, request.message)


def _page_excerpts(db: Session, user: User, path: str, query: str) -> list[RetrievedChunk]:
    """Find course excerpts for a message written on a session page."""
    session_id = session_of_page(path)
    if session_id is None:
        return []
    try:
        get_visible_session(db, user, session_id)
    except DomainError:
        return []
    return retrieve(session_chunks(db, course_session_id(db, session_id)), query)


def _prepare_turn(db: Session, user: User, request: AssistantRequest) -> _Turn:
    """Check access and gather the context of a message, before streaming starts.

    Raises:
        NotFoundError: If the attempt of the page is not the student's.
    """
    conversation = current_conversation(db, user)
    if conversation.id is None:
        raise ValueError("Unsaved conversation")
    exercise = _exercise(db, user, request)
    path = request.page.path
    return _Turn(
        user=user,
        request=request,
        conversation_id=conversation.id,
        privacy=user_pseudonymizer(db, user),
        page_data=_page_data(db, user, path),
        exercise=exercise,
        history=_history(db, conversation.id)[-MAX_HISTORY_MESSAGES:],
        retrieved=list(exercise.retrieved)
        if exercise
        else _page_excerpts(db, user, path, request.message),
    )


def _pages_text(role: UserRole) -> str:
    """List the pages of a role for the planner."""
    return "\n".join(
        f"- {ROUTE_TEMPLATES[name]}: {PAGE_DESCRIPTIONS[name]}" for name in ROLE_PAGES[role]
    )


def _forms_text(forms: list[SharedFormSpec]) -> str:
    """Describe the shared forms for the planner; values only for mounted forms."""
    if not forms:
        return NOTHING
    described = [
        form.model_dump(mode="json", exclude_none=True)
        if form.mounted
        else form.model_dump(
            mode="json", exclude_none=True, exclude={"fields": {"__all__": {"value"}}}
        )
        for form in forms
    ]
    return _as_text(described)


def _context_text(turn: _Turn, actions: list[AssistantAction]) -> str:
    """Render the context message shared by the planner and the reply."""
    exercise = (
        load_prompt("tutor_exercise").render(exercise=turn.exercise.text) + "\n"
        if turn.exercise
        else ""
    )
    return load_prompt("assistant_context").render(
        path=turn.request.page.path,
        page=turn.page_data,
        exercise=exercise,
        tools="\n\n".join(turn.tool_results) or NOTHING,
        actions=_actions_text(turn, actions) or NOTHING,
        new_page=turn.new_page or NOTHING,
        excerpts=format_excerpts(turn.retrieved) if turn.retrieved else NO_EXCERPT,
    )


def _conversation(turn: _Turn, system: str, context: str) -> list[ChatMessage]:
    """Assemble system rules, context, recent history and the new message."""
    messages = [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=context),
    ]
    for message in turn.history:
        role = ChatRole.USER if message.role == AssistantRole.USER else ChatRole.ASSISTANT
        messages.append(ChatMessage(role=role, content=message.content))
    messages.append(ChatMessage(role=ChatRole.USER, content=turn.request.message))
    return messages


def planner_messages(turn: _Turn, steps: list[tuple[AgentStep, str]]) -> list[ChatMessage]:
    """Build the planner prompt, with the tool calls made so far and their results.

    Args:
        turn: Prepared turn.
        steps: Previous planner steps and the result of their tool.

    Returns:
        The messages to send (before sanitization by the client).
    """
    system = load_prompt(PLANNER_PROMPT).render(
        role=ROLE_NAMES[turn.user.role],
        language=LANGUAGE_NAMES[turn.user.language],
        pages=_pages_text(turn.user.role),
        forms=_forms_text(turn.request.forms),
        id="{id}",
    )
    messages = _conversation(turn, system, _context_text(turn, []))
    for step, result in steps:
        messages += [
            ChatMessage(role=ChatRole.ASSISTANT, content=step.model_dump_json(exclude_none=True)),
            ChatMessage(role=ChatRole.USER, content=f"Tool result:\n{result}"),
        ]
    return messages


def _search_course(db: Session, turn: _Turn, call: ToolCall) -> str:
    """Run `search_course`, keeping the excerpts found for citations."""
    session_id = call.session_id or session_of_page(turn.request.page.path)
    if session_id is None or not call.query:
        return "search_course needs a session_id and a query."
    get_visible_session(db, turn.user, session_id)
    found = retrieve(session_chunks(db, course_session_id(db, session_id)), call.query)
    known = retrieved_labels(turn.retrieved)
    new = [item for item in found if retrieved_labels([item]).isdisjoint(known)]
    turn.retrieved += new
    return format_excerpts(new) if new else NO_EXCERPT


def run_tool(db: Session, turn: _Turn, call: ToolCall) -> str:
    """Run a read-only tool as the user; access errors become a short note.

    Args:
        db: Database session.
        turn: Prepared turn; course excerpts found are added to it.
        call: Tool call chosen by the planner.

    Returns:
        The result, as text for the model.
    """
    try:
        if call.name == ToolName.READ_PAGE:
            return _page_data(db, turn.user, call.path) if call.path else "read_page needs a path."
        return _search_course(db, turn, call)
    except DomainError as error:
        return f"Not available: {error}"


def _status(call: ToolCall) -> AssistantStatus:
    """Describe a tool call to the user."""
    target = call.path if call.name == ToolName.READ_PAGE else call.query
    return AssistantStatus(tool=call.name, target=target or "")


def _plan(
    db: Session, llm: LLMClient, settings: Settings, turn: _Turn
) -> Generator[AssistantStatus, None, list[AssistantAction]]:
    """Let the planner read data, then return the actions it proposes.

    An invalid plan, even after the validation retries, means no action: the
    reply is still written from the page data.

    Yields:
        A status for each tool call.

    Returns:
        The proposed actions, not checked yet.
    """
    steps: list[tuple[AgentStep, str]] = []
    seen: set[str] = set()
    while True:
        messages = planner_messages(turn, steps)
        try:
            result = complete_structured(
                llm,
                messages,
                AgentStep,
                settings.llm_model_agent,
                turn.privacy,
                temperature=PLANNER_TEMPERATURE,
                max_tokens=PLANNER_MAX_TOKENS,
            )
        except ExternalServiceError as error:
            if error.code != ErrorCode.LLM_INVALID_OUTPUT:
                raise
            logger.warning("Assistant plan invalid, answering without actions")
            return []
        turn.sent = result.raw.sent_messages
        step, call = result.value, result.value.tool
        key = call.model_dump_json() if call else ""
        if call is None or key in seen or len(steps) >= MAX_TOOL_CALLS:
            return step.actions
        seen.add(key)
        yield _status(call)
        output = run_tool(db, turn, call)
        turn.tool_results.append(f"{_status(call).model_dump_json()}\n{output}")
        steps.append((step, output))


def _reidentify(actions: list[AssistantAction], privacy: Pseudonymizer) -> list[AssistantAction]:
    """Restore real names in the values the planner wrote."""
    return [
        FillFormAction.model_validate(
            {
                "form": action.form,
                "values": map_strings(action.values, privacy.reidentify),
                "submit": action.submit,
            }
        )
        if isinstance(action, FillFormAction)
        else action
        for action in actions
    ]


def reply_language(message: str, preferred: Language) -> str:
    """Pick the reply language: the one the user writes in, else their preferred one.

    Args:
        message: The user's message.
        preferred: The user's preferred language.

    Returns:
        The English name of the language, for the prompt.
    """
    detected = detect_language(message)
    language = Language(detected) if detected in set(Language) else preferred
    return LANGUAGE_NAMES[language]


def reply_messages(turn: _Turn, actions: list[AssistantAction]) -> list[ChatMessage]:
    """Build the prompt of the streamed reply.

    Args:
        turn: Turn, after planning.
        actions: Checked actions, already sent to the browser.

    Returns:
        The messages to send (before sanitization by the client).
    """
    language = reply_language(turn.request.message, turn.user.language)
    system = load_prompt(REPLY_PROMPT).render(role=ROLE_NAMES[turn.user.role], language=language)
    messages = _conversation(turn, system, _context_text(turn, actions))
    if actions:
        done = load_prompt(DONE_PROMPT).render(
            language=language, actions=_actions_text(turn, actions)
        )
        last = messages[-1]
        messages[-1] = last.model_copy(update={"content": f"{last.content}\n\n{done}"})
    return messages


def _actions_text(turn: _Turn, actions: list[AssistantAction]) -> str:
    """The actions run in the browser, one line each, in words."""
    return "\n".join(f"- {describe_action(a, turn.request.forms)}" for a in actions)


def _display(turn: _Turn, model_text: str) -> str:
    """Turn model text into what the user sees: solution redacted, names restored."""
    if turn.exercise:
        return turn.exercise.display_text(model_text, turn.privacy)
    return turn.privacy.reidentify(model_text)


def start_assistant_stream(
    db: Session,
    llm: LLMClient,
    settings: Settings,
    *,
    user: User,
    request: AssistantRequest,
) -> Iterator[BaseModel]:
    """Answer a message: tool statuses, checked actions, reply deltas, then the stored reply.

    Access to the page's exercise is checked now, so errors surface before
    streaming starts.

    Args:
        db: Database session.
        llm: LLM client.
        settings: Settings (agent and chat model IDs).
        user: Current user.
        request: Message, page and shared forms.

    Returns:
        An iterator of `AssistantStatus`, `AssistantActions`, `AssistantDelta`
        and finally `AssistantReply`.

    Raises:
        NotFoundError: If the attempt of the page is not the student's.
    """
    turn = _prepare_turn(db, user, request)
    return _run(db, llm, settings, turn)


def _open_new_page(
    db: Session, turn: _Turn, actions: list[AssistantAction]
) -> list[AssistantAction]:
    """Read the page a navigation opens, for the reply; drop it if the user may not see it.

    Args:
        db: Database session.
        turn: Turn, whose `new_page` is set.
        actions: Checked actions.

    Returns:
        The actions, without a navigation to a page the user may not see.
    """
    opened = next((a for a in actions if isinstance(a, NavigateAction)), None)
    if opened is None:
        return actions
    try:
        turn.new_page = _as_text(read_page(db, turn.user, opened.path))
    except DomainError:
        logger.info("Assistant action dropped: navigation to %s, not visible", opened.path)
        return [a for a in actions if a is not opened]
    return actions


def _run(db: Session, llm: LLMClient, settings: Settings, turn: _Turn) -> Iterator[BaseModel]:
    """Plan, send the actions, stream the reply and store the exchange."""
    proposed = yield from _plan(db, llm, settings, turn)
    checked = check_actions(proposed, turn.request.forms)
    checked = resume_open_review(
        db, turn.user, turn.request.message, turn.request.page.path, checked
    )
    actions = _open_new_page(db, turn, _reidentify(checked, turn.privacy))
    if actions:
        yield AssistantActions(actions=actions)
    planner_sent = turn.sent
    stream = llm.stream(
        reply_messages(turn, actions),
        settings.llm_model_chat,
        turn.privacy,
        REPLY_TEMPERATURE,
        REPLY_MAX_TOKENS,
    )
    pending = ""
    for delta in stream:
        safe, pending = split_safe(pending + delta)
        if safe:
            yield AssistantDelta(text=_display(turn, safe))
    if pending:
        yield AssistantDelta(text=_display(turn, pending))
    yield _store_exchange(
        db,
        turn,
        model_text=stream.content,
        model=stream.model,
        actions=actions,
        sent=planner_sent + stream.sent_messages,
    )


def _new_message(turn: _Turn, role: AssistantRole, content: str) -> AssistantMessage:
    """Create a message of the turn's conversation, page and exercise."""
    if turn.user.id is None:
        raise ValueError("Unsaved user")
    return AssistantMessage(
        conversation_id=turn.conversation_id,
        user_id=turn.user.id,
        role=role,
        content=content,
        page_path=turn.request.page.path,
        attempt_id=turn.exercise.attempt_id if turn.exercise else None,
    )


def _store_exchange(
    db: Session,
    turn: _Turn,
    *,
    model_text: str,
    model: str,
    actions: list[AssistantAction],
    sent: list[ChatMessage],
) -> AssistantReply:
    """Persist the message and the reply, then build the final event.

    Args:
        db: Database session.
        turn: Turn.
        model_text: Full model reply.
        model: Model ID of the reply.
        actions: Checked actions.
        sent: Sanitized messages sent to the planner and the reply model (PRIV-03).

    Returns:
        The stored reply, its sources and what was sent.
    """
    shown = _display(turn, model_text)
    labels = cited_labels(shown, retrieved_labels(turn.retrieved))
    db.add(_new_message(turn, AssistantRole.USER, turn.request.message))
    reply = _new_message(turn, AssistantRole.ASSISTANT, shown)
    reply.citations = labels
    reply.actions = [action.model_dump(mode="json") for action in actions]
    reply.model = model
    reply.prompt_version = load_prompt(REPLY_PROMPT).label
    db.add(reply)
    db.commit()
    db.refresh(reply)
    logger.info(
        "Assistant reply user_id=%s actions=%d citations=%d tools=%d",
        turn.user.id,
        len(actions),
        len(labels),
        len(turn.tool_results),
    )
    return AssistantReply(
        message=AssistantMessageOut.model_validate(reply),
        sources=sources_for_labels(db, labels),
        sent_to_model=sent,
    )


def exercise_reply_messages(
    language_name: str, exercise_text: str, question: str
) -> list[ChatMessage]:
    """Build the reply prompt of a student question next to an exercise, without a database.

    Used by the benchmark (APX-02) to score the tutor behaviour of the assistant.

    Args:
        language_name: English name of the reply language, for example "Romansh".
        exercise_text: Rendered exercise context (see `tutor.context_message`).
        question: Student question.

    Returns:
        The messages to send.
    """
    system = load_prompt(REPLY_PROMPT).render(
        role=ROLE_NAMES[UserRole.STUDENT], language=language_name
    )
    context = load_prompt("assistant_context").render(
        path=NOTHING,
        page=NOTHING,
        exercise=load_prompt("tutor_exercise").render(exercise=exercise_text) + "\n",
        tools=NOTHING,
        actions=NOTHING,
        new_page=NOTHING,
        excerpts=NO_EXCERPT,
    )
    return [
        ChatMessage(role=ChatRole.SYSTEM, content=system),
        ChatMessage(role=ChatRole.USER, content=context),
        ChatMessage(role=ChatRole.USER, content=question),
    ]
