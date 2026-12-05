from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from tests.conftest import register
from tests.factories import mcq_raw
from tests.pdf_factory import make_pdf

MAX_BYTES = 2000


def make_session(client: TestClient) -> int:
    """Create a class and a session as the logged-in teacher; return the session id."""
    class_id = client.post("/api/classes", json={"name": "5A"}).json()["id"]
    session = client.post(
        f"/api/classes/{class_id}/sessions", json={"title": "S", "language": "fr"}
    ).json()
    client.post(f"/api/sessions/{session['id']}/exercises", json={"templates": [mcq_raw()]})
    return int(session["id"])


@pytest.fixture
def upload_client(client: TestClient, tmp_path: Path) -> TestClient:
    settings = Settings(upload_dir=tmp_path, max_upload_bytes=MAX_BYTES)
    client.app.dependency_overrides[get_settings] = lambda: settings  # type: ignore[attr-defined]
    return client


def test_upload_and_download_pdf(upload_client: TestClient) -> None:
    register(upload_client, "t@x.ch", "teacher")
    session_id = make_session(upload_client)
    response = upload_client.post(
        f"/api/sessions/{session_id}/documents",
        files={"file": ("cours.pdf", make_pdf("Fractions"), "application/pdf")},
        data={"title": "Cours fractions"},
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert (document["title"], document["kind"], document["chunk_count"]) == (
        "Cours fractions",
        "pdf",
        1,
    )
    download = upload_client.get(f"/api/documents/{document['id']}/file")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF-")
    assert download.headers["x-content-type-options"] == "nosniff"


def test_upload_rejects_oversized_and_wrong_type(upload_client: TestClient) -> None:
    register(upload_client, "t@x.ch", "teacher")
    url = f"/api/sessions/{make_session(upload_client)}/documents"
    too_big = upload_client.post(url, files={"file": ("a.txt", b"x" * (MAX_BYTES + 1))})
    assert too_big.status_code == 422
    exe = upload_client.post(url, files={"file": ("a.exe", b"MZ")})
    assert exe.status_code == 422
