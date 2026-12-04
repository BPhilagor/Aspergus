import threading

from sqlalchemy import text
from sqlalchemy.pool import StaticPool

from app.core.database import build_engine


def test_in_memory_engine_is_usable_across_threads() -> None:
    engine = build_engine("sqlite://", poolclass=StaticPool)
    errors: list[Exception] = []

    def query() -> None:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as error:
            errors.append(error)

    thread = threading.Thread(target=query)
    thread.start()
    thread.join()
    assert not errors


def test_engine_enables_sqlite_foreign_keys() -> None:
    engine = build_engine("sqlite://", poolclass=StaticPool)
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
