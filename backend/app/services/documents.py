"""Teacher documents: upload, storage, listing and download (DOC-01..04)."""

import logging
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from sqlmodel import Session, col, func, select

from app.models.document import MAX_DOCUMENT_TITLE_LENGTH, Document, DocumentChunk, DocumentKind
from app.models.user import User
from app.schemas.document import ChunkOut, DocumentOut
from app.services.exceptions import InvalidInputError, NotFoundError
from app.services.sessions import course_session_id, get_owned_session, get_visible_session
from app.services.text_chunks import chunk_text, detect_kind, extract_text

logger = logging.getLogger(__name__)

UNSAFE_FILENAME_CHARS: Final[re.Pattern[str]] = re.compile(r"[^\w.\- ]+")
MEDIA_TYPES: Final[dict[DocumentKind, str]] = {
    DocumentKind.PDF: "application/pdf",
    DocumentKind.MARKDOWN: "text/markdown; charset=utf-8",
    DocumentKind.TEXT: "text/plain; charset=utf-8",
}


@dataclass(frozen=True)
class StoredFile:
    """Where a document lives on disk and how to serve it."""

    path: Path
    filename: str
    media_type: str


def citation_for(document_id: int, index: int) -> str:
    """Return the citation label of a chunk, used by the tutor (TUT-03).

    Args:
        document_id: Document identifier.
        index: Chunk index in the document.

    Returns:
        A label such as ``doc:3#2``.
    """
    return f"doc:{document_id}#{index}"


def sanitize_filename(filename: str) -> str:
    """Keep a display-safe base name of an uploaded file (never used as a path).

    Args:
        filename: Untrusted file name from the client.

    Returns:
        The cleaned base name, truncated.
    """
    base = filename.replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = UNSAFE_FILENAME_CHARS.sub("_", base).strip(" .")
    return cleaned[:MAX_DOCUMENT_TITLE_LENGTH] or "document"


@dataclass(frozen=True)
class UploadedFile:
    """A file received from a teacher, before validation."""

    filename: str
    data: bytes
    title: str | None = None


def upload_document(
    db: Session, teacher: User, session_id: int, upload: UploadedFile, upload_dir: Path
) -> Document:
    """Validate, store and index a document in one step (DOC-01..03).

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        session_id: Target session.
        upload: File name (untrusted), content (already size-limited) and optional title.
        upload_dir: Directory of the persistent upload volume.

    Returns:
        The persisted document.

    Raises:
        InvalidInputError: If the file type is not accepted or has no text.
    """
    get_owned_session(db, teacher, session_id)
    safe_name = sanitize_filename(upload.filename)
    kind = detect_kind(safe_name, upload.data)
    chunks = chunk_text(extract_text(kind, upload.data))
    title = (upload.title or "").strip()[:MAX_DOCUMENT_TITLE_LENGTH] or safe_name
    document = Document(
        session_id=session_id,
        title=title,
        filename=safe_name,
        stored_name=f"{uuid.uuid4().hex}.{kind}",
        kind=kind,
        size_bytes=len(upload.data),
    )
    path = upload_dir / document.stored_name
    upload_dir.mkdir(parents=True, exist_ok=True)
    path.write_bytes(upload.data)
    try:
        _save_document(db, document, chunks)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    logger.info(
        "Uploaded document id=%s session_id=%s chunks=%d", document.id, session_id, len(chunks)
    )
    return document


def _save_document(db: Session, document: Document, chunks: list[str]) -> None:
    """Insert a document and its chunks in one transaction.

    Args:
        db: Database session.
        document: Document to insert.
        chunks: Chunk texts in order.
    """
    db.add(document)
    db.flush()
    if document.id is None:
        raise RuntimeError("Document id not assigned")
    document_id = document.id
    db.add_all(
        DocumentChunk(document_id=document_id, index=i, text=t) for i, t in enumerate(chunks)
    )
    db.commit()
    db.refresh(document)


