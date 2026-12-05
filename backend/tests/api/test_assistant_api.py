from fastapi.testclient import TestClient

from app.llm.client import TransientLLMError, get_llm_client
from tests.conftest import register
from tests.factories import NO_PLAN, mcq_raw
from tests.llm.fakes import fake_client

STREAM_URL = "/api/assistant/stream"


def start_attempt(client: TestClient) -> tuple[TestClient, int, int]:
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
    return student, sid, student.post(f"/api/sessions/{sid}/next").json()["attempt_id"]


def body(sid: int, attempt_id: int | None) -> dict[str, object]:
    return {
        "message": "Hilfe",
        "page": {"path": f"/sessions/{sid}/play", "attempt_id": attempt_id},
        "forms": [],
    }


def event_names(text: str) -> list[str]:
    return [block.split("\n", 1)[0] for block in text.strip().split("\n\n")]


def test_stream_sends_actions_deltas_then_the_reply(client: TestClient) -> None:
    plan = '{"tool": null, "actions": [{"type": "navigate", "path": "/classes"}]}'
    llm, _ = fake_client([plan, "Was bedeutet der Nenner?"])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    student, sid, attempt_id = start_attempt(client)

    response = student.post(STREAM_URL, json=body(sid, attempt_id))

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = event_names(response.text)
    assert events[0] == "event: actions"
    assert events[1] == "event: delta"
    assert events[-1] == "event: done"
    history = student.get("/api/assistant/messages").json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["actions"] == [{"type": "navigate", "path": "/classes"}]
    assert student.post("/api/assistant/conversations").status_code == 204
    assert student.get("/api/assistant/messages").json() == []


def test_stream_reports_model_failure_as_an_event(client: TestClient) -> None:
    llm, _ = fake_client([NO_PLAN, *[TransientLLMError("down")] * 3])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    student, sid, attempt_id = start_attempt(client)
    response = student.post(STREAM_URL, json=body(sid, attempt_id))
    assert response.status_code == 200
    assert event_names(response.text) == ["event: error"]
    assert '"code":"llm_unavailable"' in response.text


def test_stream_checks_the_exercise_before_streaming(client: TestClient) -> None:
    _student, sid, attempt_id = start_attempt(client)
    other = TestClient(client.app)
    register(other, "o@x.ch", "student")
    assert other.post(STREAM_URL, json=body(sid, attempt_id)).status_code == 404
    assert (
        other.post(STREAM_URL, json={**body(sid, None), "page": {"path": "x"}}).status_code == 422
    )
