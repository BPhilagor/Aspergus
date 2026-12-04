"""Exercise engine: validate templates, instantiate them and check answers.

Pure functions only. Randomness is injected through `random.Random` so tests
are deterministic. Solutions are always computed here, by code (NFR-04).
"""

import math
import random
import re
import unicodedata
from collections.abc import Mapping
from typing import Final

from pydantic import BaseModel, TypeAdapter, ValidationError

from app.core.expressions import ExpressionError, Number, evaluate, is_truthy
from app.models.user import Language
from app.schemas.exercise import (
    PLACEHOLDER_PATTERN,
    ChoiceParam,
    ExerciseInstance,
    ExerciseTemplate,
    IntParam,
    McqOption,
    McqTemplate,
    NumericTemplate,
    PublicExercise,
    PublicOption,
    ShortTextTemplate,
)
from app.services.exceptions import ErrorCode, FieldIssue, InvalidInputError

MAX_DRAW_ATTEMPTS: Final[int] = 200
VERIFY_SAMPLE_DRAWS: Final[int] = 20
DISPLAY_DECIMALS: Final[int] = 4
INTEGER_EPSILON: Final[float] = 1e-9
COMMA_DECIMAL_LANGUAGES: Final[frozenset[Language]] = frozenset(
    {Language.FR, Language.DE, Language.IT}
)
FRACTION_ANSWER_PATTERN: Final[re.Pattern[str]] = re.compile(r"^(-?\d+)\s*/\s*(\d+)$")
NUMBER_ANSWER_PATTERN: Final[re.Pattern[str]] = re.compile(r"^-?(\d+(\.\d*)?|\.\d+)$")
IGNORED_ANSWER_CHARACTERS: Final[str] = " '\u2019\u00a0"
FINAL_PUNCTUATION: Final[str] = ".!?;:"
VERIFY_SEED: Final[int] = 0

_template_adapter: Final[TypeAdapter[ExerciseTemplate]] = TypeAdapter(ExerciseTemplate)


class TemplateError(InvalidInputError):
    """A template is invalid or cannot be instantiated (FMT-07)."""

    default_code = ErrorCode.INVALID_TEMPLATE


class AnswerCheck(BaseModel):
    """Result of checking a student's answer."""

    correct: bool
    expected: str
    misconception: str | None = None


def parse_template(raw: object) -> ExerciseTemplate:
    """Validate raw JSON data against the exercise format, then dry-run it.

    Args:
        raw: Decoded JSON object, for example from an import or an LLM.

    Returns:
        The validated template.

    Raises:
        TemplateError: With field-level details if the data is invalid, or
            if sample instantiations fail (for example, division by zero).
    """
    try:
        template = _template_adapter.validate_python(raw)
    except ValidationError as error:
        details = tuple(
            FieldIssue(loc=tuple(item["loc"]), message=item["msg"]) for item in error.errors()
        )
        raise TemplateError("Invalid exercise template", details=details) from error
    verify_template(template, random.Random(VERIFY_SEED))  # noqa: S311  # not security
    return template


def load_template(raw: object) -> ExerciseTemplate:
    """Load a template already verified when it was stored, without a dry run.

    Args:
        raw: Template JSON read from the database.

    Returns:
        The template.

    Raises:
        TemplateError: If the stored data no longer matches the schema.
    """
    try:
        return _template_adapter.validate_python(raw)
    except ValidationError as error:
        raise TemplateError("Stored exercise template is invalid") from error


def dump_template(template: ExerciseTemplate) -> dict[str, object]:
    """Serialize a template for JSON storage.

    Args:
        template: Validated template.

    Returns:
        A JSON-compatible dictionary.
    """
    return template.model_dump(mode="json")


def verify_template(template: ExerciseTemplate, rng: random.Random) -> None:
    """Instantiate a template several times to prove it is computable.

    Args:
        template: Validated template.
        rng: Random generator.

    Raises:
        TemplateError: If any sample instantiation fails.
    """
    for _ in range(VERIFY_SAMPLE_DRAWS if template.params else 1):
        instantiate(template, rng)


def _draw_param(spec: IntParam | ChoiceParam, rng: random.Random) -> Number:
    """Draw one parameter value.

    Args:
        spec: Parameter specification.
        rng: Random generator.

    Returns:
        The drawn value.
    """
    if isinstance(spec, IntParam):
        return rng.randint(spec.min, spec.max)
    return rng.choice(spec.values)


