"""Remediation endpoints: a student's reviews of their weak skills (REM-01..03)."""

from fastapi import APIRouter
from starlette import status

from app.api.deps import LLM, AppSettings, CurrentStudent, DbSession
from app.schemas.remediation import RemediationOut, RemediationRequest
from app.services import remediation as remediation_service

router = APIRouter(tags=["remediation"])


@router.post("/sessions/{session_id}/remediation", status_code=status.HTTP_201_CREATED)
def start_remediation(
    session_id: int,
    request: RemediationRequest,
    db: DbSession,
    student: CurrentStudent,
    settings: AppSettings,
    llm: LLM,
) -> RemediationOut:
    """Create a review of skills chosen in a session: reminder and practice session."""
    return remediation_service.start_remediation(
        db, llm, settings, student=student, session_id=session_id, request=request
    )


@router.get("/sessions/{session_id}/remediations")
def list_remediations(
    session_id: int, db: DbSession, student: CurrentStudent
) -> list[RemediationOut]:
    """List the student's reviews started from a session, newest first."""
    return remediation_service.list_remediations(db, student, session_id)


@router.get("/remediations/{remediation_id}")
def get_remediation(remediation_id: int, db: DbSession, student: CurrentStudent) -> RemediationOut:
    """Return one of the student's reviews."""
    return remediation_service.get_remediation(db, student, remediation_id)
