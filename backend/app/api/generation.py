"""Exercise generator endpoint (GEN-01..05)."""

from collections.abc import Callable

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from starlette import status

from app.api.deps import LLM, AppSettings, CurrentTeacher, DbSession
from app.api.sse import SSE_MEDIA_TYPE, StreamEvent, run_with_progress, sse_response
from app.schemas.generation import GenerationOut, GenerationProgress, GenerationRequest
from app.services import generator as generator_service
from app.services.sessions import get_owned_session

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


@router.post(
    "/sessions/{session_id}/generate/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {SSE_MEDIA_TYPE: {}}}},
)
def stream_generation(
    session_id: int,
    payload: GenerationRequest,
    db: DbSession,
    teacher: CurrentTeacher,
    settings: AppSettings,
    llm: LLM,
) -> StreamingResponse:
    """Generate exercises, streaming ``progress`` events, then ``done`` with the result."""
    get_owned_session(db, teacher, session_id)

    def task(report: Callable[[GenerationProgress], None]) -> GenerationOut:
        return generator_service.generate_exercises(
            db,
            llm,
            settings,
            teacher=teacher,
            session_id=session_id,
            request=payload,
            progress=report,
        )

    return sse_response(run_with_progress(task), final=GenerationOut, partial=StreamEvent.PROGRESS)
