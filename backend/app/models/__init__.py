"""SQLModel tables.

Importing this package registers every table on the shared metadata, which
`init_db` relies on to create the schema.
"""

from app.models.classroom import ClassMembership, Classroom
from app.models.user import AuthSession, Language, User, UserRole

__all__ = ["AuthSession", "ClassMembership", "Classroom", "Language", "User", "UserRole"]
