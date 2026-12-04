"""Shared fixtures: in-memory database and API client."""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["APP_ENV"] = "test"

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session

from app.core.database import build_engine, get_db_session, init_db
from app.main import create_app


@pytest.fixture
def engine() -> Iterator[Engine]:
    test_engine = build_engine("sqlite://", poolclass=StaticPool)
    init_db(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    app = create_app()

    def _override() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db_session] = _override
    yield TestClient(app)


def register(client: TestClient, email: str, role: str, name: str = "User") -> TestClient:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": "password123", "display_name": name, "role": role},
    )
    assert response.status_code == 201, response.text
    return client
