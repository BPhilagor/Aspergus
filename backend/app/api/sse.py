"""Server-sent events helpers for streamed endpoints (TUT-05)."""

import logging
from collections.abc import Iterator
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


def sse_response(items: Iterator[BaseModel], *, final: type[BaseModel]) -> StreamingResponse:
    """Stream items as events: `final` instances are ``done``, others ``delta``.

    A domain error raised while streaming becomes an ``error`` event with the
    common error body, since the HTTP status is already sent.

    Args:
        items: Items produced by a service.
        final: Type of the last item.

    Returns:
        The streaming response.
    """

    def events() -> Iterator[str]:
        try:
            for item in items:
                kind = StreamEvent.DONE if isinstance(item, final) else StreamEvent.DELTA
                yield format_event(kind, item)
        except DomainError as error:
            logger.warning("Stream failed: %s", error.code)
            yield format_event(StreamEvent.ERROR, error_body(error))

    return StreamingResponse(events(), media_type=SSE_MEDIA_TYPE, headers=SSE_HEADERS)
