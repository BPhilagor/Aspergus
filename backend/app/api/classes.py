"""Class endpoints: create, list, join and list students."""

from fastapi import APIRouter
from starlette import status

from app.api.deps import CurrentStudent, CurrentTeacher, CurrentUser, DbSession
from app.schemas.classroom import ClassCreateRequest, ClassOut, JoinClassRequest, StudentOut
from app.services import classes as class_service

router = APIRouter(prefix="/classes", tags=["classes"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_class(payload: ClassCreateRequest, db: DbSession, teacher: CurrentTeacher) -> ClassOut:
    """Create a class owned by the current teacher."""
    classroom = class_service.create_class(db, teacher, payload.name)
    return class_service.to_class_out(classroom, teacher)


@router.get("")
def list_classes(db: DbSession, user: CurrentUser) -> list[ClassOut]:
    """List the classes the current user owns or belongs to."""
    return [class_service.to_class_out(c, user) for c in class_service.list_classes(db, user)]


@router.post("/join")
def join_class(payload: JoinClassRequest, db: DbSession, student: CurrentStudent) -> ClassOut:
    """Join a class with its join code."""
    classroom = class_service.join_class(db, student, payload.join_code)
    return class_service.to_class_out(classroom, student)


@router.get("/{class_id}")
def get_class(class_id: int, db: DbSession, user: CurrentUser) -> ClassOut:
    """Return a class visible to the current user."""
    classroom = class_service.get_class_for_user(db, user, class_id)
    return class_service.to_class_out(classroom, user)


@router.get("/{class_id}/students")
def list_students(class_id: int, db: DbSession, teacher: CurrentTeacher) -> list[StudentOut]:
    """List the students of a class owned by the current teacher."""
    students = class_service.list_students(db, teacher, class_id)
    return [StudentOut.model_validate(s) for s in students]
