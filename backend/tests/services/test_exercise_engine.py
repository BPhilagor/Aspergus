import random
from typing import Any

import pytest

from app.models.user import Language
from app.schemas.exercise import McqTemplate, NumericTemplate
from app.services.exceptions import InvalidInputError
from app.services.exercise_engine import (
    TemplateError,
    check_answer,
    format_number,
    instantiate,
    parse_numeric_answer,
    parse_template,
    to_public,
)


def numeric_raw(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "type": "numeric",
        "skill": "fractions.addition",
        "difficulty": 2,
        "language": "fr",
        "prompt": "Calcule {a}/{b} + {c}/{d}.",
        "params": {
            "a": {"kind": "int", "min": 1, "max": 9},
            "b": {"kind": "int", "min": 2, "max": 9},
            "c": {"kind": "int", "min": 1, "max": 9},
            "d": {"kind": "int", "min": 2, "max": 9},
        },
        "derived": {"common": "b*d"},
        "constraints": ["b != d"],
        "solution": {"expr": "a/b + c/d", "tolerance": 0.01},
        "hints": ["Le dénominateur commun peut être {common}."],
        "explanation": "On met au même dénominateur.",
    }
    raw.update(overrides)
    return raw


def mcq_raw() -> dict[str, Any]:
    return {
        "type": "mcq",
        "skill": "fractions.comparison",
        "difficulty": 1,
        "language": "de",
        "prompt": "Welche Zahl ist grösser?",
        "options": [
            {"id": "a", "text": "1/2", "correct": True},
            {"id": "b", "text": "1/3", "misconception": "fractions.bigger_denominator"},
        ],
        "explanation": "Ein grösserer Nenner bedeutet kleinere Teile.",
    }


def test_parse_template_accepts_valid_numeric_template() -> None:
    template = parse_template(numeric_raw())
    assert isinstance(template, NumericTemplate)


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"difficulty": 9}, "difficulty"),
        ({"skill": "Bad Skill"}, "skill"),
        ({"unexpected": 1}, "unexpected"),
    ],
)
def test_parse_template_reports_field_level_errors(overrides: dict[str, Any], field: str) -> None:
    with pytest.raises(TemplateError) as info:
        parse_template(numeric_raw(**overrides))
    assert any(field in issue.loc for issue in info.value.details)


def test_parse_template_rejects_unknown_names() -> None:
    with pytest.raises(TemplateError):
        parse_template(numeric_raw(prompt="Calcule {zzz}."))
    with pytest.raises(TemplateError):
        parse_template(numeric_raw(solution={"expr": "a + unknown"}))


def test_parse_template_rejects_uncomputable_solution() -> None:
    raw = numeric_raw(params={"a": {"kind": "int", "min": 0, "max": 0}}, derived={})
    raw.update(constraints=[], hints=[], prompt="{a}", solution={"expr": "1/a"})
    with pytest.raises(TemplateError):
        parse_template(raw)


def test_parse_template_rejects_mcq_without_exactly_one_correct_option() -> None:
    raw = mcq_raw()
    raw["options"][1]["correct"] = True
    raw["options"][1]["misconception"] = None
    with pytest.raises(TemplateError):
        parse_template(raw)


def test_instantiate_respects_constraints_and_computes_solution() -> None:
    template = parse_template(numeric_raw())
    rng = random.Random(42)
    for _ in range(50):
        instance = instantiate(template, rng)
        values = instance.values
        assert values["b"] != values["d"]
        expected = values["a"] / values["b"] + values["c"] / values["d"]
        assert instance.numeric_answer == pytest.approx(expected)
        assert str(values["b"] * values["d"]) in instance.hints[0]


def test_instantiate_is_deterministic_for_a_seed() -> None:
    template = parse_template(numeric_raw())
    first = instantiate(template, random.Random(7))
    second = instantiate(template, random.Random(7))
    assert first.values == second.values


def test_instantiate_raises_when_constraints_are_impossible() -> None:
    raw = numeric_raw(constraints=["a > 100"])
    with pytest.raises(TemplateError):
        parse_template(raw)


def test_check_answer_numeric_accepts_comma_and_fraction() -> None:
    template = parse_template(numeric_raw())
    instance = instantiate(template, random.Random(1))
    assert instance.numeric_answer is not None
    as_comma = f"{instance.numeric_answer:.3f}".replace(".", ",")
    assert check_answer(instance, as_comma).correct
    assert not check_answer(instance, str(instance.numeric_answer + 1)).correct


def test_check_answer_mcq_reports_misconception() -> None:
    template = parse_template(mcq_raw())
    assert isinstance(template, McqTemplate)
    instance = instantiate(template, random.Random(3))
    wrong = check_answer(instance, "b")
    assert not wrong.correct
    assert wrong.misconception == "fractions.bigger_denominator"
    assert check_answer(instance, "a").correct


def test_check_answer_mcq_rejects_unknown_option() -> None:
    instance = instantiate(parse_template(mcq_raw()), random.Random(3))
    with pytest.raises(InvalidInputError):
        check_answer(instance, "zzz")


def test_to_public_hides_solution() -> None:
    instance = instantiate(parse_template(mcq_raw()), random.Random(3))
    public = to_public(instance).model_dump()
    assert "correct" not in str(public)
    assert "misconception" not in str(public)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("3/4", 0.75), ("1,5", 1.5), (" -2 ", -2.0), ("1'000", 1000.0), (".5", 0.5)],
)
def test_parse_numeric_answer_accepts_common_formats(text: str, expected: float) -> None:
    assert parse_numeric_answer(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["abc", "1/0", "", "2+2"])
def test_parse_numeric_answer_rejects_invalid_input(text: str) -> None:
    with pytest.raises(InvalidInputError):
        parse_numeric_answer(text)


def test_format_number_uses_language_decimal_separator() -> None:
    assert format_number(0.5, Language.FR) == "0,5"
    assert format_number(0.5, Language.EN) == "0.5"
    assert format_number(3.0, Language.FR) == "3"
    assert format_number(1 / 3, Language.EN) == "0.3333"
