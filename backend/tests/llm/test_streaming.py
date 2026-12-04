from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

from app.core.config import LLMCacheMode
from app.llm.client import (
    ChatMessage,
    ChatRole,
    HttpChatTransport,
    LLMClient,
    ResponseCache,
    TransientLLMError,
)
from app.llm.privacy import Pseudonymizer
from app.llm.streaming import STREAM_END, parse_stream_line
from app.services.exceptions import ExternalServiceError
from tests.llm.fakes import fake_client

MESSAGES = [ChatMessage(role=ChatRole.USER, content="Bonjour Léa")]
PRIVACY = Pseudonymizer({"Léa": "Student_1"})


def test_parse_stream_line_reads_deltas_and_the_end() -> None:
    chunk = '{"choices":[{"delta":{"content":"Bon"}}]}'
    assert parse_stream_line(f"data: {chunk}") == "Bon"
    assert parse_stream_line('data: {"choices":[{"delta":{"role":"assistant"}}]}') is None
    assert parse_stream_line('data: {"choices":[]}') is None
    assert parse_stream_line("") is None
    assert parse_stream_line(": keep-alive") is None
    assert parse_stream_line("data: [DONE]") is STREAM_END
    with pytest.raises(ExternalServiceError):
        parse_stream_line("data: {not json")


def test_stream_yields_deltas_sanitizes_and_records_content() -> None:
    llm, transport = fake_client(["Salut Student_1, ça va ?"])
    stream = llm.stream(MESSAGES, "m", PRIVACY)
    assert transport.payloads == []
    assert "".join(stream) == "Salut Student_1, ça va ?"
    assert stream.content == "Salut Student_1, ça va ?"
    assert stream.sent_messages[0].content == "Bonjour Student_1"
    assert "stream" not in transport.payloads[0]


def test_stream_retries_before_the_first_delta_only() -> None:
    llm, transport = fake_client([TransientLLMError("down"), "ok"])
    assert "".join(llm.stream(MESSAGES, "m", PRIVACY)) == "ok"
    assert len(transport.payloads) == 2

    class BreaksMidway:
        def send(self, payload: dict[str, object]) -> str:
            raise AssertionError

        def stream(self, payload: dict[str, object]) -> Iterator[str]:
            yield "Hal"
            raise TransientLLMError("cut")

    client = LLMClient(BreaksMidway(), ResponseCache(Path("/nonexistent"), LLMCacheMode.OFF), 2, 0)
    with pytest.raises(ExternalServiceError):
        list(client.stream(MESSAGES, "m", PRIVACY))


def test_stream_shares_the_cache_with_complete(tmp_path: Path) -> None:
    llm, transport = fake_client(
        ["Réponse"], cache_dir=tmp_path, cache_mode=LLMCacheMode.READ_WRITE
    )
    assert llm.complete(MESSAGES, "m", PRIVACY).content == "Réponse"
    replay, _ = fake_client([], cache_dir=tmp_path, cache_mode=LLMCacheMode.READ)
    assert list(replay.stream(MESSAGES, "m", PRIVACY)) == ["Réponse"]
    assert len(transport.payloads) == 1


def http_transport(handler: Callable[[httpx.Request], httpx.Response]) -> HttpChatTransport:
    transport = HttpChatTransport("https://llm.test/v1", "key", timeout_seconds=1)
    transport._client = httpx.Client(  # Swap the network for a fake.
        base_url="https://llm.test/v1", transport=httpx.MockTransport(handler)
    )
    return transport


def test_http_transport_streams_server_sent_events() -> None:
    body = (
        'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"Bon"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"jour"}}]}\n\n'
        "data: [DONE]\n\n"
    )
    seen: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.content)
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    assert list(http_transport(handler).stream({"model": "m"})) == ["Bon", "jour"]
    assert b'"stream":true' in seen[0].replace(b" ", b"")


def test_http_transport_classifies_errors() -> None:
    overloaded = http_transport(lambda _: httpx.Response(503))
    with pytest.raises(TransientLLMError):
        list(overloaded.stream({"model": "m"}))
    rejected = http_transport(lambda _: httpx.Response(401))
    with pytest.raises(ExternalServiceError):
        rejected.send({"model": "m"})
