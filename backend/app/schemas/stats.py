"""Response schemas of the statistics endpoints (STAT-01, STAT-02, STAT-04)."""

from enum import StrEnum

from pydantic import BaseModel, Field


class MasteryLevel(StrEnum):
    """Coarse mastery bands, used for colors and remediation (REM-01)."""

    WEAK = "weak"
    DEVELOPING = "developing"
    MASTERED = "mastered"


class SkillStat(BaseModel):
    """Results of one student, or of the class, on one skill."""

    skill: str
    attempts: int
    correct: int
    success_rate: float
    mastery: float
    level: MasteryLevel
    history: list[float] = Field(default_factory=list)
    """Scores (0 to 1) of the student's most recent attempts, oldest first; empty for the class."""


class StudentStats(BaseModel):
    """Per-skill results of one student (a heatmap row, or the student's own view)."""

    student_id: int
    display_name: str
    answered: int
    skills: list[SkillStat]


class MisconceptionStat(BaseModel):
    """A misconception tag carried by wrong MCQ answers (STAT-02)."""

    misconception: str
    skill: str
    count: int
    students: int


class WrongAnswerStat(BaseModel):
    """A wrong answer given several times to the same exercise (STAT-02)."""

    exercise_id: int
    skill: str
    prompt: str
    answer: str
    count: int


class ClassStats(BaseModel):
    """Dashboard data of a class (STAT-01, STAT-02, UI-02)."""

    class_id: int
    session_id: int | None = None
    """Session the numbers come from; `None` when every session is included."""
    answered: int
    skills: list[SkillStat]
    students: list[StudentStats]
    weak_skills: list[str]
    misconceptions: list[MisconceptionStat]
    wrong_answers: list[WrongAnswerStat]


class MyStatsOut(StudentStats):
    """The student's own results, with the session they are scoped to (STAT-04)."""

    session_id: int | None = None
    """Session the numbers come from; `None` when nothing was answered yet."""
