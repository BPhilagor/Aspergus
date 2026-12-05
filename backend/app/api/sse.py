"""Server-sent events helpers for streamed endpoints (TUT-05)."""

import logging
import queue
import threading
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.errors import error_body
from app.services.exceptions import DomainError

logger = logging.getLogger(__name__)

SSE_MEDIA_TYPE: Final[str] = "text/event-stream"
SSE_HEADERS: Final[dict[str, str]] = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}
"""Disable caches and nginx buffering, so events arrive as they are sent."""


class StreamEvent(StrEnum):
    """Event names of a streamed reply."""

    DELTA = "delta"
    PROGRESS = "progress"
    STATUS = "status"
    ACTIONS = "actions"
    DONE = "done"
    ERROR = "error"


def format_event(event: StreamEvent, data: BaseModel) -> str:
    """Serialize one server-sent event.

    Args:
        event: Event name.
        data: JSON payload.

    Returns:
        The event text, ending with a blank line.
    """
    return f"event: {event}\ndata: {data.model_dump_json()}\n\n"


def sse_response(
    items: Iterator[BaseModel],
    *,
    final: type[BaseModel],
    partial: StreamEvent = StreamEvent.DELTA,
    kinds: Mapping[type[BaseModel], StreamEvent] | None = None,
) -> StreamingResponse:
    """Stream items as events: `final` instances are ``done``, others as `kinds` names them.

    Items whose type is not in `kinds` are `partial` events.

    A domain error raised while streaming becomes an ``error`` event with the
    common error body, since the HTTP status is already sent.

    Args:
        items: Items produced by a service.
        final: Type of the last item.
        partial: Event name of the other items.
        kinds: Event name of other item types, for streams that mix several.

    Returns:
        The streaming response.
    """

    def events() -> Iterator[str]:
        try:
            for item in items:
                named = (kinds or {}).get(type(item), partial)
                kind = StreamEvent.DONE if isinstance(item, final) else named
                yield format_event(kind, item)
        except DomainError as error:
            logger.warning("Stream failed: %s", error.code)
            yield format_event(StreamEvent.ERROR, error_body(error))

    return StreamingResponse(events(), media_type=SSE_MEDIA_TYPE, headers=SSE_HEADERS)


@dataclass(frozen=True)
class _Finished[R]:
    """End of a background task: its result, or the exception it raised."""

    result: R | None = None
    error: BaseException | None = None


def run_with_progress[P: BaseModel, R: BaseModel](
    task: Callable[[Callable[[P], None]], R],
) -> Iterator[P | R]:
    """Run a blocking task in a worker thread and yield its progress, then its result.

    The task receives a callback to report progress. Exceptions of the task are
    raised again in the consuming thread, so `sse_response` can turn domain
    errors into ``error`` events.

    Args:
        task: Function taking the progress callback and returning the result.

    Yields:
        Each progress update, then the result.
    """
    updates: queue.Queue[P | _Finished[R]] = queue.Queue()

    def work() -> None:
        try:
            updates.put(_Finished(result=task(updates.put)))
        except BaseException as error:  # re-raised in the consumer
            updates.put(_Finished(error=error))

    threading.Thread(target=work, daemon=True).start()
    while not isinstance(update := updates.get(), _Finished):
        yield update
    if update.error is not None:
        raise update.error
    if update.result is not None:
        yield update.result
