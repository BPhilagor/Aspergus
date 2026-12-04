from fastapi.testclient import TestClient

from tests.conftest import register
from tests.factories import mcq_raw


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

    mine = student.get(f"/api/classes/{classroom['id']}/stats/me")
    assert mine.status_code == 200, mine.text
    assert mine.json()["skills"][0]["level"] == "weak"
    dashboard = client.get(f"/api/classes/{classroom['id']}/stats").json()
    assert dashboard["weak_skills"] == ["fractions.comparison"]
    assert dashboard["misconceptions"][0]["misconception"] == "fractions.bigger_denominator"
    assert student.get(f"/api/classes/{classroom['id']}/stats").status_code == 403
    assert client.get(f"/api/classes/{classroom['id']}/stats/me").status_code == 403
