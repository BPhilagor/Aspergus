from fastapi.testclient import TestClient

from tests.conftest import register
from tests.factories import mcq_raw


def test_translation_status_follows_the_reader(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    sid = client.post(
        f"/api/classes/{classroom['id']}/sessions", json={"title": "S", "language": "de"}
    ).json()["id"]
    client.post(f"/api/sessions/{sid}/exercises", json={"templates": [mcq_raw()]})
    client.patch(f"/api/sessions/{sid}", json={"published": True})
    student = TestClient(client.app)
    register(student, "s@x.ch", "student")
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})

    mine = student.get(f"/api/sessions/{sid}/translation").json()
    assert (mine["needed"], mine["missing"], mine["source_language"]) == (True, 2, "de")
    assert client.get(f"/api/sessions/{sid}/translation").json()["needed"] is False
    stranger = TestClient(client.app)
    register(stranger, "x@x.ch", "student")
    assert stranger.get(f"/api/sessions/{sid}/translation").status_code == 404
    assert stranger.get("/api/documents/999/text").status_code == 404
