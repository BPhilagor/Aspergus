import pytest
from pydantic import BaseModel

from app.llm.client import ChatMessage, ChatRole
from app.llm.privacy import Pseudonymizer
from app.llm.structured import complete_structured, extract_json
from app.services.exceptions import ExternalServiceError
from tests.llm.fakes import fake_client


class Answer(BaseModel):
    value: int


PROMPT = [ChatMessage(role=ChatRole.USER, content="Give JSON")]


def test_extract_json_strips_markdown_fences() -> None:
    assert extract_json('Sure:\n```json\n{"value": 1}\n```') == '{"value": 1}'
    assert extract_json(' {"value": 1} ') == '{"value": 1}'


def test_invalid_output_is_retried_with_the_error_fed_back() -> None:
    client, transport = fake_client(['{"value": "abc"}', '```json\n{"value": 4}\n```'])
    result = complete_structured(client, PROMPT, Answer, "m", Pseudonymizer({}))
    assert (result.value.value, result.tries) == (4, 2)
    retry_messages = transport.payloads[1]["messages"]
    assert isinstance(retry_messages, list)
    assert "value" in retry_messages[-1]["content"]
    assert retry_messages[-2]["role"] == "assistant"


def test_gives_up_after_two_retries() -> None:
    client, transport = fake_client(["nope", "nope", "nope"])
    with pytest.raises(ExternalServiceError) as info:
        complete_structured(client, PROMPT, Answer, "m", Pseudonymizer({}))
    assert info.value.code == "llm_invalid_output"
    assert len(transport.payloads) == 3
