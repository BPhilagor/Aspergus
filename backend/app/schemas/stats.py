"""Response schemas of the statistics endpoints (STAT-01, STAT-02, STAT-04)."""

from enum import StrEnum
from typing import Final

from pydantic import BaseModel, Field

from app.models.session import MAX_SKILL_LENGTH

MIN_REQUIRED_ATTEMPTS: Final[int] = 1
MAX_REQUIRED_ATTEMPTS: Final[int] = 30
MAX_SKILL_TARGETS: Final[int] = 100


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
    required: int
    """Attempts needed to validate the skill: mastery is the sum of the last `required`
    scores divided by `required`, so missing attempts count as 0 (D-59)."""
    history: list[float] = Field(default_factory=list)
    """Scores (0 to 1) of the student's last `required` attempts, oldest first; empty for
    the class."""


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


class SessionStatus(StrEnum):
    """Where a student stands in a session, for the class page filters (UI-06)."""

    NOT_DONE = "not_done"
    """No round finished yet."""

    TO_REVIEW = "to_review"
    """A round is finished but at least one skill is not mastered."""

    DONE = "done"
    """A round is finished and every skill is mastered."""


class StageKind(StrEnum):
    """What a step of a student's progress in a session is."""

    ROUND = "round"
    """A round of the session itself; round 1 is the first pass over every skill."""

    REVIEW = "review"
    """A review started from the session ("Review my gaps")."""


class ProgressStage(BaseModel):
    """One step of a student's progress in a session: a round or a review."""

    kind: StageKind
    number: int
    """Starting at 1 within its kind, in the order the student answered them."""


class SkillEvolution(BaseModel):
    """How a student's mastery of one skill changed, stage after stage (STAT-04)."""

    skill: str
    mastery: list[float | None]
    """Mastery (0 to 1) at the end of each stage, aligned with the stages; `None` before
    the first attempt on the skill."""


class SessionProgressOut(BaseModel):
    """The student's own results in one session and in the reviews started from it."""

    session_id: int
    status: SessionStatus
    answered: int
    skills: list[SkillStat]
    stages: list[ProgressStage]
    evolution: list[SkillEvolution]


class SkillTargetOut(BaseModel):
    """A skill of a session with the attempts needed to validate it (D-59)."""

    skill: str
    exercise_count: int
    """Validated exercises of the skill in the session."""
    required: int
    default_required: int
    """Value used when the teacher does not set one: `exercise_count`, at least 1."""


class SkillTargetIn(BaseModel):
    """The attempts a teacher requires for one skill."""

    skill: str = Field(min_length=1, max_length=MAX_SKILL_LENGTH)
    required: int = Field(ge=MIN_REQUIRED_ATTEMPTS, le=MAX_REQUIRED_ATTEMPTS)


class SkillTargetsRequest(BaseModel):
    """New targets for some skills of a session; other skills keep theirs."""

    targets: list[SkillTargetIn] = Field(min_length=1, max_length=MAX_SKILL_TARGETS)
