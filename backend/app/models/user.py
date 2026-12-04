"""User accounts and authentication sessions."""

from datetime import datetime
from enum import StrEnum
from typing import Final

from sqlmodel import Field, SQLModel

from app.core.clock import utc_now

MAX_EMAIL_LENGTH: Final[int] = 254
MAX_DISPLAY_NAME_LENGTH: Final[int] = 80


class UserRole(StrEnum):
    """Role of a user. A user has exactly one role (D-03)."""

    TEACHER = "teacher"
    STUDENT = "student"


class Language(StrEnum):
    """Languages supported by the UI and the exercises."""

    FR = "fr"
    DE = "de"
    IT = "it"
    EN = "en"


class User(SQLModel, table=True):
    """A teacher or student account."""

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=MAX_EMAIL_LENGTH)
    password_hash: str
    display_name: str = Field(max_length=MAX_DISPLAY_NAME_LENGTH)
    role: UserRole
    language: Language = Language.FR
    created_at: datetime = Field(default_factory=utc_now)


class AuthSession(SQLModel, table=True):
    """A login session. Only the hash of the cookie token is stored."""

    id: int | None = Field(default=None, primary_key=True)
    token_hash: str = Field(index=True, unique=True)
    user_id: int = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    created_at: datetime = Field(default_factory=utc_now)
    expires_at: datetime
