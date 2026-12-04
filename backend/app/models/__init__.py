"""SQLModel tables.

Importing this package registers every table on the shared metadata, which
`init_db` relies on to create the schema.
"""

from app.models.classroom import ClassMembership, Classroom
from app.models.document import Document, DocumentChunk, DocumentKind
from app.models.generation import GenerationRun
from app.models.remediation import Remediation
from app.models.session import Attempt, Exercise, ExerciseOrigin, ExerciseSession
from app.models.tutor import TutorMessage
from app.models.user import AuthSession, Language, User, UserRole

__all__ = [
    "Attempt",
    "AuthSession",
    "ClassMembership",
    "Classroom",
    "Document",
    "DocumentChunk",
    "DocumentKind",
    "Exercise",
    "ExerciseOrigin",
    "ExerciseSession",
    "GenerationRun",
    "Language",
    "Remediation",
    "TutorMessage",
    "User",
    "UserRole",
]
