"""Exercise template format, version 1 (FMT-01..07).

The authoritative, human-readable specification is `docs/exercise-format.md`.
Keep both in sync.
"""

import re
from enum import StrEnum
from typing import Annotated, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.expressions import RESERVED_NAMES, ExpressionError, referenced_names
from app.models.session import MAX_ANSWER_LENGTH
from app.models.user import Language

FORMAT_VERSION: Final = 1
MIN_DIFFICULTY: Final[int] = 1
MAX_DIFFICULTY: Final[int] = 5
MIN_MCQ_OPTIONS: Final[int] = 2
MAX_MCQ_OPTIONS: Final[int] = 6
MAX_PARAMS: Final[int] = 10
MAX_HINTS: Final[int] = 5
MAX_ACCEPTED_ANSWERS: Final[int] = 10
MAX_TEXT_LENGTH: Final[int] = 2000
MAX_EXPRESSION_LENGTH: Final[int] = 200
MAX_CHOICE_VALUES: Final[int] = 50
SKILL_PATTERN: Final[str] = r"^[a-z0-9_]+(\.[a-z0-9_]+)*$"
IDENTIFIER_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-z_][a-z0-9_]*$")
PLACEHOLDER_PATTERN: Final[re.Pattern[str]] = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
BRACED_PATTERN: Final[re.Pattern[str]] = re.compile(r"\{([^{}]*)\}")
NAME_TOKEN_PATTERN: Final[re.Pattern[str]] = re.compile(r"[a-z_][a-z0-9_]*")

ShortText = Annotated[str, Field(min_length=1, max_length=MAX_TEXT_LENGTH)]
AnswerText = Annotated[str, Field(min_length=1, max_length=MAX_ANSWER_LENGTH)]
Expression = Annotated[str, Field(min_length=1, max_length=MAX_EXPRESSION_LENGTH)]


class ExerciseType(StrEnum):
    """Supported exercise types (FMT-02)."""

    MCQ = "mcq"
    NUMERIC = "numeric"
    SHORT_TEXT = "short_text"


class WidgetKind(StrEnum):
    """Closed catalog of interactive widgets (FMT-06, D-13)."""

    FRACTION_BARS = "fraction_bars"
    NUMBER_LINE = "number_line"
    FUNCTION_GRAPH = "function_graph"


class _StrictModel(BaseModel):
    """Base model rejecting unknown fields, so typos are reported."""

    model_config = ConfigDict(extra="forbid")


class IntParam(_StrictModel):
    """Integer parameter drawn uniformly in ``[min, max]``."""

    kind: Literal["int"] = "int"
    min: int
    max: int

    @model_validator(mode="after")
    def _check_bounds(self) -> Self:
        """Ensure the range is not empty."""
        if self.min > self.max:
            raise ValueError("min must be less than or equal to max")
        return self


class ChoiceParam(_StrictModel):
    """Parameter drawn uniformly from an explicit list of numbers."""

    kind: Literal["choice"] = "choice"
    values: list[int | float] = Field(min_length=1, max_length=MAX_CHOICE_VALUES)


ParamSpec = Annotated[IntParam | ChoiceParam, Field(discriminator="kind")]


WIDGET_BIND_COUNTS: Final[dict[WidgetKind, tuple[int, ...]]] = {
    WidgetKind.FRACTION_BARS: (2, 4, 6),
    WidgetKind.NUMBER_LINE: (2, 3),
    WidgetKind.FUNCTION_GRAPH: (1, 2, 3, 4),
}
"""Allowed numbers of bound variables per widget (see `docs/exercise-format.md`)."""


class Widget(_StrictModel):
    """Optional interactive widget bound to template variables (FMT-06).

    - ``fraction_bars``: numerator/denominator pairs, one bar per fraction.
    - ``number_line``: ``[min, max]`` or ``[min, max, step]``; the student picks the answer.
    - ``function_graph``: polynomial coefficients, highest degree first.
    """

    kind: WidgetKind
    bind: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_bind_count(self) -> Self:
        """Ensure the widget binds the number of variables it needs."""
        allowed = WIDGET_BIND_COUNTS[self.kind]
        if len(self.bind) not in allowed:
            counts = ", ".join(str(n) for n in allowed)
            raise ValueError(f"{self.kind} binds {counts} variables, not {len(self.bind)}")
        return self


