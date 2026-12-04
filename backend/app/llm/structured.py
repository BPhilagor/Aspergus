"""Structured LLM outputs validated against Pydantic schemas (GEN-03)."""

import json
import re
from collections.abc import Callable
from typing import Final

from pydantic import BaseModel, ValidationError

from app.llm.client import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    ChatMessage,
    ChatResult,
    ChatRole,
    LLMClient,
)
from app.llm.privacy import Pseudonymizer
from app.services.exceptions import ErrorCode, ExternalServiceError

MAX_VALIDATION_RETRIES: Final[int] = 2
MAX_ERROR_FEEDBACK_CHARS: Final[int] = 2000
CODE_FENCE_PATTERN: Final[re.Pattern[str]] = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
RETRY_INSTRUCTION: Final[str] = (
    "Your previous answer was not valid. Fix these errors and answer again with JSON only:\n"
)


class StructuredResult[T: BaseModel](BaseModel):
    """A validated object and the last raw completion it came from."""

    value: T
    raw: ChatResult
    tries: int


def extract_json(text: str) -> str:
    """Extract the JSON document from a completion, removing Markdown fences.

    Args:
        text: Raw completion.

    Returns:
        The JSON text.
    """
    match = CODE_FENCE_PATTERN.search(text)
    return (match.group(1) if match else text).strip()


def complete_structured[T: BaseModel](
    client: LLMClient,
    messages: list[ChatMessage],
    schema: type[T],
    model: str,
    pseudonymizer: Pseudonymizer,
    *,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    on_delta: Callable[[str], None] | None = None,
) -> StructuredResult[T]:
    """Ask for JSON matching a schema, feeding validation errors back on failure.

    Args:
        client: LLM client.
        messages: Prompt; it must ask for JSON matching the schema.
        schema: Pydantic model the output must satisfy.
        model: Model ID.
        pseudonymizer: Privacy layer.
        temperature: Sampling temperature.
        max_tokens: Maximum generated tokens per try.
        on_delta: Receives the text deltas of every try, to show progress.

    Returns:
        The validated value, the raw completion and the number of tries.

    Raises:
        ExternalServiceError: If the output is still invalid after the retries.
    """
    conversation = list(messages)
    for tries in range(1, MAX_VALIDATION_RETRIES + 2):
        result = client.complete(
            conversation, model, pseudonymizer, temperature, max_tokens, on_delta=on_delta
        )
        try:
            value = schema.model_validate_json(extract_json(result.content))
            return StructuredResult[T](value=value, raw=result, tries=tries)
        except (ValidationError, json.JSONDecodeError) as error:
            feedback = str(error)[:MAX_ERROR_FEEDBACK_CHARS]
            conversation += [
                ChatMessage(role=ChatRole.ASSISTANT, content=result.content),
                ChatMessage(role=ChatRole.USER, content=RETRY_INSTRUCTION + feedback),
            ]
    raise ExternalServiceError(
        "The language model returned invalid output", ErrorCode.LLM_INVALID_OUTPUT
    )
