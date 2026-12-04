from pathlib import Path

import pytest
from sqlmodel import Session

from app.models.user import UserRole
from app.services.documents import (
    UploadedFile,
    class_chunks,
    delete_document,
    ensure_size,
    get_document_file,
    list_chunks,
    list_documents,
    sanitize_filename,
    upload_document,
)
from app.services.exceptions import InvalidInputError, NotFoundError, PermissionDeniedError
from tests.factories import make_class, make_user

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
    upload = UploadedFile(filename="../cours.md", data=COURSE.encode(), title="Cours")
    document = upload_document(db, teacher, classroom.id, upload, tmp_path)
    assert document.id is not None
    assert document.filename == "cours.md"
    assert (tmp_path / document.stored_name).read_text() == COURSE

    listed = list_documents(db, student, classroom.id)
    assert [(d.title, d.chunk_count > 0) for d in listed] == [("Cours", True)]
    chunks = list_chunks(db, student, document.id)
    assert chunks[0].citation == f"doc:{document.id}#0"
    assert len(class_chunks(db, classroom.id)) == len(chunks)
    stored = get_document_file(db, student, document.id, tmp_path)
    assert stored.media_type.startswith("text/markdown")

    delete_document(db, teacher, document.id, tmp_path)
    assert list(tmp_path.iterdir()) == []
    assert list_documents(db, teacher, classroom.id) == []


def test_only_the_class_teacher_can_upload_and_outsiders_see_nothing(
    db: Session, tmp_path: Path
) -> None:
    teacher, student, classroom = make_class(db)
    assert classroom.id is not None
    outsider = make_user(db, "o@x.ch", UserRole.STUDENT)
    upload = UploadedFile(filename="c.txt", data=b"texte")
    with pytest.raises(PermissionDeniedError):
        upload_document(db, student, classroom.id, upload, tmp_path)
    document = upload_document(db, teacher, classroom.id, upload, tmp_path)
    assert document.id is not None
    with pytest.raises(NotFoundError):
        list_documents(db, outsider, classroom.id)
    with pytest.raises(NotFoundError):
        get_document_file(db, outsider, document.id, tmp_path)


def test_rejected_upload_leaves_no_file(db: Session, tmp_path: Path) -> None:
    teacher, _, classroom = make_class(db)
    assert classroom.id is not None
    with pytest.raises(InvalidInputError):
        upload_document(db, teacher, classroom.id, UploadedFile("x.pdf", b"nope"), tmp_path)
    assert not tmp_path.exists() or list(tmp_path.iterdir()) == []
