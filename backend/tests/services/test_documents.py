from pathlib import Path

import pytest
from sqlmodel import Session

from app.models.user import UserRole
from app.schemas.session import SessionUpdateRequest
from app.services.documents import (
    UploadedFile,
    delete_document,
    ensure_size,
    get_document_file,
    list_chunks,
    list_documents,
    sanitize_filename,
    session_chunks,
    upload_document,
)
from app.services.exceptions import InvalidInputError, NotFoundError, PermissionDeniedError
from app.services.sessions import update_session
from tests.factories import make_class, make_published_session, make_user, mcq_raw

COURSE = "# Fractions\n\nUne fraction a un numérateur et un dénominateur.\n\nPour additionner..."


def test_sanitize_filename_drops_paths_and_odd_characters() -> None:
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("C:\\cours\\fractions<script>.md") == "fractions_script_.md"
    assert sanitize_filename("...") == "document"


def test_ensure_size_rejects_empty_and_oversized() -> None:
    ensure_size(b"ok", 2)
    with pytest.raises(InvalidInputError):
        ensure_size(b"abc", 2)
    with pytest.raises(InvalidInputError):
        ensure_size(b"", 2)


def test_upload_list_chunks_download_and_delete(db: Session, tmp_path: Path) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [mcq_raw()])
    upload = UploadedFile(filename="../cours.md", data=COURSE.encode(), title="Cours")
    document = upload_document(db, teacher, session_id, upload, tmp_path)
    assert document.id is not None
    assert document.filename == "cours.md"
    assert (tmp_path / document.stored_name).read_text() == COURSE

    listed = list_documents(db, student, session_id)
    assert [(d.title, d.chunk_count > 0) for d in listed] == [("Cours", True)]
    chunks = list_chunks(db, student, document.id)
    assert chunks[0].citation == f"doc:{document.id}#0"
    assert len(session_chunks(db, session_id)) == len(chunks)
    stored = get_document_file(db, student, document.id, tmp_path)
    assert stored.media_type.startswith("text/markdown")

    delete_document(db, teacher, document.id, tmp_path)
    assert list(tmp_path.iterdir()) == []
    assert list_documents(db, teacher, session_id) == []


def test_only_the_class_teacher_can_upload_and_outsiders_see_nothing(
    db: Session, tmp_path: Path
) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [mcq_raw()])
    outsider = make_user(db, "o@x.ch", UserRole.STUDENT)
    upload = UploadedFile(filename="c.txt", data=b"texte")
    with pytest.raises(PermissionDeniedError):
        upload_document(db, student, session_id, upload, tmp_path)
    document = upload_document(db, teacher, session_id, upload, tmp_path)
    assert document.id is not None
    with pytest.raises(NotFoundError):
        list_documents(db, outsider, session_id)
    with pytest.raises(NotFoundError):
        get_document_file(db, outsider, document.id, tmp_path)


def test_rejected_upload_leaves_no_file(db: Session, tmp_path: Path) -> None:
    teacher, _, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [mcq_raw()])
    with pytest.raises(InvalidInputError):
        upload_document(db, teacher, session_id, UploadedFile("x.pdf", b"nope"), tmp_path)
    assert not tmp_path.exists() or list(tmp_path.iterdir()) == []


def test_students_do_not_see_documents_of_an_unpublished_session(
    db: Session, tmp_path: Path
) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    session_id = make_published_session(db, teacher, classroom.id, [mcq_raw()])
    upload_document(db, teacher, session_id, UploadedFile("c.txt", b"texte"), tmp_path)
    other = make_published_session(db, teacher, classroom.id, [mcq_raw()], title="Other")
    assert list_documents(db, student, other) == []
    update_session(db, teacher, session_id, SessionUpdateRequest(published=False))
    with pytest.raises(NotFoundError):
        list_documents(db, student, session_id)
