"""Authentication endpoints: register, login, logout and current user."""

from datetime import timedelta
from typing import Final

from fastapi import APIRouter, Request, Response
from starlette import status

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.core.config import Settings
from app.schemas.auth import LoginRequest, RegisterRequest, UserOut, UserUpdateRequest
from app.services import auth as auth_service

router = APIRouter(tags=["auth"])

SECONDS_PER_HOUR: Final[int] = 3600


def _set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    """Attach the session cookie with secure attributes (AUTH-03).

    Args:
        response: Outgoing response.
        settings: Application settings.
        token: Raw session token.
    """
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_hours * SECONDS_PER_HOUR,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
    )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest, response: Response, db: DbSession, settings: AppSettings
) -> UserOut:
    """Create an account and log it in immediately."""
    user = auth_service.register_user(db, payload)
    token = auth_service.create_session(db, user, timedelta(hours=settings.session_ttl_hours))
    _set_session_cookie(response, settings, token)
    return UserOut.model_validate(user)


@router.post("/auth/login")
def login(
    payload: LoginRequest, response: Response, db: DbSession, settings: AppSettings
) -> UserOut:
    """Check credentials and open a session."""
    user = auth_service.authenticate(db, payload.email, payload.password)
    token = auth_service.create_session(db, user, timedelta(hours=settings.session_ttl_hours))
    _set_session_cookie(response, settings, token)
    return UserOut.model_validate(user)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession, settings: AppSettings) -> None:
    """Invalidate the current session and clear the cookie."""
    auth_service.revoke_session(db, request.cookies.get(settings.session_cookie_name))
    response.delete_cookie(settings.session_cookie_name)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    """Return the authenticated user."""
    return UserOut.model_validate(user)


@router.patch("/me")
def update_me(payload: UserUpdateRequest, db: DbSession, user: CurrentUser) -> UserOut:
    """Change the authenticated user's preferred language."""
    return UserOut.model_validate(auth_service.update_language(db, user, payload.language))
