"""Domain exceptions raised by services.

They are mapped to HTTP responses in a single place: `app.api.errors`.
"""

from dataclasses import dataclass
from enum import StrEnum


class ErrorCode(StrEnum):
    """Stable, machine-readable error codes returned to clients."""

    NOT_AUTHENTICATED = "not_authenticated"
    INVALID_CREDENTIALS = "invalid_credentials"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    EMAIL_TAKEN = "email_taken"
    ALREADY_MEMBER = "already_member"
    INVALID_JOIN_CODE = "invalid_join_code"
    INVALID_TEMPLATE = "invalid_template"
    VALIDATION_ERROR = "validation_error"
    LLM_UNAVAILABLE = "llm_unavailable"
    LLM_INVALID_OUTPUT = "llm_invalid_output"
    NOTHING_TO_REVIEW = "nothing_to_review"
    NO_PRACTICE_EXERCISE = "no_practice_exercise"
    SKILL_NOT_REVIEWABLE = "skill_not_reviewable"


@dataclass(frozen=True)
class FieldIssue:
    """One field-level problem, for example in an exercise template (FMT-07).

    Attributes:
        loc: Path to the offending field, for example ``("options", 1, "text")``.
        message: Human-readable explanation.
    """

    loc: tuple[str | int, ...]
    message: str


class DomainError(Exception):
    """Base class of every business error.

    Attributes:
        code: Machine-readable error code.
        message: Human-readable explanation, in English.
        details: Optional field-level problems.
    """

    default_code: ErrorCode = ErrorCode.VALIDATION_ERROR

    def __init__(
        self,
        message: str,
        code: ErrorCode | None = None,
        details: tuple[FieldIssue, ...] = (),
    ) -> None:
        """Create the error.

        Args:
            message: Human-readable explanation.
            code: Specific error code; defaults to the class's `default_code`.
            details: Optional field-level problems.
        """
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = details


class AuthenticationError(DomainError):
    """The caller is not authenticated or gave wrong credentials."""

    default_code = ErrorCode.NOT_AUTHENTICATED


class PermissionDeniedError(DomainError):
    """The caller is authenticated but not allowed to do this."""

    default_code = ErrorCode.FORBIDDEN


class NotFoundError(DomainError):
    """The requested resource does not exist or is not visible to the caller."""

    default_code = ErrorCode.NOT_FOUND


class ConflictError(DomainError):
    """The request conflicts with the current state (duplicate, already done)."""

    default_code = ErrorCode.VALIDATION_ERROR


class InvalidInputError(DomainError):
    """The input is syntactically valid but semantically wrong."""

    default_code = ErrorCode.VALIDATION_ERROR


class ExternalServiceError(DomainError):
    """The language model could not be reached or returned unusable output (NFR-06)."""

    default_code = ErrorCode.LLM_UNAVAILABLE
