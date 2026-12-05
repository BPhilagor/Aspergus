from fastapi.testclient import TestClient

from app.llm.client import get_llm_client
from tests.conftest import register
from tests.factories import mcq_raw
from tests.llm.fakes import fake_client


def test_student_review_flow(client: TestClient) -> None:
    llm, _ = fake_client(["Ein grösserer Nenner bedeutet kleinere Teile."])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    register(client, "t@x.ch", "teacher")
    classroom = client.post("/api/classes", json={"name": "5A"}).json()
    cid = classroom["id"]
    sid = client.post(f"/api/classes/{cid}/sessions", json={"title": "S", "language": "de"}).json()[
        "id"
    ]
    client.post(f"/api/sessions/{sid}/exercises", json={"templates": [mcq_raw()]})
    client.patch(f"/api/sessions/{sid}", json={"published": True})
    student = TestClient(client.app)
    register(student, "s@x.ch", "student")
    student.post("/api/classes/join", json={"join_code": classroom["join_code"]})

    url = f"/api/sessions/{sid}/remediation"
    body = {"skills": ["fractions.comparison"]}
    assert student.post(url, json=body).status_code == 422
    assert student.post(url, json={"skills": []}).status_code == 422
    attempt_id = student.post(f"/api/sessions/{sid}/next").json()["attempt_id"]
    student.post(f"/api/attempts/{attempt_id}/answer", json={"answer": "b"})

    created = student.post(url, json=body)
    assert created.status_code == 201, created.text
    review = created.json()
    assert review["reminder"] == "Ein grösserer Nenner bedeutet kleinere Teile."
    assert student.get(f"/api/remediations/{review['id']}").json()["sent_to_model"] == []
    assert [r["id"] for r in student.get(f"/api/sessions/{sid}/remediations").json()] == [
        review["id"]
    ]
    assert student.get(f"/api/sessions/{review['session_id']}").json()["review_of"] == sid
    served = student.post(f"/api/sessions/{review['session_id']}/next").json()
    assert served["total"] == 3
    assert [s["id"] for s in student.get(f"/api/classes/{cid}/sessions").json()] == [sid]
    assert client.post(url, json=body).status_code == 403