def _compute_values(template: ExerciseTemplate, rng: random.Random) -> dict[str, Number]:
    """Draw parameters and compute derived values once, without constraints.

    Args:
        template: Validated template.
        rng: Random generator.

    Returns:
        Values of every parameter and derived variable.

    Raises:
        ExpressionError: If a derived expression cannot be evaluated.
    """
    values = {name: _draw_param(spec, rng) for name, spec in template.params.items()}
    for name, expression in template.derived.items():
        values[name] = evaluate(expression, values)
    return values


def draw_values(template: ExerciseTemplate, rng: random.Random) -> dict[str, Number]:
    """Draw values satisfying every constraint of the template.

    Args:
        template: Validated template.
        rng: Random generator.

    Returns:
        Values of every parameter and derived variable.

    Raises:
        TemplateError: If no valid draw is found or an expression fails.
    """
    last_error = "constraints never satisfied"
    for _ in range(MAX_DRAW_ATTEMPTS):
        try:
            values = _compute_values(template, rng)
            if all(is_truthy(c, values) for c in template.constraints):
                return values
        except ExpressionError as error:
            last_error = str(error)
    raise TemplateError(f"Cannot instantiate template: {last_error}")


def format_number(value: Number, language: Language) -> str:
    """Format a number for display, using the language's decimal separator.

    Args:
        value: Number to format.
        language: Display language.

    Returns:
        An integer string when the value is integral, otherwise a rounded decimal.
    """
    if abs(value - round(value)) < INTEGER_EPSILON:
        return str(round(value))
    text = f"{value:.{DISPLAY_DECIMALS}f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if language in COMMA_DECIMAL_LANGUAGES else text


def render_text(text: str, values: Mapping[str, Number], language: Language) -> str:
    """Replace ``{name}`` placeholders with formatted values.

    Args:
        text: Template text.
        values: Variable values.
        language: Display language.

    Returns:
        The rendered text.
    """
    return PLACEHOLDER_PATTERN.sub(
        lambda match: format_number(values[match.group(1)], language), text
    )


def instantiate(template: ExerciseTemplate, rng: random.Random) -> ExerciseInstance:
    """Create a concrete exercise and compute its solution by code.

    Args:
        template: Validated template.
        rng: Random generator, injected for reproducible tests.

    Returns:
        The instance, including its solution.

    Raises:
        TemplateError: If the template cannot be instantiated.
    """
    values = draw_values(template, rng)
    language = template.language
    instance = ExerciseInstance(
        template=template,
        values=values,
        prompt=render_text(template.prompt, values, language),
        hints=[render_text(hint, values, language) for hint in template.hints],
        explanation=render_text(template.explanation, values, language),
    )
    if isinstance(template, NumericTemplate):
        try:
            instance.numeric_answer = float(evaluate(template.solution.expr, values))
        except ExpressionError as error:
            raise TemplateError(f"Cannot compute the solution: {error}") from error
    elif isinstance(template, McqTemplate):
        instance.options = _render_options(template, values, rng)
        instance.correct_option_id = next(o.id for o in template.options if o.correct)
    else:
        instance.accepted_answers = [render_text(a, values, language) for a in template.accepted]
    return instance


def _render_options(
    template: McqTemplate, values: Mapping[str, Number], rng: random.Random
) -> list[McqOption]:
    """Render option texts and shuffle them when the template asks for it.

    Args:
        template: MCQ template.
        values: Variable values.
        rng: Random generator.

    Returns:
        The rendered options.
    """
    options = [
        option.model_copy(update={"text": render_text(option.text, values, template.language)})
        for option in template.options
    ]
    if template.shuffle:
        rng.shuffle(options)
    return options


def to_public(instance: ExerciseInstance) -> PublicExercise:
    """Strip the solution and correctness data from an instance.

    Only the variables bound to the widget are exposed: a derived value may
    be the answer itself.

    Args:
        instance: Full instance.

    Returns:
        The view that can safely be sent to a student.
    """
    template = instance.template
    bound = set(template.widget.bind) if template.widget else set()
    return PublicExercise(
        type=template.type,
        skill=template.skill,
        difficulty=template.difficulty,
        language=template.language,
        prompt=instance.prompt,
        values={name: value for name, value in instance.values.items() if name in bound},
        options=[PublicOption(id=o.id, text=o.text) for o in instance.options],
        unit=template.unit if isinstance(template, NumericTemplate) else None,
        widget=template.widget,
        hint_count=len(instance.hints),
    )


