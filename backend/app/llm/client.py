"""Single wrapper for every LLM call (section 7 of the coding rules).

It applies the privacy layer, handles timeouts and retries, logs the model ID
and latency, and can serve responses from a file cache for demos (DEMO-02).
"""

import hashlib
import json
import logging
import time
from collections.abc import Callable
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Final, Protocol

import httpx
from pydantic import BaseModel

from app.core.config import LLMCacheMode, Settings, get_settings
from app.llm.privacy import Pseudonymizer
from app.services.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)

CHAT_COMPLETIONS_PATH: Final[str] = "/chat/completions"
HTTP_TOO_MANY_REQUESTS: Final[int] = 429
HTTP_SERVER_ERROR_MIN: Final[int] = 500
MILLISECONDS_PER_SECOND: Final[int] = 1000
DEFAULT_TEMPERATURE: Final[float] = 0.3
DEFAULT_MAX_TOKENS: Final[int] = 1024


class ChatRole(StrEnum):
    """Author of a chat message."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(BaseModel):
    """One message of a chat completion request."""

    role: ChatRole
    content: str


class ChatResult(BaseModel):
    """A completion and what was really sent to the model (PRIV-03)."""

    content: str
    model: str
    latency_ms: int
    cached: bool
    sent_messages: list[ChatMessage]


class TransientLLMError(Exception):
    """A failure worth retrying: timeout, network error, 429 or 5xx."""


class ChatTransport(Protocol):
    """Sends a chat completion payload and returns the generated text."""

    def send(self, payload: dict[str, object]) -> str:
        """Send the payload.

        Args:
            payload: OpenAI-compatible chat completion request body.

        Returns:
            The content of the first choice.
        """
        ...


class HttpChatTransport:
    """OpenAI-compatible HTTP transport for the Public AI Inference Utility."""

    def __init__(self, base_url: str, api_key: str, timeout_seconds: float) -> None:
        """Create the HTTP client.

        Args:
            base_url: API root, for example ``https://api.publicai.co/v1``.
            api_key: Bearer token.
            timeout_seconds: Timeout of each request.
        """
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout_seconds,
        )

    def send(self, payload: dict[str, object]) -> str:
        """Post the payload and extract the generated text.

        Args:
            payload: Request body.

        Returns:
            The content of the first choice.

        Raises:
            TransientLLMError: On timeouts, network errors, 429 and 5xx.
            ExternalServiceError: On other HTTP errors or malformed responses.
        """
        try:
            response = self._client.post(CHAT_COMPLETIONS_PATH, json=payload)
        except httpx.TransportError as error:
            raise TransientLLMError(str(error)) from error
        if response.status_code == HTTP_TOO_MANY_REQUESTS or (
            response.status_code >= HTTP_SERVER_ERROR_MIN
        ):
            raise TransientLLMError(f"HTTP {response.status_code}")
        if response.is_error:
            raise ExternalServiceError(f"LLM request rejected with HTTP {response.status_code}")
        try:
            return str(response.json()["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ExternalServiceError("Malformed LLM response") from error


class ResponseCache:
    """File cache of completions keyed by the sanitized request (DEMO-02)."""

    def __init__(self, directory: Path, mode: LLMCacheMode) -> None:
        """Configure the cache.

        Args:
            directory: Where cached responses are stored as JSON files.
            mode: Whether to read and/or write the cache.
        """
        self._directory = directory
        self._mode = mode

    @staticmethod
    def key(payload: dict[str, object]) -> str:
        """Compute the cache key of a request.

        Args:
            payload: Sanitized request body.

        Returns:
            The SHA-256 of the canonical JSON payload.
        """
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode()).hexdigest()

    def get(self, payload: dict[str, object]) -> str | None:
        """Return a cached completion, if reading is enabled and one exists.

        Args:
            payload: Sanitized request body.

        Returns:
            The cached text, or None.
        """
        path = self._directory / f"{self.key(payload)}.json"
        if self._mode == LLMCacheMode.OFF or not path.exists():
            return None
        return str(json.loads(path.read_text(encoding="utf-8"))["content"])

    def put(self, payload: dict[str, object], content: str) -> None:
        """Store a completion if writing is enabled.

        Args:
            payload: Sanitized request body.
            content: Generated text.
        """
        if self._mode != LLMCacheMode.READ_WRITE:
            return
        self._directory.mkdir(parents=True, exist_ok=True)
        record = {"request": payload, "content": content}
        path = self._directory / f"{self.key(payload)}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")


class LLMClient:
    """The only entry point to language models in the application."""

    def __init__(
        self,
        transport: ChatTransport,
        cache: ResponseCache,
        max_retries: int,
        backoff_seconds: float,
        *,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Assemble the client.

        Args:
            transport: Sends requests to the model.
            cache: Response cache.
            max_retries: Retries after a transient failure.
            backoff_seconds: Base delay, doubled after each retry.
            sleep: Sleep function, injected for tests.
            clock: Monotonic clock in seconds, injected for tests.
        """
        self._transport = transport
        self._cache = cache
        self._max_retries = max_retries
        self._backoff_seconds = backoff_seconds
        self._sleep = sleep
        self._clock = clock

    def complete(
        self,
        messages: list[ChatMessage],
        model: str,
        pseudonymizer: Pseudonymizer,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> ChatResult:
        """Run a chat completion on sanitized messages.

        Args:
            messages: Conversation, possibly containing personal data.
            model: Model ID from the settings.
            pseudonymizer: Privacy layer for this request (mandatory, PRIV-01).
            temperature: Sampling temperature.
            max_tokens: Maximum generated tokens.

        Returns:
            The completion and the exact sanitized messages sent.

        Raises:
            ExternalServiceError: When the model stays unreachable after retries.
        """
        sent = [
            m.model_copy(update={"content": pseudonymizer.sanitize(m.content)}) for m in messages
        ]
        payload: dict[str, object] = {
            "model": model,
            "messages": [m.model_dump(mode="json") for m in sent],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        start = self._clock()
        cached = self._cache.get(payload)
        content = cached if cached is not None else self._send_with_retries(payload)
        if cached is None:
            self._cache.put(payload, content)
        latency_ms = round((self._clock() - start) * MILLISECONDS_PER_SECOND)
        logger.info(
            "LLM call model=%s latency_ms=%d cached=%s", model, latency_ms, cached is not None
        )
        return ChatResult(
            content=content,
            model=model,
            latency_ms=latency_ms,
            cached=cached is not None,
            sent_messages=sent,
        )

    def _send_with_retries(self, payload: dict[str, object]) -> str:
        """Send a request, retrying transient failures with exponential backoff.

        Args:
            payload: Sanitized request body.

        Returns:
            The generated text.

        Raises:
            ExternalServiceError: When every try failed.
        """
        for attempt in range(self._max_retries + 1):
            try:
                return self._transport.send(payload)
            except TransientLLMError as error:
                logger.warning("LLM call failed (try %d): %s", attempt + 1, error)
                if attempt < self._max_retries:
                    self._sleep(self._backoff_seconds * 2**attempt)
        raise ExternalServiceError("The language model is unavailable, please try again later")


def build_llm_client(settings: Settings) -> LLMClient:
    """Create the LLM client from the settings.

    Args:
        settings: Application settings.

    Returns:
        A client talking to the Public AI API.
    """
    transport = HttpChatTransport(
        settings.publicai_base_url,
        settings.publicai_api_key.get_secret_value(),
        settings.llm_timeout_seconds,
    )
    return LLMClient(
        transport=transport,
        cache=ResponseCache(settings.llm_cache_dir, settings.llm_cache_mode),
        max_retries=settings.llm_max_retries,
        backoff_seconds=settings.llm_retry_backoff_seconds,
    )


@lru_cache
def get_llm_client() -> LLMClient:
    """Return the process-wide LLM client (FastAPI dependency; tests override it).

    Returns:
        The shared client.
    """
    return build_llm_client(get_settings())
