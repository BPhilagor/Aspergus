"""Database engine and session management."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any, Final

from sqlalchemy import Engine, event
from sqlmodel import Session, SQLModel, create_engine

import app.models  # noqa: F401  # Registers every table on the metadata.
from app.core.config import get_settings

SQLITE_SCHEME: Final[str] = "sqlite:"
SQLITE_FILE_PREFIX: Final[str] = "sqlite:///"
SQLITE_MEMORY_PATH: Final[str] = ":memory:"


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _record: Any) -> None:  # noqa: ANN401
    """Turn on foreign key enforcement for every new SQLite connection.

    Args:
        dbapi_connection: Raw DB-API connection created by SQLAlchemy.
        _record: Connection pool record, unused.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _ensure_sqlite_directory(url: str) -> None:
    """Create the parent directory of a file-based SQLite database.

    Args:
        url: SQLAlchemy database URL.
    """
    if not url.startswith(SQLITE_FILE_PREFIX):
        return
    path = url.removeprefix(SQLITE_FILE_PREFIX)
    if path and path != SQLITE_MEMORY_PATH:
        Path(path).parent.mkdir(parents=True, exist_ok=True)


def build_engine(url: str, **kwargs: Any) -> Engine:  # noqa: ANN401
    """Create a SQLAlchemy engine configured for this application.

    Args:
        url: SQLAlchemy database URL.
        **kwargs: Extra arguments forwarded to `create_engine` (tests use them
            to select a static pool for in-memory databases).

    Returns:
        A configured engine.
    """
    _ensure_sqlite_directory(url)
    is_sqlite = url.startswith(SQLITE_SCHEME)
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(url, connect_args=connect_args, **kwargs)
    if is_sqlite:
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


engine: Engine = build_engine(get_settings().database_url)


def init_db(target: Engine) -> None:
    """Create every table that does not exist yet.

    Args:
        target: Engine to create the schema on.
    """
    SQLModel.metadata.create_all(target)


def get_db_session() -> Iterator[Session]:
    """Yield a database session bound to the application engine.

    Yields:
        A session closed automatically at the end of the request.
    """
    with Session(engine) as session:
        yield session