def parse_numeric_answer(answer: str) -> float:
    """Parse a typed numeric answer.

    Accepts integers, decimals with a dot or a comma, Swiss thousands
    separators (``1'000``) and simple fractions (``3/4``).

    Args:
        answer: Raw text typed by the student.

    Returns:
        The parsed value.

    Raises:
        InvalidInputError: If the text is not a number or a fraction.
    """
    text = answer.strip().translate(str.maketrans("", "", IGNORED_ANSWER_CHARACTERS))
    text = text.replace(",", ".")
    if match := FRACTION_ANSWER_PATTERN.match(text):
        numerator, denominator = int(match.group(1)), int(match.group(2))
        if denominator == 0:
            raise InvalidInputError("The denominator cannot be zero")
        return numerator / denominator
    if NUMBER_ANSWER_PATTERN.match(text):
        return float(text)
    raise InvalidInputError("The answer is not a number")


def _is_close(actual: float, expected: float, tolerance: float) -> bool:
    """Compare two numbers with an absolute tolerance and float noise margin.

    Args:
        actual: Student value.
        expected: Computed solution.
        tolerance: Allowed absolute difference.

    Returns:
        True if the values match.
    """
    return math.isclose(actual, expected, abs_tol=max(tolerance, INTEGER_EPSILON))


def expected_answer(instance: ExerciseInstance) -> str:
    """Format the correct answer of an instance for display.

    Args:
        instance: Instance with its computed solution.

    Returns:
        The formatted number (numeric), the text of the correct option (MCQ)
        or the first accepted answer (short text).
    """
    template = instance.template
    if isinstance(template, NumericTemplate):
        if instance.numeric_answer is None:
            raise ValueError("Numeric instance without a computed answer")
        return format_number(instance.numeric_answer, template.language)
    if isinstance(template, ShortTextTemplate):
        return instance.accepted_answers[0]
    return next(o.text for o in instance.options if o.correct)


def answer_label(template: ExerciseTemplate, answer: str) -> str:
    """Show a stored answer in a readable way.

    A multiple-choice answer is stored as an option id; it is displayed as the
    text of that option. Other answers are displayed as the student typed them.

    Args:
        template: Template of the answered exercise.
        answer: Stored answer.

    Returns:
        Text readable by a teacher or a student.
    """
    if isinstance(template, McqTemplate):
        for option in template.options:
            if option.id == answer:
                return option.text
    return answer


def check_answer(instance: ExerciseInstance, answer: str) -> AnswerCheck:
    """Check a student's answer against the solution computed by code.

    Args:
        instance: Instance the student answered.
        answer: Typed number for numeric exercises, option id for MCQs,
            typed text for short-text exercises.

    Returns:
        Whether the answer is correct, the expected answer and, for a wrong
        MCQ option, the misconception it reveals.

    Raises:
        InvalidInputError: If a numeric answer cannot be parsed or an option
            id is unknown.
    """
    template = instance.template
    expected = expected_answer(instance)
    if isinstance(template, NumericTemplate):
        if instance.numeric_answer is None:
            raise ValueError("Numeric instance without a computed answer")
        tolerance = template.solution.tolerance
        correct = _is_close(parse_numeric_answer(answer), instance.numeric_answer, tolerance)
        return AnswerCheck(correct=correct, expected=expected)
    if isinstance(template, ShortTextTemplate):
        given = normalize_text_answer(answer, case_sensitive=template.case_sensitive)
        accepted = {
            normalize_text_answer(a, case_sensitive=template.case_sensitive)
            for a in instance.accepted_answers
        }
        return AnswerCheck(correct=given in accepted, expected=expected)
    chosen = next((o for o in instance.options if o.id == answer), None)
    if chosen is None:
        raise InvalidInputError(f"Unknown option '{answer}'")
    return AnswerCheck(
        correct=chosen.correct, expected=expected, misconception=chosen.misconception
    )


def normalize_text_answer(text: str, *, case_sensitive: bool) -> str:
    """Normalize a short-text answer before comparing it (FMT-02).

    Unicode is composed (NFC), surrounding spaces and final punctuation are
    removed, inner spaces are collapsed, and case is ignored unless asked.
    Accents are kept: they can change the meaning ("ou" and "o\u00f9").

    Args:
        text: Typed or accepted answer.
        case_sensitive: Whether case matters.

    Returns:
        The comparable form.
    """
    collapsed = " ".join(unicodedata.normalize("NFC", text).split())
    stripped = collapsed.rstrip(FINAL_PUNCTUATION).strip()
    return stripped if case_sensitive else stripped.casefold()
