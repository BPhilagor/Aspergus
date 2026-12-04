"""Remediation endpoints: a student's reviews of their weak skills (REM-01..03)."""

from fastapi import APIRouter
from starlette import status

from app.api.deps import LLM, AppSettings, CurrentStudent, DbSession
from app.schemas.remediation import RemediationOut
from app.services import remediation as remediation_service

router = APIRouter(tags=["remediation"])


@router.post("/classes/{class_id}/remediation", status_code=status.HTTP_201_CREATED)
def start_remediation(
    class_id: int, db: DbSession, student: CurrentStudent, settings: AppSettings, llm: LLM
) -> RemediationOut:
    """Create a review of the student's weakest skills: reminder and practice session."""
    return remediation_service.start_remediation(
        db, llm, settings, student=student, class_id=class_id
    )


@router.get("/classes/{class_id}/remediations")
def list_remediations(
    class_id: int, db: DbSession, student: CurrentStudent
) -> list[RemediationOut]:
    """List the student's reviews in a class, newest first."""
    return remediation_service.list_remediations(db, student, class_id)


@router.get("/remediations/{remediation_id}")
def get_remediation(remediation_id: int, db: DbSession, student: CurrentStudent) -> RemediationOut:
    """Return one of the student's reviews."""
    return remediation_service.get_remediation(db, student, remediation_id)
