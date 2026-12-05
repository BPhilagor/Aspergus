"""Request and response schemas for authentication."""

from typing import Final

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import MAX_DISPLAY_NAME_LENGTH, Language, UserRole

MIN_PASSWORD_LENGTH: Final[int] = 8
MAX_PASSWORD_LENGTH: Final[int] = 128


class RegisterRequest(BaseModel):
    """Payload to create an account."""

    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)
    display_name: str = Field(min_length=1, max_length=MAX_DISPLAY_NAME_LENGTH)
    role: UserRole
    language: Language = Language.FR


class LoginRequest(BaseModel):
    """Payload to log in."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class UserUpdateRequest(BaseModel):
    """Payload to change the user's own settings."""

    language: Language
    """Preferred language: the UI, the model replies and the translated courses follow it."""


class UserOut(BaseModel):
    """Public view of a user account."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str
    role: UserRole
    language: Language
