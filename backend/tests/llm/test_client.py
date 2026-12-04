from pathlib import Path

import pytest

from app.core.config import LLMCacheMode
from app.llm.client import ChatMessage, ChatRole, TransientLLMError
from app.llm.privacy import Pseudonymizer
from app.services.exceptions import ExternalServiceError
from tests.llm.fakes import fake_client

MODEL = "swiss-ai/apertus-test"
PRIVACY = Pseudonymizer({"Léa Müller": "Student_3"})


def ask(text: str) -> list[ChatMessage]:
    return [ChatMessage(role=ChatRole.USER, content=text)]


def test_complete_sends_only_sanitized_text() -> None:
    client, transport = fake_client(["Hi"])
    result = client.complete(ask("I am Léa Müller, lea@x.ch"), MODEL, PRIVACY)
    sent = str(transport.payloads[0])
    assert "Léa" not in sent and "lea@x.ch" not in sent
    assert result.sent_messages[0].content == "I am Student_3, [email]"
    assert (result.content, result.model, result.cached) == ("Hi", MODEL, False)


def test_complete_with_on_delta_streams_and_returns_the_same_result() -> None:
    client, _ = fake_client(["A longer streamed answer for Léa Müller"])
    deltas: list[str] = []
    result = client.complete(ask("Hello Léa Müller"), MODEL, PRIVACY, on_delta=deltas.append)
    assert len(deltas) > 1
    assert "".join(deltas) == result.content == "A longer streamed answer for Léa Müller"
    assert result.sent_messages[0].content == "Hello Student_3"
    assert result.cached is False


def test_transient_errors_are_retried_then_succeed() -> None:
    client, transport = fake_client([TransientLLMError("503"), TransientLLMError("t/o"), "ok"])
    assert client.complete(ask("x"), MODEL, PRIVACY).content == "ok"
    assert len(transport.payloads) == 3


def test_persistent_failure_raises_service_error() -> None:
    client, _ = fake_client([TransientLLMError("down")] * 3)
    with pytest.raises(ExternalServiceError):
        client.complete(ask("x"), MODEL, PRIVACY)


def test_cache_serves_repeated_requests_without_calling_the_model(tmp_path: Path) -> None:
    writer, transport = fake_client(["cached answer"], tmp_path, LLMCacheMode.READ_WRITE)
    writer.complete(ask("same"), MODEL, PRIVACY)
    reader, reader_transport = fake_client([], tmp_path, LLMCacheMode.READ)
    result = reader.complete(ask("same"), MODEL, PRIVACY)
    assert (result.content, result.cached) == ("cached answer", True)
    assert reader_transport.payloads == []
    assert len(transport.payloads) == 1


def test_cache_off_never_writes(tmp_path: Path) -> None:
    client, _ = fake_client(["a"], tmp_path, LLMCacheMode.OFF)
    client.complete(ask("x"), MODEL, PRIVACY)
    assert list(tmp_path.iterdir()) == []
