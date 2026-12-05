from fastapi.testclient import TestClient

from tests.conftest import register


def test_health_is_available_with_and_without_prefix(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/health").status_code == 200


def test_register_login_me_logout_flow(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    assert client.get("/api/me").json()["role"] == "teacher"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401

    response = client.post("/api/auth/login", json={"email": "t@x.ch", "password": "password123"})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert client.get("/api/me").status_code == 200


def test_login_with_wrong_password_returns_401(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    client.cookies.clear()
    response = client.post("/api/auth/login", json={"email": "t@x.ch", "password": "bad-pass"})
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_duplicate_registration_returns_409(client: TestClient) -> None:
    register(client, "t@x.ch", "teacher")
    response = client.post(
        "/api/auth/register",
        json={"email": "t@x.ch", "password": "password123", "display_name": "T", "role": "teacher"},
    )
    assert response.status_code == 409


def test_invalid_payload_returns_field_errors(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={"email": "nope", "password": "x"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["details"]


def test_the_preferred_language_is_stored(client: TestClient) -> None:
    register(client, "lang@x.ch", "student")
    updated = client.patch("/api/me", json={"language": "de"})
    assert updated.status_code == 200, updated.text
    assert updated.json()["language"] == "de"
    assert client.get("/api/me").json()["language"] == "de"
    assert client.patch("/api/me", json={"language": "xx"}).status_code == 422
    client.post("/api/auth/logout")
    assert client.patch("/api/me", json={"language": "fr"}).status_code == 401
