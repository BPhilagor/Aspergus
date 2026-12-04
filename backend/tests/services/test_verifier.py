import pytest

from app.models.user import Language
from app.schemas.exercise import ExerciseType
from app.services.exercise_engine import TemplateError
from app.services.verifier import check_generated
from tests.factories import mcq_raw, numeric_raw

ALL_TYPES = list(ExerciseType)


def locs(error: TemplateError) -> list[tuple[str | int, ...]]:
    return [issue.loc for issue in error.details]


def test_check_generated_accepts_a_good_template() -> None:
    template = check_generated(numeric_raw(), language=Language.FR, types=ALL_TYPES)
    assert template.skill == "fractions.addition"


def test_check_generated_rejects_wrong_language_and_type() -> None:
    with pytest.raises(TemplateError) as caught:
        check_generated(mcq_raw(), language=Language.FR, types=[ExerciseType.NUMERIC])
    assert locs(caught.value) == [("language",), ("type",)]


def test_check_generated_requires_tolerance_for_long_decimals() -> None:
    raw = numeric_raw(solution={"expr": "a/b + c/d", "tolerance": 0})
    with pytest.raises(TemplateError) as caught:
        check_generated(raw, language=Language.FR, types=ALL_TYPES)
    assert locs(caught.value) == [("solution", "tolerance")]


def test_check_generated_accepts_short_decimals_without_tolerance() -> None:
    raw = numeric_raw(
        params={"a": {"kind": "int", "min": 1, "max": 9}},
        derived={},
        constraints=[],
        prompt="Combien font {a} divisé par 4 ?",
        hints=[],
        solution={"expr": "a / 4", "tolerance": 0},
    )
    check_generated(raw, language=Language.FR, types=ALL_TYPES)


def test_check_generated_rejects_a_prompt_giving_the_answer() -> None:
    raw = numeric_raw(
        params={"a": {"kind": "int", "min": 1, "max": 9}},
        derived={"double": "2 * a"},
        constraints=[],
        prompt="{a} + {a} = {double}. Combien font {a} + {a} ?",
        hints=[],
        solution={"expr": "2 * a", "tolerance": 0},
    )
    with pytest.raises(TemplateError) as caught:
        check_generated(raw, language=Language.FR, types=ALL_TYPES)
    assert locs(caught.value) == [("prompt",)]


def test_check_generated_rejects_identical_options() -> None:
    raw = mcq_raw()
    raw["options"][1]["text"] = " 1/2"
    with pytest.raises(TemplateError) as caught:
        check_generated(raw, language=Language.DE, types=ALL_TYPES)
    assert locs(caught.value) == [("options",)]


def test_check_generated_reports_schema_errors() -> None:
    with pytest.raises(TemplateError) as caught:
        check_generated(numeric_raw(difficulty=9), language=Language.FR, types=ALL_TYPES)
    assert ("numeric", "difficulty") in locs(caught.value)


def test_check_generated_rejects_answers_depending_on_hidden_values() -> None:
    raw = numeric_raw(
        params={"day": {"kind": "int", "min": 10, "max": 15}},
        derived={"gap": "day - 4"},
        constraints=[],
        prompt="Un nénuphar double chaque jour et couvre 1 m² le jour 10. Surface le jour 4 ?",
        hints=[],
        explanation="On divise par deux pour chaque jour.",
        solution={"expr": "1 / 2 ** gap", "tolerance": 0.01},
        widget=None,
    )
    with pytest.raises(TemplateError) as caught:
        check_generated(raw, language=Language.FR, types=ALL_TYPES)
    (issue,) = caught.value.details
    assert issue.loc == ("prompt",)
    assert "day" in issue.message


def test_check_generated_accepts_values_shown_through_derived_placeholders() -> None:
    raw = numeric_raw(
        params={"a": {"kind": "int", "min": 1, "max": 9}, "k": {"kind": "int", "min": 2, "max": 5}},
        derived={"num": "a * k", "den": "10 * k"},
        constraints=[],
        prompt="Simplifie {num}/{den} et donne sa valeur.",
        hints=[],
        explanation="On divise par {k}.",
        solution={"expr": "a / 10", "tolerance": 0},
        widget=None,
    )
    template = check_generated(raw, language=Language.FR, types=ALL_TYPES)
    assert template.prompt.startswith("Simplifie")
