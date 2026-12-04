from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from tests.conftest import register
from tests.pdf_factory import make_pdf

MAX_BYTES = 2000


@pytest.fixture
def upload_client(client: TestClient, tmp_path: Path) -> TestClient:
    settings = Settings(upload_dir=tmp_path, max_upload_bytes=MAX_BYTES)
    client.app.dependency_overrides[get_settings] = lambda: settings  # type: ignore[attr-defined]
    return client


def test_upload_and_download_pdf(upload_client: TestClient) -> None:
    register(upload_client, "t@x.ch", "teacher")
    class_id = upload_client.post("/api/classes", json={"name": "5A"}).json()["id"]
    response = upload_client.post(
        f"/api/classes/{class_id}/documents",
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
    class_id = upload_client.post("/api/classes", json={"name": "5A"}).json()["id"]
    url = f"/api/classes/{class_id}/documents"
    too_big = upload_client.post(url, files={"file": ("a.txt", b"x" * (MAX_BYTES + 1))})
    assert too_big.status_code == 422
    exe = upload_client.post(url, files={"file": ("a.exe", b"MZ")})
    assert exe.status_code == 422
