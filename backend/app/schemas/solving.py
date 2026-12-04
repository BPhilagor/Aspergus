"""Request and response schemas for solving exercises (SOLVE)."""

from pydantic import BaseModel, Field

from app.models.session import MAX_ANSWER_LENGTH
from app.schemas.exercise import PublicExercise


class RoundScore(BaseModel):
    """Score of one finished or abandoned round of a session (SOLVE-07)."""

    number: int
    answered: int
    correct: int


class NextExerciseOut(BaseModel):
    """The next exercise of the current round, or `done` when every exercise is answered.

    `answered` and `correct` count the current round only; `previous_rounds` lists
    the scores of the earlier rounds, oldest first.
    """

    done: bool
    total: int
    answered: int
    correct: int
    previous_rounds: list[RoundScore] = Field(default_factory=list)
    attempt_id: int | None = None
    position: int | None = None
    hints_used: int = 0
    revealed_hints: list[str] = Field(default_factory=list)
    exercise: PublicExercise | None = None


class AnswerRequest(BaseModel):
    """A student's answer: a number for numeric exercises, an option id for MCQs."""

    answer: str = Field(min_length=1, max_length=MAX_ANSWER_LENGTH)


class AnswerResult(BaseModel):
    """Feedback after an answer, checked server-side (SOLVE-03)."""

    correct: bool
    expected: str
    explanation: str
    misconception: str | None = None


class HintOut(BaseModel):
    """A hint revealed on demand."""

    hint: str
    hints_used: int
    remaining: int
