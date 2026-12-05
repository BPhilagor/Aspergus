"""Account registration, login and session management (AUTH-01..05)."""

import logging
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from app.core.clock import Clock, utc_now
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.models.user import AuthSession, Language, User, UserRole
from app.schemas.auth import RegisterRequest
from app.services.exceptions import (
    AuthenticationError,
    ConflictError,
    ErrorCode,
    PermissionDeniedError,
)

logger = logging.getLogger(__name__)


def _normalize_email(email: str) -> str:
    """Normalize an email so lookups are case-insensitive.

    Args:
        email: Email as typed by the user.

    Returns:
        The trimmed, lower-cased email.
    """
    return email.strip().lower()


def _as_utc(moment: datetime) -> datetime:
    """Attach UTC to a naive datetime read back from SQLite.

    Args:
        moment: A naive (assumed UTC) or aware datetime.

    Returns:
        A timezone-aware datetime in UTC.
    """
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment


def register_user(db: Session, request: RegisterRequest) -> User:
    """Create a new account with an argon2-hashed password.

    Args:
        db: Database session.
        request: Validated registration payload.

    Returns:
        The persisted user.

    Raises:
        ConflictError: If the email is already registered.
    """
    email = _normalize_email(request.email)
    if db.exec(select(User).where(User.email == email)).first() is not None:
        raise ConflictError("Email already registered", ErrorCode.EMAIL_TAKEN)
    user = User(
        email=email,
        password_hash=hash_password(request.password),
        display_name=request.display_name.strip(),
        role=request.role,
        language=request.language,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Registered user id=%s role=%s", user.id, user.role)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    """Check credentials and return the matching user.

    Args:
        db: Database session.
        email: Email of the account.
        password: Plain text password.

    Returns:
        The authenticated user.

    Raises:
        AuthenticationError: If the email is unknown or the password is wrong.
    """
    user = db.exec(select(User).where(User.email == _normalize_email(email))).first()
    if user is None or not verify_password(user.password_hash, password):
        raise AuthenticationError("Invalid email or password", ErrorCode.INVALID_CREDENTIALS)
    return user


def create_session(db: Session, user: User, ttl: timedelta, clock: Clock = utc_now) -> str:
    """Open a login session for a user.

    Args:
        db: Database session.
        user: Authenticated user.
        ttl: Lifetime of the session.
        clock: Time source, injected for tests.

    Returns:
        The raw session token to put in the cookie. Only its hash is stored.
    """
    if user.id is None:
        raise ValueError("Cannot open a session for an unsaved user")
    token = generate_session_token()
    db.add(
        AuthSession(
            token_hash=hash_session_token(token),
            user_id=user.id,
            created_at=clock(),
            expires_at=clock() + ttl,
        )
    )
    db.commit()
    return token


def resolve_session(db: Session, token: str | None, clock: Clock = utc_now) -> User:
    """Return the user owning a valid, non-expired session token.

    Args:
        db: Database session.
        token: Raw token from the cookie, if any.
        clock: Time source, injected for tests.

    Returns:
        The user of the session.

    Raises:
        AuthenticationError: If the token is missing, unknown or expired.
    """
    if not token:
        raise AuthenticationError("Not authenticated")
    session = db.exec(
        select(AuthSession).where(AuthSession.token_hash == hash_session_token(token))
    ).first()
    if session is None or _as_utc(session.expires_at) <= clock():
        raise AuthenticationError("Session expired or invalid")
    user = db.get(User, session.user_id)
    if user is None:
        raise AuthenticationError("Session expired or invalid")
    return user


def revoke_session(db: Session, token: str | None) -> None:
    """Delete a session so its token can no longer be used.

    Args:
        db: Database session.
        token: Raw token from the cookie. Unknown or missing tokens are ignored.
    """
    if not token:
        return
    session = db.exec(
        select(AuthSession).where(AuthSession.token_hash == hash_session_token(token))
    ).first()
    if session is not None:
        db.delete(session)
        db.commit()


def update_language(db: Session, user: User, language: Language) -> User:
    """Store the user's preferred language.

    The UI, the assistant replies and the translated courses (D-66) follow it,
    so it must survive a reload.

    Args:
        db: Database session.
        user: Current user.
        language: New preferred language.

    Returns:
        The updated user.
    """
    user.language = language
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def ensure_role(user: User, role: UserRole) -> None:
    """Check that a user has the required role.

    Args:
        user: Current user.
        role: Required role.

    Raises:
        PermissionDeniedError: If the user has another role.
    """
    if user.role != role:
        raise PermissionDeniedError(f"This action requires the {role} role")
