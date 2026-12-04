"""Feedback endpoints: rate AI outputs, review tutor replies, export the dataset."""

from typing import Final

from fastapi import APIRouter
from fastapi.responses import Response

from app.api.deps import CurrentTeacher, DbSession
from app.schemas.feedback import FeedbackOut, FeedbackRequest, TutorReplyReview
from app.services import feedback as feedback_service

router = APIRouter(tags=["feedback"])

JSONL_MEDIA_TYPE: Final[str] = "application/x-ndjson"


@router.put("/feedback")
def save_feedback(payload: FeedbackRequest, db: DbSession, teacher: CurrentTeacher) -> FeedbackOut:
    """Rate a generated exercise or a tutor reply; replaces a previous rating."""
    return feedback_service.save_feedback(db, teacher, payload)


@router.get("/classes/{class_id}/feedback")
def list_feedback(class_id: int, db: DbSession, teacher: CurrentTeacher) -> list[FeedbackOut]:
    """List the teacher's ratings in a class."""
    return feedback_service.list_feedback(db, teacher, class_id)


@router.get("/classes/{class_id}/tutor-replies")
def list_tutor_replies(
    class_id: int, db: DbSession, teacher: CurrentTeacher
) -> list[TutorReplyReview]:
    """List the latest tutor replies of the class, for review."""
    return feedback_service.list_tutor_replies(db, teacher, class_id)


@router.get("/classes/{class_id}/feedback/export")
def export_feedback(class_id: int, db: DbSession, teacher: CurrentTeacher) -> Response:
    """Download the class ratings as an anonymized JSONL dataset."""
    content = feedback_service.export_dataset(db, teacher, class_id)
    filename = f"feedback-class-{class_id}.jsonl"
    return Response(
        content,
        media_type=JSONL_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