class NumericSolution(_StrictModel):
    """Solution of a numeric exercise, computed by code from an expression."""

    expr: Expression
    tolerance: float = Field(default=0.0, ge=0)


class McqOption(_StrictModel):
    """One choice of a multiple-choice exercise."""

    id: str = Field(pattern=r"^[a-z0-9_]+$", max_length=20)
    text: ShortText
    correct: bool = False
    misconception: str | None = Field(default=None, pattern=SKILL_PATTERN)


def placeholders(text: str) -> set[str]:
    """List the ``{name}`` placeholders used in a text.

    Args:
        text: Template text.

    Returns:
        The placeholder names.
    """
    return set(PLACEHOLDER_PATTERN.findall(text))


def braced_expression(text: str, known: set[str]) -> str | None:
    """Find braces that hold an expression over variables instead of one name.

    Such text (``{a + c}``) is not a placeholder and would be shown as is. Braces
    without variable names (a set such as ``{1, 2}``) stay allowed.

    Args:
        text: Text that may contain placeholders.
        known: Variable names of the template.

    Returns:
        The content of the first offending braces, or ``None``.
    """
    contents: list[str] = BRACED_PATTERN.findall(text)
    for content in contents:
        if PLACEHOLDER_PATTERN.fullmatch(f"{{{content}}}"):
            continue
        if known & set(NAME_TOKEN_PATTERN.findall(content)):
            return content
    return None


class _TemplateBase(_StrictModel):
    """Fields shared by every exercise type."""

    format_version: Literal[1] = FORMAT_VERSION
    id: str | None = Field(default=None, max_length=80)
    skill: str = Field(pattern=SKILL_PATTERN, max_length=80)
    difficulty: int = Field(ge=MIN_DIFFICULTY, le=MAX_DIFFICULTY)
    language: Language
    prompt: ShortText
    params: dict[str, ParamSpec] = Field(default_factory=dict, max_length=MAX_PARAMS)
    derived: dict[str, Expression] = Field(default_factory=dict, max_length=MAX_PARAMS)
    constraints: list[Expression] = Field(default_factory=list)
    hints: list[ShortText] = Field(default_factory=list, max_length=MAX_HINTS)
    explanation: ShortText
    widget: Widget | None = None
    source_refs: list[str] = Field(default_factory=list)

    @field_validator("params", "derived")
    @classmethod
    def _check_variable_names(cls, value: dict[str, object]) -> dict[str, object]:
        """Ensure variable names are lowercase identifiers and not reserved."""
        for name in value:
            if not IDENTIFIER_PATTERN.match(name):
                raise ValueError(f"'{name}' is not a valid variable name")
            if name in RESERVED_NAMES:
                raise ValueError(f"'{name}' is a reserved name")
        return value

    def variable_names(self) -> set[str]:
        """Return every name usable in expressions and placeholders.

        Returns:
            Parameter and derived variable names.
        """
        return set(self.params) | set(self.derived)

    def texts(self) -> list[str]:
        """Return every text that may contain placeholders.

        Returns:
            The prompt, hints and explanation.
        """
        return [self.prompt, *self.hints, self.explanation]

    def expressions(self) -> list[str]:
        """Return every expression of the template, for name checks.

        Returns:
            Derived expressions and constraints.
        """
        return [*self.derived.values(), *self.constraints]

    @model_validator(mode="after")
    def _check_references(self) -> Self:
        """Ensure expressions, placeholders and widget bindings use known names."""
        if overlap := set(self.params) & set(self.derived):
            raise ValueError(f"names defined twice in params and derived: {sorted(overlap)}")
        known = self.variable_names()
        for expression in self.expressions():
            _check_expression_names(expression, known)
        for text in self.texts():
            if unknown := placeholders(text) - known:
                raise ValueError(f"unknown placeholders {sorted(unknown)} in '{text}'")
            if braced := braced_expression(text, known):
                raise ValueError(
                    f"placeholder '{{{braced}}}' is an expression in '{text}': "
                    "a placeholder holds one name, put the computation in 'derived'"
                )
        if self.widget and (unknown := set(self.widget.bind) - known):
            raise ValueError(f"widget binds unknown variables {sorted(unknown)}")
        return self


