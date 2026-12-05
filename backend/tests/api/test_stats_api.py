import json

from fastapi.testclient import TestClient

from app.llm.client import get_llm_client
from tests.conftest import register
from tests.factories import mcq_raw
from tests.llm.fakes import fake_client


def test_stats_endpoints_follow_the_solving_flow(client: TestClient) -> None:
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
    attempt_id = student.post(f"/api/sessions/{sid}/next").json()["attempt_id"]
    student.post(f"/api/attempts/{attempt_id}/answer", json={"answer": "b"})

    mine = student.get(f"/api/sessions/{sid}/progress")
    assert mine.status_code == 200, mine.text
    assert mine.json()["skills"][0]["level"] == "weak"
    assert mine.json()["status"] == "to_review"
    assert mine.json()["stages"] == [{"kind": "round", "number": 1}]
    assert mine.json()["evolution"] == [{"skill": "fractions.comparison", "mastery": [0.0]}]
    dashboard = client.get(f"/api/classes/{classroom['id']}/stats").json()
    assert dashboard["weak_skills"] == ["fractions.comparison"]
    assert dashboard["misconceptions"][0]["misconception"] == "fractions.bigger_denominator"
    assert student.get(f"/api/classes/{classroom['id']}/stats").status_code == 403
    assert client.get(f"/api/sessions/{sid}/progress").status_code == 403


def solved_session(client: TestClient, class_id: int, email: str, answer: str) -> int:
    """A published session with one MCQ, answered once by a newly joined student."""
    student = TestClient(client.app)
    register(student, email, "student", "Léa")
    classroom = client.get(f"/api/classes/{class_id}").json()
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})
    sid = client.post(
        f"/api/classes/{class_id}/sessions", json={"title": "S", "language": "de"}
    ).json()["id"]
    client.post(f"/api/sessions/{sid}/exercises", json={"templates": [mcq_raw()]})
    client.patch(f"/api/sessions/{sid}", json={"published": True})
    attempt_id = student.post(f"/api/sessions/{sid}/next").json()["attempt_id"]
    student.post(f"/api/attempts/{attempt_id}/answer", json={"answer": answer})
    return sid


def test_stats_default_to_the_session_answered_last(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    class_id = client.post("/api/classes", json={"name": "5A"}).json()["id"]
    first = solved_session(client, class_id, "a1@x.ch", "a")
    second = solved_session(client, class_id, "a2@x.ch", "b")

    dashboard = client.get(f"/api/classes/{class_id}/stats").json()
    assert (dashboard["session_id"], dashboard["answered"]) == (second, 1)
    scoped = client.get(f"/api/classes/{class_id}/stats?session_id={first}").json()
    assert (scoped["session_id"], scoped["answered"]) == (first, 1)
    assert client.get(f"/api/classes/{class_id}/stats?session_id=999").status_code == 404


def test_progress_of_a_student_without_answers_is_empty(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    sid = solved_session(client, classroom["id"], "a1@x.ch", "b")
    student = TestClient(client.app)
    register(student, "quiet@x.ch", "student", "Noah")
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})
    mine = student.get(f"/api/sessions/{sid}/progress").json()
    assert (mine["status"], mine["answered"], mine["evolution"]) == ("not_done", 0, [])
    listed = student.get(f"/api/classes/{classroom['id']}/sessions").json()
    assert [s["status"] for s in listed] == ["not_done"]


def test_teacher_sets_the_attempts_required_per_skill(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    sid = solved_session(client, classroom["id"], "a1@x.ch", "a")
    url = f"/api/sessions/{sid}/skills"
    assert client.get(url).json() == [
        {
            "skill": "fractions.comparison",
            "exercise_count": 1,
            "required": 1,
            "default_required": 1,
        }
    ]
    body = {"targets": [{"skill": "fractions.comparison", "required": 2}]}
    assert client.put(url, json=body).json()[0]["required"] == 2
    dashboard = client.get(f"/api/classes/{classroom['id']}/stats?session_id={sid}").json()
    (cell,) = dashboard["students"][0]["skills"]
    assert (cell["required"], cell["mastery"], cell["history"]) == (2, 0.5, [1.0])
    too_many = {"targets": [{"skill": "fractions.comparison", "required": 99}]}
    assert client.put(url, json=too_many).status_code == 422
    unknown = {"targets": [{"skill": "nope", "required": 2}]}
    assert client.put(url, json=unknown).status_code == 422


def test_diagnosis_analyses_the_selected_session(client: TestClient) -> None:
    llm, transport = fake_client(["Summary of the latest.", "Summary of the first."])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    register(client, "t@x.ch", "teacher")
    class_id = client.post("/api/classes", json={"name": "5A"}).json()["id"]
    first = solved_session(client, class_id, "a1@x.ch", "b")
    solved_session(client, class_id, "a2@x.ch", "a")

    latest = client.post(f"/api/classes/{class_id}/diagnosis")
    assert latest.status_code == 200, latest.text
    scoped = client.post(f"/api/classes/{class_id}/diagnosis?session_id={first}")
    assert scoped.json()["summary"] == "Summary of the first."
    sent_latest, sent_first = (json.dumps(p) for p in transport.payloads)
    assert "fractions.bigger_denominator" not in sent_latest
    assert "fractions.bigger_denominator" in sent_first
    assert client.post(f"/api/classes/{class_id}/diagnosis?session_id=999").status_code == 404


def test_practice_plan_creates_a_draft_session(client: TestClient) -> None:
    reply = json.dumps(
        {
            "title": "Encore des fractions",
            "objectives": "Comparer des fractions.",
            "skills": ["fractions.comparison"],
            "difficulty": 2,
            "rationale": "Une seule réponse.",
        }
    )
    llm, _ = fake_client([reply])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    register(client, "t@x.ch", "teacher")
    class_id = client.post("/api/classes", json={"name": "5A"}).json()["id"]
    first = solved_session(client, class_id, "a1@x.ch", "b")

    response = client.post(f"/api/classes/{class_id}/practice-sessions?session_id={first}")
    assert response.status_code == 201, response.text
    plan = response.json()
    assert plan["source_session_id"] == first
    created = client.get(f"/api/sessions/{plan['session_id']}").json()
    assert (created["title"], created["published"]) == ("Encore des fractions", False)
