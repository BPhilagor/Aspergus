import json

from fastapi.testclient import TestClient

from app.llm.client import get_llm_client
from tests.conftest import register
from tests.factories import numeric_raw
from tests.llm.fakes import fake_client


def test_rate_and_export(client: TestClient) -> None:
    llm, _ = fake_client([json.dumps({"exercises": [numeric_raw()]})])
    client.app.dependency_overrides[get_llm_client] = lambda: llm  # type: ignore[attr-defined]
    register(client, "t@x.ch", "teacher")
    cid = client.post("/api/classes", json={"name": "5A"}).json()["id"]
    sid = client.post(f"/api/classes/{cid}/sessions", json={"title": "S", "language": "fr"}).json()[
        "id"
    ]
    generated = client.post(f"/api/sessions/{sid}/generate", json={"objectives": "x", "count": 1})
    exercise_id = generated.json()["exercises"][0]["id"]

    rated = client.put(
        "/api/feedback",
        json={"kind": "exercise", "target_id": exercise_id, "rating": "up", "comment": "Bien"},
    )
    assert rated.status_code == 200, rated.text
    assert client.get(f"/api/classes/{cid}/feedback").json()[0]["rating"] == "up"
    assert client.get(f"/api/classes/{cid}/tutor-replies").json() == []
    export = client.get(f"/api/classes/{cid}/feedback/export")
    assert export.headers["content-type"].startswith("application/x-ndjson")
    assert "attachment" in export.headers["content-disposition"]
    assert json.loads(export.text)["comment"] == "Bien"

    student = TestClient(client.app)
    register(student, "s@x.ch", "student")
    assert student.get(f"/api/classes/{cid}/feedback/export").status_code == 403
