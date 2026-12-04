"""Shared FastAPI dependencies: database session, settings, current user."""

import random
from typing import Annotated

from fastapi import Depends, Request
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.llm.client import LLMClient, get_llm_client
from app.models.user import User, UserRole
from app.services.auth import ensure_role, resolve_session

DbSession = Annotated[Session, Depends(get_db_session)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_current_user(request: Request, db: DbSession, settings: AppSettings) -> User:
    """Resolve the user from the session cookie.

    Args:
        request: Incoming request carrying the cookie.
        db: Database session.
        settings: Application settings (cookie name).

    Returns:
        The authenticated user.
    """
    return resolve_session(db, request.cookies.get(settings.session_cookie_name))


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_teacher(user: CurrentUser) -> User:
    """Require the current user to be a teacher (AUTH-05).

    Args:
        user: Authenticated user.

    Returns:
        The same user.
    """
    ensure_role(user, UserRole.TEACHER)
    return user


def get_current_student(user: CurrentUser) -> User:
    """Require the current user to be a student (AUTH-05).

    Args:
        user: Authenticated user.

    Returns:
        The same user.
    """
    ensure_role(user, UserRole.STUDENT)
    return user


CurrentTeacher = Annotated[User, Depends(get_current_teacher)]
CurrentStudent = Annotated[User, Depends(get_current_student)]


def get_rng() -> random.Random:
    """Provide a fresh random generator; tests override it with a seeded one.

    Returns:
        A random generator for exercise instantiation (not for security).
    """
    return random.Random()  # noqa: S311


Rng = Annotated[random.Random, Depends(get_rng)]


LLM = Annotated[LLMClient, Depends(get_llm_client)]
