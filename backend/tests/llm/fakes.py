"""Fake LLM transport for tests: never touches the network."""

from collections.abc import Iterable, Iterator
from pathlib import Path

from app.core.config import LLMCacheMode
from app.llm.client import LLMClient, ResponseCache, TransientLLMError

STREAM_CHUNK_SIZE = 3


class FakeTransport:
    """Returns scripted answers (or raises scripted errors) and records payloads.

    Streams split an answer into chunks of `STREAM_CHUNK_SIZE` characters, to
    exercise cutting text at arbitrary points.
    """

    def __init__(self, answers: Iterable[str | Exception]) -> None:
        self.answers = list(answers)
        self.payloads: list[dict[str, object]] = []

    def stream(self, payload: dict[str, object]) -> Iterator[str]:
        answer = self.send(payload)
        for start in range(0, len(answer), STREAM_CHUNK_SIZE):
            yield answer[start : start + STREAM_CHUNK_SIZE]

    def send(self, payload: dict[str, object]) -> str:
        self.payloads.append(payload)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def fake_client(
    answers: Iterable[str | Exception],
    cache_dir: Path | None = None,
    cache_mode: LLMCacheMode = LLMCacheMode.OFF,
    max_retries: int = 2,
) -> tuple[LLMClient, FakeTransport]:
    transport = FakeTransport(answers)
    cache = ResponseCache(cache_dir or Path("/nonexistent"), cache_mode)
    client = LLMClient(transport, cache, max_retries, backoff_seconds=0, sleep=lambda _: None)
    return client, transport


__all__ = ["FakeTransport", "TransientLLMError", "fake_client"]