def list_documents(db: Session, user: User, session_id: int) -> list[DocumentOut]:
    """List the documents of a session visible to the user (DOC-04).

    Args:
        db: Database session.
        user: Current user; must be able to see the session.
        session_id: Session identifier.

    Returns:
        The documents with their chunk counts, oldest first.
    """
    get_visible_session(db, user, session_id)
    counts = select(DocumentChunk.document_id, func.count()).group_by(
        col(DocumentChunk.document_id)
    )
    count_by_document: dict[int, int] = dict(db.exec(counts).all())
    documents = db.exec(
        select(Document).where(Document.session_id == session_id).order_by(col(Document.id))
    ).all()
    return [
        DocumentOut.model_validate(d).model_copy(
            update={"chunk_count": count_by_document.get(d.id or 0, 0)}
        )
        for d in documents
    ]


def to_document_out(db: Session, document: Document) -> DocumentOut:
    """Build the public view of one document with its chunk count.

    Args:
        db: Database session.
        document: Persisted document.

    Returns:
        The response schema.
    """
    statement = (
        select(func.count())
        .select_from(DocumentChunk)
        .where(DocumentChunk.document_id == document.id)
    )
    return DocumentOut.model_validate(document).model_copy(
        update={"chunk_count": db.exec(statement).one()}
    )


def get_visible_document(db: Session, user: User, document_id: int) -> Document:
    """Return a document if the user can see its session.

    Args:
        db: Database session.
        user: Current user.
        document_id: Requested document.

    Returns:
        The document.

    Raises:
        NotFoundError: If it does not exist or is not visible.
    """
    document = db.get(Document, document_id)
    if document is None:
        raise NotFoundError("Document not found")
    get_visible_session(db, user, document.session_id)
    return document


def get_document_file(db: Session, user: User, document_id: int, upload_dir: Path) -> StoredFile:
    """Locate a document file for download.

    Args:
        db: Database session.
        user: Current user.
        document_id: Requested document.
        upload_dir: Upload directory.

    Returns:
        Path, display name and media type.

    Raises:
        NotFoundError: If the document or its file is missing.
    """
    document = get_visible_document(db, user, document_id)
    path = upload_dir / document.stored_name
    if not path.is_file():
        raise NotFoundError("Document file is missing")
    return StoredFile(path=path, filename=document.filename, media_type=MEDIA_TYPES[document.kind])


def list_chunks(db: Session, user: User, document_id: int) -> list[ChunkOut]:
    """List the chunks of a document, with their citation labels (DOC-05).

    Args:
        db: Database session.
        user: Current user.
        document_id: Document identifier.

    Returns:
        The chunks in order.
    """
    get_visible_document(db, user, document_id)
    chunks = db.exec(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(col(DocumentChunk.index))
    ).all()
    return [
        ChunkOut.model_validate(c).model_copy(
            update={"citation": citation_for(c.document_id, c.index)}
        )
        for c in chunks
    ]


def session_chunks(db: Session, session_id: int) -> list[DocumentChunk]:
    """Return every chunk of the course documents of a session, for retrieval.

    Args:
        db: Database session.
        session_id: Session identifier (authorization is the caller's job); a
            review session uses the documents of its source session.

    Returns:
        The chunks.
    """
    statement = (
        select(DocumentChunk)
        .join(Document, col(Document.id) == col(DocumentChunk.document_id))
        .where(Document.session_id == course_session_id(db, session_id))
        .order_by(col(DocumentChunk.document_id), col(DocumentChunk.index))
    )
    return list(db.exec(statement).all())


def delete_document(db: Session, teacher: User, document_id: int, upload_dir: Path) -> None:
    """Delete a document, its chunks and its file.

    Args:
        db: Database session.
        teacher: Current user; must own the session.
        document_id: Document to delete.
        upload_dir: Upload directory.
    """
    document = get_visible_document(db, teacher, document_id)
    get_owned_session(db, teacher, document.session_id)
    db.delete(document)
    db.commit()
    (upload_dir / document.stored_name).unlink(missing_ok=True)


def ensure_size(data: bytes, max_bytes: int) -> None:
    """Reject uploads above the configured size (DOC-02).

    Args:
        data: Content read with at most ``max_bytes + 1`` bytes.
        max_bytes: Size limit.

    Raises:
        InvalidInputError: If the content is too large or empty.
    """
    if len(data) > max_bytes:
        raise InvalidInputError(f"The file exceeds the {max_bytes} bytes limit")
    if not data:
        raise InvalidInputError("The file is empty")
