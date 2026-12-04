from fastapi.testclient import TestClient

from app.llm.client import TransientLLMError, get_llm_client
from tests.conftest import register
from tests.factories import mcq_raw
from tests.llm.fakes import fake_client


def start_attempt(client: TestClient) -> tuple[TestClient, int]:
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    sid = client.post(
        f"/api/classes/{classroom['id']}/sessions", json={"title": "S", "language": "de"}
    ).json()["id"]
    client.post(f"/api/sessions/{sid}/exercises", json={"templates": [mcq_raw()]})
    client.patch(f"/api/sessions/{sid}", json={"published": True})
    student = TestClient(client.app)
    register(student, "s@x.ch", "student", "Léa")
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})
    return student, student.post(f"/api/sessions/{sid}/next").json()["attempt_id"]


def test_tutor_conversation(client: TestClient) -> None:
    llm, _ = fake_client(["Was bedeutet der Nenner?"])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    student, attempt_id = start_attempt(client)
    response = student.post(f"/api/attempts/{attempt_id}/tutor", json={"question": "Hilfe"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["message"]["content"] == "Was bedeutet der Nenner?"
    assert body["sent_to_model"][0]["role"] == "system"
    history = student.get(f"/api/attempts/{attempt_id}/tutor").json()
    assert [m["role"] for m in history] == ["student", "tutor"]


def test_tutor_reports_unavailable_model_with_503(client: TestClient) -> None:
    llm, _ = fake_client([TransientLLMError("down")] * 3)
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    student, attempt_id = start_attempt(client)
    response = student.post(f"/api/attempts/{attempt_id}/tutor", json={"question": "Hilfe"})
    assert response.status_code == 503
    assert response.json()["code"] == "llm_unavailable"


def test_tutor_stream_sends_deltas_then_the_reply(client: TestClient) -> None:
    llm, _ = fake_client(["Was bedeutet der Nenner?"])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    student, attempt_id = start_attempt(client)
    response = student.post(f"/api/attempts/{attempt_id}/tutor/stream", json={"question": "Hilfe"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [block.split("\n", 1)[0] for block in response.text.strip().split("\n\n")]
    assert events[0] == "event: delta"
    assert events[-1] == "event: done"
    assert '"content":"Was bedeutet der Nenner?"' in response.text


def test_tutor_stream_reports_model_failure_as_an_event(client: TestClient) -> None:
    llm, _ = fake_client([TransientLLMError("down")] * 3)
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    student, attempt_id = start_attempt(client)
    response = student.post(f"/api/attempts/{attempt_id}/tutor/stream", json={"question": "Hilfe"})
    assert response.status_code == 200
    assert response.text.startswith("event: error")
    assert '"code":"llm_unavailable"' in response.text


def test_tutor_stream_checks_access_before_streaming(client: TestClient) -> None:
    _student, attempt_id = start_attempt(client)
    other = TestClient(client.app)
    register(other, "o@x.ch", "student")
    response = other.post(f"/api/attempts/{attempt_id}/tutor/stream", json={"question": "Hi"})
    assert response.status_code == 404
