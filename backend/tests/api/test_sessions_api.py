from fastapi.testclient import TestClient

from tests.conftest import register
from tests.factories import mcq_raw, numeric_raw


def setup_class(client: TestClient) -> tuple[TestClient, int]:
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    student = TestClient(client.app)
    register(student, "s@x.ch", "student")
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})
    return student, classroom["id"]


def test_teacher_authors_and_student_solves(client: TestClient) -> None:
    student, class_id = setup_class(client)
    session = client.post(
        f"/api/classes/{class_id}/sessions", json={"title": "Fractions", "language": "fr"}
    ).json()
    sid = session["id"]
    created = client.post(f"/api/sessions/{sid}/exercises", json={"templates": [mcq_raw()]})
    assert created.status_code == 201
    exercise_id = created.json()[0]["id"]
    preview = client.get(f"/api/exercises/{exercise_id}/preview").json()
    assert preview["expected"] == "1/2"

    assert student.post(f"/api/sessions/{sid}/next").status_code == 404
    published = client.patch(f"/api/sessions/{sid}", json={"published": True}).json()
    assert published["published"] is True

    served = student.post(f"/api/sessions/{sid}/next").json()
    assert "correct" not in str(served["exercise"])
    result = student.post(f"/api/attempts/{served['attempt_id']}/answer", json={"answer": "a"})
    assert result.json()["correct"] is True
    assert student.post(f"/api/sessions/{sid}/next").json()["done"] is True

    restarted = student.post(f"/api/sessions/{sid}/restart").json()
    assert (restarted["done"], restarted["answered"]) == (False, 0)
    assert restarted["previous_rounds"] == [{"number": 1, "answered": 1, "correct": 1}]
    assert student.get(f"/api/sessions/{sid}").json()["answered"] == 0
    assert client.post(f"/api/sessions/{sid}/restart").status_code == 403


def test_invalid_import_returns_indexed_field_errors(client: TestClient) -> None:
    _, class_id = setup_class(client)
    sid = client.post(
        f"/api/classes/{class_id}/sessions", json={"title": "S", "language": "fr"}
    ).json()["id"]
    response = client.post(
        f"/api/sessions/{sid}/exercises",
        json={"templates": [numeric_raw(), numeric_raw(difficulty=9)]},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "invalid_template"
    assert body["details"][0]["loc"][:2] == ["templates", 1]
    assert client.get(f"/api/sessions/{sid}/exercises").json() == []


def test_student_cannot_author(client: TestClient) -> None:
    student, class_id = setup_class(client)
    response = student.post(
        f"/api/classes/{class_id}/sessions", json={"title": "S", "language": "fr"}
    )
    assert response.status_code == 403


def test_student_overview_lists_the_round_with_corrections(client: TestClient) -> None:
    student, class_id = setup_class(client)
    sid = client.post(
        f"/api/classes/{class_id}/sessions", json={"title": "S", "language": "de"}
    ).json()["id"]
    client.post(f"/api/sessions/{sid}/exercises", json={"templates": [mcq_raw(), mcq_raw()]})
    client.patch(f"/api/sessions/{sid}", json={"published": True})
    served = student.post(f"/api/sessions/{sid}/next").json()
    student.post(f"/api/attempts/{served['attempt_id']}/answer", json={"answer": "b"})

    overview = student.get(f"/api/sessions/{sid}/overview")
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert (body["total"], body["answered"], body["correct"], body["round_number"]) == (2, 1, 0, 1)
    assert body["items"][0]["answer"] == "1/3"
    assert body["items"][0]["expected"] == "1/2"
    assert body["items"][1]["expected"] is None
    assert client.get(f"/api/sessions/{sid}/overview").status_code == 403
