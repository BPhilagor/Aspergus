"""Teacher document endpoints: upload, list, download, chunks and delete."""

from typing import Annotated, Final

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from starlette import status

from app.api.deps import AppSettings, CurrentTeacher, CurrentUser, DbSession
from app.schemas.document import ChunkOut, DocumentOut
from app.services import documents as document_service

router = APIRouter(tags=["documents"])

NOSNIFF_HEADERS: Final[dict[str, str]] = {"X-Content-Type-Options": "nosniff"}


@router.post("/sessions/{session_id}/documents", status_code=status.HTTP_201_CREATED)
def upload_document(
    session_id: int,
    *,
    file: Annotated[UploadFile, File()],
    db: DbSession,
    teacher: CurrentTeacher,
    settings: AppSettings,
    title: Annotated[str | None, Form()] = None,
) -> DocumentOut:
    """Upload a PDF, Markdown or text document to a session."""
    data = file.file.read(settings.max_upload_bytes + 1)
    document_service.ensure_size(data, settings.max_upload_bytes)
    upload = document_service.UploadedFile(filename=file.filename or "", data=data, title=title)
    document = document_service.upload_document(
        db, teacher, session_id, upload, settings.upload_dir
    )
    return document_service.to_document_out(db, document)


@router.get("/sessions/{session_id}/documents")
def list_documents(session_id: int, db: DbSession, user: CurrentUser) -> list[DocumentOut]:
    """List the course documents of a session."""
    return document_service.list_documents(db, user, session_id)


@router.get("/documents/{document_id}/file")
def download_document(
    document_id: int, db: DbSession, user: CurrentUser, settings: AppSettings
) -> FileResponse:
    """Serve the original file, inline, with a sanitized name."""
    stored = document_service.get_document_file(db, user, document_id, settings.upload_dir)
    return FileResponse(
        stored.path,
        media_type=stored.media_type,
        filename=stored.filename,
        content_disposition_type="inline",
        headers=NOSNIFF_HEADERS,
    )


@router.get("/documents/{document_id}/chunks")
def list_chunks(document_id: int, db: DbSession, user: CurrentUser) -> list[ChunkOut]:
    """List the citable chunks of a document."""
    return document_service.list_chunks(db, user, document_id)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int, db: DbSession, teacher: CurrentTeacher, settings: AppSettings
) -> None:
    """Delete a document and its file."""
    document_service.delete_document(db, teacher, document_id, settings.upload_dir)
