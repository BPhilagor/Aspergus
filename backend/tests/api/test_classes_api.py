from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import register


def test_teacher_creates_class_and_student_joins(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    created = client.post("/api/classes", json={"name": "5A"})
    assert created.status_code == 201
    class_id, code = created.json()["id"], created.json()["join_code"]

    student = TestClient(client.app)
    register(student, "s@x.ch", "student", "Zoe")
    joined = student.post("/api/classes/join", json={"join_code": code})
    assert joined.status_code == 200
    assert joined.json()["join_code"] is None

    assert student.post("/api/classes", json={"name": "X"}).status_code == 403
    assert student.get(f"/api/classes/{class_id}/students").status_code == 403
    names = [s["display_name"] for s in client.get(f"/api/classes/{class_id}/students").json()]
    assert names == ["Zoe"]


def test_anonymous_user_gets_401(client: TestClient) -> None:
    assert client.get("/api/classes").status_code == 401


def test_create_app_is_importable() -> None:
    assert create_app().title
