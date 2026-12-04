import json

from fastapi.testclient import TestClient

from app.llm.client import get_llm_client
from tests.conftest import register
from tests.factories import numeric_raw
from tests.llm.fakes import fake_client

REQUEST = {"objectives": "Additionner des fractions", "count": 1}


def setup(client: TestClient) -> tuple[int, dict[str, str]]:
    llm, _ = fake_client([json.dumps({"exercises": [numeric_raw()]})])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    session_id = client.post(
        f"/api/classes/{classroom['id']}/sessions", json={"title": "S", "language": "fr"}
    ).json()["id"]
    return session_id, classroom


def test_generated_exercises_need_approval(client: TestClient) -> None:
    session_id, classroom = setup(client)
    response = client.post(f"/api/sessions/{session_id}/generate", json=REQUEST)
    assert response.status_code == 201, response.text
    body = response.json()
    exercise = body["exercises"][0]
    assert (exercise["origin"], exercise["validated"]) == ("llm", False)
    assert body["sent_to_model"][0]["role"] == "system"
    publish = client.patch(f"/api/sessions/{session_id}", json={"published": True})
    assert publish.status_code == 422
    approved = client.post(f"/api/exercises/{exercise['id']}/approve")
    assert approved.json()["validated"] is True
    assert client.patch(f"/api/sessions/{session_id}", json={"published": True}).status_code == 200
    student = TestClient(client.app)
    register(student, "s@x.ch", "student")
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})
    assert student.get(f"/api/sessions/{session_id}").json()["exercise_count"] == 1


def test_generate_is_for_teachers_and_validates_input(client: TestClient) -> None:
    session_id, _ = setup(client)
    bad = client.post(f"/api/sessions/{session_id}/generate", json={"objectives": "", "count": 99})
    assert bad.status_code == 422
    student = TestClient(client.app)
    register(student, "s@x.ch", "student")
    forbidden = student.post(f"/api/sessions/{session_id}/generate", json=REQUEST)
    assert forbidden.status_code == 403
    assert student.post("/api/exercises/1/approve").status_code == 403
