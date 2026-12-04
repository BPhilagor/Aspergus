"""Password hashing and session token helpers."""

import hashlib
import secrets
from typing import Final

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

SESSION_TOKEN_BYTES: Final[int] = 32

_password_hasher: Final[PasswordHasher] = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a password with argon2id.

    Args:
        password: Plain text password.

    Returns:
        The encoded argon2 hash, safe to store.
    """
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Check a plain text password against a stored argon2 hash.

    Args:
        password_hash: Encoded argon2 hash from the database.
        password: Plain text password to verify.

    Returns:
        True if the password matches, False otherwise.
    """
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    """Generate an unguessable session token for a cookie.

    Returns:
        A URL-safe random token.
    """
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    """Hash a session token so the raw value is never stored.

    Args:
        token: Raw token sent by the client.

    Returns:
        The hex SHA-256 digest of the token.
    """
    return hashlib.sha256(token.encode()).hexdigest()
