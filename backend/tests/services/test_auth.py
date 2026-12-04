from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session

from app.models.user import UserRole
from app.schemas.auth import RegisterRequest
from app.services.auth import (
    authenticate,
    create_session,
    register_user,
    resolve_session,
    revoke_session,
)
from app.services.exceptions import AuthenticationError, ConflictError

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


def make_request(email: str = "Teacher@School.ch") -> RegisterRequest:
    return RegisterRequest(
        email=email, password="password123", display_name="T", role=UserRole.TEACHER
    )


def test_register_user_normalizes_email_and_rejects_duplicates(db: Session) -> None:
    user = register_user(db, make_request())
    assert user.email == "teacher@school.ch"
    with pytest.raises(ConflictError):
        register_user(db, make_request("teacher@school.ch"))


def test_authenticate_rejects_wrong_password(db: Session) -> None:
    register_user(db, make_request())
    assert authenticate(db, "teacher@school.ch", "password123").id is not None
    with pytest.raises(AuthenticationError):
        authenticate(db, "teacher@school.ch", "wrong-password")


def test_session_expires_after_ttl(db: Session) -> None:
    user = register_user(db, make_request())
    token = create_session(db, user, timedelta(hours=1), clock=lambda: NOW)
    assert resolve_session(db, token, clock=lambda: NOW).id == user.id
    with pytest.raises(AuthenticationError):
        resolve_session(db, token, clock=lambda: NOW + timedelta(hours=2))


def test_revoked_session_is_rejected(db: Session) -> None:
    user = register_user(db, make_request())
    token = create_session(db, user, timedelta(hours=1))
    revoke_session(db, token)
    with pytest.raises(AuthenticationError):
        resolve_session(db, token)
