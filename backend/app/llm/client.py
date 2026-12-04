"""Single wrapper for every LLM call (section 7 of the coding rules).

It applies the privacy layer, handles timeouts and retries, logs the model ID
and latency, and can serve responses from a file cache for demos (DEMO-02).
"""

import hashlib
import json
import logging
import time
from collections.abc import Callable, Iterator
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Final, Protocol

import httpx
from pydantic import BaseModel

from app.core.config import LLMCacheMode, Settings, get_settings
from app.llm.privacy import Pseudonymizer
from app.llm.streaming import StreamEnd, parse_stream_line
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

    def stream(self, payload: dict[str, object]) -> Iterator[str]:
        """Send the payload and yield the generated text as it arrives (TUT-05).

        Args:
            payload: OpenAI-compatible chat completion request body.

        Returns:
            An iterator over text deltas.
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
        _check_status(response)
        try:
            return str(response.json()["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ExternalServiceError("Malformed LLM response") from error

    def stream(self, payload: dict[str, object]) -> Iterator[str]:
        """Post the payload with ``stream: true`` and yield the text deltas.

        Args:
            payload: Request body.

        Yields:
            Text deltas of the first choice, in order.

        Raises:
            TransientLLMError: On timeouts, network errors, 429 and 5xx.
            ExternalServiceError: On other HTTP errors or malformed events.
        """
        try:
            with self._client.stream(
                "POST", CHAT_COMPLETIONS_PATH, json={**payload, "stream": True}
            ) as response:
                _check_status(response)
                for line in response.iter_lines():
                    delta = parse_stream_line(line)
                    if isinstance(delta, StreamEnd):
                        return
                    if delta:
                        yield delta
        except httpx.TransportError as error:
            raise TransientLLMError(str(error)) from error


def _check_status(response: httpx.Response) -> None:
    """Classify an HTTP error status of the model API.

    Args:
        response: Response, possibly not read yet.

    Raises:
        TransientLLMError: On 429 and 5xx.
        ExternalServiceError: On other HTTP errors.
    """
    if response.status_code == HTTP_TOO_MANY_REQUESTS or (
        response.status_code >= HTTP_SERVER_ERROR_MIN
    ):
        raise TransientLLMError(f"HTTP {response.status_code}")
    if response.is_error:
        raise ExternalServiceError(f"LLM request rejected with HTTP {response.status_code}")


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


class ChatStream:
    """A streamed completion: iterate it once to get the text deltas."""

    def __init__(
        self,
        chunks: Iterator[str],
        model: str,
        sent_messages: list[ChatMessage],
        *,
        clock: Callable[[], float],
        on_done: Callable[[str, int, int], None],
        cached: bool = False,
    ) -> None:
        """Wrap the deltas.

        Args:
            chunks: Text deltas from the transport or the cache.
            model: Model ID.
            sent_messages: Sanitized messages sent (PRIV-03).
            clock: Monotonic clock in seconds.
            on_done: Called with the full text, the first-delta latency and the
                total latency in milliseconds once the stream ends.
            cached: Whether the deltas are replayed from the cache.
        """
        self._chunks = chunks
        self.model = model
        self.cached = cached
        self.sent_messages = sent_messages
        self._clock = clock
        self._on_done = on_done
        self.content = ""

    def __iter__(self) -> Iterator[str]:
        """Yield the deltas, then record the full text in ``content``.

        Yields:
            Text deltas, in order.
        """
        start = self._clock()
        first_ms = 0
        parts: list[str] = []
        for delta in self._chunks:
            if not parts:
                first_ms = _elapsed_ms(start, self._clock())
            parts.append(delta)
            yield delta
        self.content = "".join(parts)
        self._on_done(self.content, first_ms, _elapsed_ms(start, self._clock()))


def _elapsed_ms(start: float, end: float) -> int:
    """Convert a clock interval to milliseconds.

    Args:
        start: Start time in seconds.
        end: End time in seconds.

    Returns:
        The rounded duration in milliseconds.
    """
    return round((end - start) * MILLISECONDS_PER_SECOND)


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
        *,
        on_delta: Callable[[str], None] | None = None,
    ) -> ChatResult:
        """Run a chat completion on sanitized messages.

        Args:
            messages: Conversation, possibly containing personal data.
            model: Model ID from the settings.
            pseudonymizer: Privacy layer for this request (mandatory, PRIV-01).
            temperature: Sampling temperature.
            max_tokens: Maximum generated tokens.
            on_delta: If given, the completion is streamed and each text delta is
                passed to it as it arrives, to show progress. The result is the same.

        Returns:
            The completion and the exact sanitized messages sent.

        Raises:
            ExternalServiceError: When the model stays unreachable after retries.
        """
        if on_delta is not None:
            return self._complete_streamed(
                self.stream(messages, model, pseudonymizer, temperature, max_tokens), on_delta
            )
        sent, payload = _build_payload(messages, model, pseudonymizer, temperature, max_tokens)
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

    def _complete_streamed(self, stream: ChatStream, on_delta: Callable[[str], None]) -> ChatResult:
        """Consume a stream into a complete result, reporting each delta.

        Args:
            stream: Started stream.
            on_delta: Receives each text delta.

        Returns:
            The completion, as `complete` returns it.
        """
        start = self._clock()
        for delta in stream:
            on_delta(delta)
        return ChatResult(
            content=stream.content,
            model=stream.model,
            latency_ms=_elapsed_ms(start, self._clock()),
            cached=stream.cached,
            sent_messages=stream.sent_messages,
        )

    def stream(
        self,
        messages: list[ChatMessage],
        model: str,
        pseudonymizer: Pseudonymizer,
        temperature: float = DEFAULT_TEMPERATURE,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> ChatStream:
        """Start a streamed chat completion on sanitized messages (TUT-05).

        Nothing is sent before the stream is iterated. A cached response is
        replayed as a single delta.

        Args:
            messages: Conversation, possibly containing personal data.
            model: Model ID from the settings.
            pseudonymizer: Privacy layer for this request (mandatory, PRIV-01).
            temperature: Sampling temperature.
            max_tokens: Maximum generated tokens.

        Returns:
            The stream, with the exact sanitized messages sent.
        """
        sent, payload = _build_payload(messages, model, pseudonymizer, temperature, max_tokens)
        cached = self._cache.get(payload)
        chunks = iter([cached]) if cached is not None else self._stream_with_retries(payload)

        def on_done(content: str, first_ms: int, total_ms: int) -> None:
            if cached is None:
                self._cache.put(payload, content)
            logger.info(
                "LLM stream model=%s first_token_ms=%d latency_ms=%d cached=%s",
                model,
                first_ms,
                total_ms,
                cached is not None,
            )

        return ChatStream(
            chunks, model, sent, clock=self._clock, on_done=on_done, cached=cached is not None
        )

    def _stream_with_retries(self, payload: dict[str, object]) -> Iterator[str]:
        """Stream a request, retrying transient failures that happen before any text.

        Args:
            payload: Sanitized request body.

        Yields:
            Text deltas.

        Raises:
            ExternalServiceError: When every try failed, or the stream broke midway.
        """
        for attempt in range(self._max_retries + 1):
            started = False
            try:
                for delta in self._transport.stream(payload):
                    started = True
                    yield delta
                return
            except TransientLLMError as error:
                if started:
                    raise ExternalServiceError("The language model stopped answering") from error
                logger.warning("LLM stream failed (try %d): %s", attempt + 1, error)
                if attempt < self._max_retries:
                    self._sleep(self._backoff_seconds * 2**attempt)
        raise ExternalServiceError("The language model is unavailable, please try again later")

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


def _build_payload(
    messages: list[ChatMessage],
    model: str,
    pseudonymizer: Pseudonymizer,
    temperature: float,
    max_tokens: int,
) -> tuple[list[ChatMessage], dict[str, object]]:
    """Sanitize the messages and build the request body.

    Args:
        messages: Conversation, possibly containing personal data.
        model: Model ID.
        pseudonymizer: Privacy layer (PRIV-01).
        temperature: Sampling temperature.
        max_tokens: Maximum generated tokens.

    Returns:
        The sanitized messages and the request body. The body never has
        ``stream``, so streamed and plain calls share the cache.
    """
    sent = [m.model_copy(update={"content": pseudonymizer.sanitize(m.content)}) for m in messages]
    payload: dict[str, object] = {
        "model": model,
        "messages": [m.model_dump(mode="json") for m in sent],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    return sent, payload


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
