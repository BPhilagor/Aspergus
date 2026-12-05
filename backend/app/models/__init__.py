"""SQLModel tables.

Importing this package registers every table on the shared metadata, which
`init_db` relies on to create the schema.
"""

from app.models.assistant import AssistantConversation, AssistantMessage, AssistantRole
from app.models.classroom import ClassMembership, Classroom
from app.models.document import Document, DocumentChunk, DocumentKind
from app.models.feedback import Feedback, FeedbackKind, Rating
from app.models.generation import GeneratedTemplate, GenerationRun
from app.models.remediation import Remediation
from app.models.session import (
    Attempt,
    Exercise,
    ExerciseOrigin,
    ExerciseSession,
    SessionRound,
    SessionSkill,
)
from app.models.translation import Translation, TranslationKind
from app.models.user import AuthSession, Language, User, UserRole

__all__ = [
    "AssistantConversation",
    "AssistantMessage",
    "AssistantRole",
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
    "Feedback",
    "FeedbackKind",
    "GeneratedTemplate",
    "GenerationRun",
    "Language",
    "Rating",
    "Remediation",
    "SessionRound",
    "SessionSkill",
    "Translation",
    "TranslationKind",
    "User",
    "UserRole",
]
