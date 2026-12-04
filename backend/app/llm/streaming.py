"""Parsing of OpenAI-compatible server-sent events (TUT-05)."""

import json
from typing import Final

from app.services.exceptions import ExternalServiceError

DATA_PREFIX: Final[str] = "data:"
DONE_MARKER: Final[str] = "[DONE]"


class StreamEnd:
    """Marker returned by `parse_stream_line` for ``data: [DONE]``."""


STREAM_END: Final[StreamEnd] = StreamEnd()


def parse_stream_line(line: str) -> str | StreamEnd | None:
    """Read one line of a streamed chat completion.

    Args:
        line: Raw line, without its line break.

    Returns:
        The text delta of the first choice, `STREAM_END` at the end, or
        `None` for lines without text (blank lines, comments, role-only deltas).

    Raises:
        ExternalServiceError: If a data line is not a valid completion chunk.
    """
    if not line.startswith(DATA_PREFIX):
        return None
    data = line.removeprefix(DATA_PREFIX).strip()
    if data == DONE_MARKER:
        return STREAM_END
    try:
        choices = json.loads(data)["choices"]
        content = choices[0]["delta"].get("content") if choices else None
    except (KeyError, IndexError, TypeError, AttributeError, ValueError) as error:
        raise ExternalServiceError("Malformed LLM stream event") from error
    return content if isinstance(content, str) else None
