"""Verifier of generated exercise templates (GEN-02).

The model only writes templates. This module proves, by code, that a
template is usable before a teacher even sees it: schema and dry run
(`parse_template`), then checks on sample instances that the solution is
answerable and not given away.
"""

import random
import re
from typing import Final

from app.core.expressions import referenced_names
from app.models.user import Language
from app.schemas.exercise import (
    ExerciseInstance,
    ExerciseTemplate,
    ExerciseType,
    McqTemplate,
    NumericTemplate,
    placeholders,
)
from app.services.exceptions import FieldIssue, InvalidInputError
from app.services.exercise_engine import (
    VERIFY_SAMPLE_DRAWS,
    TemplateError,
    instantiate,
    parse_numeric_answer,
    parse_template,
)

VERIFIER_SEED: Final[int] = 1
ANSWER_DECIMALS: Final[int] = 2
"""A numeric answer without tolerance must have at most this many decimals."""
ANSWER_EPSILON: Final[float] = 1e-9
NUMBER_TOKEN: Final[re.Pattern[str]] = re.compile(r"-?\d+(?:[.,]\d+)?")
VERIFICATION_FAILED: Final[str] = "Generated template failed verification"


def check_generated(
    raw: object, *, language: Language, types: list[ExerciseType]
) -> ExerciseTemplate:
    """Validate a generated template and check it on sample instances.

    Args:
        raw: Template as returned by the model.
        language: Language the teacher asked for (GEN-05).
        types: Exercise types the teacher asked for.

    Returns:
        The validated template.

    Raises:
        TemplateError: With every issue found, located inside the template.
    """
    template = parse_template(raw)
    issues = [*_request_issues(template, language, types), *_sample_issues(template)]
    if issues:
        raise TemplateError(VERIFICATION_FAILED, details=tuple(issues))
    return template


def _request_issues(
    template: ExerciseTemplate, language: Language, types: list[ExerciseType]
) -> list[FieldIssue]:
    """Check that the template matches what the teacher asked for.

    Args:
        template: Validated template.
        language: Requested language.
        types: Requested exercise types.

    Returns:
        The issues found.
    """
    issues = []
    if template.language != language:
        issues.append(FieldIssue(loc=("language",), message=f"Must be '{language}'"))
    if template.type not in types:
        allowed = ", ".join(types)
        issues.append(FieldIssue(loc=("type",), message=f"Must be one of: {allowed}"))
    return issues


def _sample_issues(template: ExerciseTemplate) -> list[FieldIssue]:
    """Draw sample instances and check them.

    Args:
        template: Validated template.

    Returns:
        The issues found.
    """
    rng = random.Random(VERIFIER_SEED)  # noqa: S311  # reproducible checks, not security
    draws = VERIFY_SAMPLE_DRAWS if template.params else 1
    instances = [instantiate(template, rng) for _ in range(draws)]
    if isinstance(template, NumericTemplate):
        return _numeric_issues(template, instances)
    if isinstance(template, McqTemplate):
        return _mcq_issues(instances)
    return []


def _numeric_issues(
    template: NumericTemplate, instances: list[ExerciseInstance]
) -> list[FieldIssue]:
    """Check that numeric answers can be typed and are not given away.

    Args:
        template: Numeric template.
        instances: Sample instances.

    Returns:
        The issues found.
    """
    answers = [i.numeric_answer for i in instances if i.numeric_answer is not None]
    issues = []
    if template.solution.tolerance == 0 and any(not _is_short(a) for a in answers):
        issues.append(
            FieldIssue(
                loc=("solution", "tolerance"),
                message=(
                    f"Some answers have more than {ANSWER_DECIMALS} decimals: "
                    "set a tolerance or choose other values"
                ),
            )
        )
    if all(_mentions(i.prompt, i.numeric_answer) for i in instances):
        issues.append(FieldIssue(loc=("prompt",), message="The prompt gives away the answer"))
    if _has_hidden_values(template, instances):
        hidden = ", ".join(sorted(_hidden_solution_params(template))) or "some values"
        issues.append(
            FieldIssue(
                loc=("prompt",),
                message=(
                    f"The same prompt gives different answers: the solution uses {hidden}, "
                    "which the student never sees. Show every value as a {placeholder} "
                    "instead of writing numbers in the text"
                ),
            )
        )
    return issues


def _has_hidden_values(template: NumericTemplate, instances: list[ExerciseInstance]) -> bool:
    """Tell whether two samples look the same to the student but have different answers.

    Args:
        template: Numeric template.
        instances: Sample instances.

    Returns:
        True if the answer depends on values that are not shown.
    """
    bound = template.widget.bind if template.widget else []
    answers: dict[tuple[object, ...], float | None] = {}
    for instance in instances:
        seen = (instance.prompt, *(instance.values.get(name) for name in bound))
        if seen in answers and not _same(answers[seen], instance.numeric_answer):
            return True
        answers.setdefault(seen, instance.numeric_answer)
    return False


def _same(first: float | None, second: float | None) -> bool:
    """Compare two optional answers with `ANSWER_EPSILON`.

    Args:
        first: An answer.
        second: Another answer.

    Returns:
        True if both are missing or numerically equal.
    """
    if first is None or second is None:
        return first is second
    return abs(first - second) < ANSWER_EPSILON


def _hidden_solution_params(template: NumericTemplate) -> set[str]:
    """Name the parameters the solution uses but the student cannot see.

    A parameter is visible if it is a placeholder of the prompt or bound to the
    widget, directly or through a visible derived value.

    Args:
        template: Numeric template.

    Returns:
        Parameter names, possibly empty.
    """
    visible = _closure(
        placeholders(template.prompt) | set(template.widget.bind if template.widget else []),
        template.derived,
    )
    used = _closure(referenced_names(template.solution.expr), template.derived)
    return (used - visible) & set(template.params)


def _closure(names: set[str], derived: dict[str, str]) -> set[str]:
    """Add every variable that the given names depend on, through derived values.

    Args:
        names: Starting variable names.
        derived: Derived expressions of the template.

    Returns:
        The names and all their dependencies.
    """
    result = set(names)
    pending = list(names)
    while pending:
        name = pending.pop()
        for dependency in referenced_names(derived[name]) if name in derived else set():
            if dependency not in result:
                result.add(dependency)
                pending.append(dependency)
    return result


def _mcq_issues(instances: list[ExerciseInstance]) -> list[FieldIssue]:
    """Check that the options of every instance can be told apart.

    Args:
        instances: Sample instances.

    Returns:
        The issues found.
    """
    for instance in instances:
        texts = [option.text.strip().casefold() for option in instance.options]
        if len(set(texts)) != len(texts):
            return [FieldIssue(loc=("options",), message="Two options show the same text")]
    return []


def _is_short(value: float) -> bool:
    """Tell whether a number has at most `ANSWER_DECIMALS` decimals.

    Args:
        value: Computed answer.

    Returns:
        True if a student can type it exactly.
    """
    return abs(value - round(value, ANSWER_DECIMALS)) < ANSWER_EPSILON


def _mentions(text: str, answer: float | None) -> bool:
    """Tell whether a text contains a number equal to the answer.

    Args:
        text: Rendered text.
        answer: Numeric answer.

    Returns:
        True if the answer appears in the text.
    """
    if answer is None:
        return False
    for token in NUMBER_TOKEN.findall(text):
        try:
            if abs(parse_numeric_answer(token) - answer) < ANSWER_EPSILON:
                return True
        except InvalidInputError:
            continue
    return False
