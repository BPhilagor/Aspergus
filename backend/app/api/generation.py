"""Exercise generator endpoint (GEN-01..05)."""

from fastapi import APIRouter
from starlette import status

from app.api.deps import LLM, AppSettings, CurrentTeacher, DbSession
from app.schemas.generation import GenerationOut, GenerationRequest
from app.services import generator as generator_service

router = APIRouter(tags=["generation"])


@router.post("/sessions/{session_id}/generate", status_code=status.HTTP_201_CREATED)
def generate_exercises(
    session_id: int,
    payload: GenerationRequest,
    db: DbSession,
    teacher: CurrentTeacher,
    settings: AppSettings,
    llm: LLM,
) -> GenerationOut:
    """Generate exercises with the model; they wait for the teacher's approval."""
    return generator_service.generate_exercises(
        db, llm, settings, teacher=teacher, session_id=session_id, request=payload
    )
