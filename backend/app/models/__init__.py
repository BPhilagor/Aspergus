"""SQLModel tables.

Importing this package registers every table on the shared metadata, which
`init_db` relies on to create the schema.
"""

from app.models.classroom import ClassMembership, Classroom
from app.models.session import Attempt, Exercise, ExerciseOrigin, ExerciseSession
from app.models.user import AuthSession, Language, User, UserRole

__all__ = [
    "Attempt",
    "AuthSession",
    "ClassMembership",
    "Classroom",
    "Exercise",
    "ExerciseOrigin",
    "ExerciseSession",
    "Language",
    "User",
    "UserRole",
]