def _check_expression_names(expression: str, known: set[str]) -> None:
    """Ensure an expression parses and references only known variables.

    Args:
        expression: Expression to check.
        known: Allowed variable names.

    Raises:
        ValueError: If the expression is invalid or uses unknown names.
    """
    try:
        unknown = referenced_names(expression) - known
    except ExpressionError as error:
        raise ValueError(str(error)) from error
    if unknown:
        raise ValueError(f"expression '{expression}' uses unknown names {sorted(unknown)}")


class NumericTemplate(_TemplateBase):
    """Exercise whose answer is a number, checked with a tolerance."""

    type: Literal[ExerciseType.NUMERIC] = ExerciseType.NUMERIC
    solution: NumericSolution
    unit: str | None = Field(default=None, max_length=20)

    def expressions(self) -> list[str]:
        """Return every expression of the template, including the solution.

        Returns:
            Derived expressions, constraints and the solution expression.
        """
        return [*super().expressions(), self.solution.expr]


class McqTemplate(_TemplateBase):
    """Multiple-choice exercise with exactly one correct option."""

    type: Literal[ExerciseType.MCQ] = ExerciseType.MCQ
    options: list[McqOption] = Field(min_length=MIN_MCQ_OPTIONS, max_length=MAX_MCQ_OPTIONS)
    shuffle: bool = True

    def texts(self) -> list[str]:
        """Return every text that may contain placeholders, including options.

        Returns:
            The prompt, hints, explanation and option texts.
        """
        return [*super().texts(), *(option.text for option in self.options)]

    @model_validator(mode="after")
    def _check_options(self) -> Self:
        """Ensure option ids are unique and exactly one option is correct."""
        ids = [option.id for option in self.options]
        if len(set(ids)) != len(ids):
            raise ValueError("option ids must be unique")
        if sum(option.correct for option in self.options) != 1:
            raise ValueError("exactly one option must be correct")
        if any(option.correct and option.misconception for option in self.options):
            raise ValueError("the correct option cannot carry a misconception")
        return self


class ShortTextTemplate(_TemplateBase):
    """Exercise answered with a word or a short phrase, checked against accepted answers.

    The teacher lists every accepted answer (the rubric); the check is done by
    code after normalization (`exercise_engine.normalize_text_answer`), never by a model.
    """

    type: Literal[ExerciseType.SHORT_TEXT] = ExerciseType.SHORT_TEXT
    accepted: list[AnswerText] = Field(min_length=1, max_length=MAX_ACCEPTED_ANSWERS)
    case_sensitive: bool = False

    def texts(self) -> list[str]:
        """Return every text that may contain placeholders, including accepted answers.

        Returns:
            The prompt, hints, explanation and accepted answers.
        """
        return [*super().texts(), *self.accepted]


ExerciseTemplate = Annotated[
    NumericTemplate | McqTemplate | ShortTextTemplate, Field(discriminator="type")
]


class ExerciseInstance(BaseModel):
    """A concrete exercise drawn from a template, including its solution.

    Never sent to students as is: use `PublicExercise`.
    """

    template: ExerciseTemplate
    values: dict[str, int | float]
    prompt: str
    hints: list[str]
    explanation: str
    options: list[McqOption] = Field(default_factory=list)
    numeric_answer: float | None = None
    correct_option_id: str | None = None
    accepted_answers: list[str] = Field(default_factory=list)


class PublicOption(BaseModel):
    """An MCQ option as shown to students, without correctness information."""

    id: str
    text: str


class PublicExercise(BaseModel):
    """A concrete exercise as shown to students: no solution, no hints yet."""

    type: ExerciseType
    skill: str
    difficulty: int
    language: Language
    prompt: str
    values: dict[str, int | float]
    options: list[PublicOption] = Field(default_factory=list)
    unit: str | None = None
    widget: Widget | None = None
    hint_count: int
