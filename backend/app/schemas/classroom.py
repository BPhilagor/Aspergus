"""Request and response schemas for classes."""

from pydantic import BaseModel, ConfigDict, Field

from app.models.classroom import JOIN_CODE_LENGTH, MAX_CLASS_NAME_LENGTH


class ClassCreateRequest(BaseModel):
    """Payload to create a class."""

    name: str = Field(min_length=1, max_length=MAX_CLASS_NAME_LENGTH)


class JoinClassRequest(BaseModel):
    """Payload to join a class with its code."""

    join_code: str = Field(min_length=JOIN_CODE_LENGTH, max_length=JOIN_CODE_LENGTH)


class ClassOut(BaseModel):
    """Public view of a class. The join code is only filled for its teacher."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    teacher_id: int
    join_code: str | None = None


class StudentOut(BaseModel):
    """A student as listed to the teacher of a class."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str
