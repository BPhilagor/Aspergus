import random
from typing import Any

import pytest

from app.models.user import Language
from app.schemas.exercise import McqTemplate, NumericTemplate
from app.services.exceptions import InvalidInputError
from app.services.exercise_engine import (
    TemplateError,
    check_answer,
    expected_answer,
    format_number,
    instantiate,
    normalize_text_answer,
    parse_numeric_answer,
    parse_template,
    to_public,
)
from tests.factories import mcq_raw, numeric_raw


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


def test_parse_template_rejects_expression_inside_placeholder_braces() -> None:
    with pytest.raises(TemplateError) as info:
        parse_template(numeric_raw(prompt="Calcule {a + b}."))
    assert "derived" in info.value.details[0].message
    raw = mcq_raw()
    raw["options"][1]["text"] = "{a + c}/{b + d}"
    raw["params"] = {name: {"kind": "int", "min": 1, "max": 9} for name in "abcd"}
    with pytest.raises(TemplateError):
        parse_template(raw)


def test_parse_template_accepts_braces_without_variables() -> None:
    template = parse_template(numeric_raw(prompt="Soit l'ensemble {1, 2, 3}. Calcule {a}."))
    assert isinstance(template, NumericTemplate)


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


def test_widget_bind_count_is_checked_per_kind() -> None:
    good = numeric_raw(widget={"kind": "fraction_bars", "bind": ["a", "b", "c", "d"]})
    assert parse_template(good).widget is not None
    with pytest.raises(TemplateError) as caught:
        parse_template(numeric_raw(widget={"kind": "number_line", "bind": ["a"]}))
    assert "number_line binds 2, 3 variables, not 1" in str(caught.value.details)
    with pytest.raises(TemplateError):
        parse_template(numeric_raw(widget={"kind": "fraction_bars", "bind": ["a", "b", "c"]}))


def test_public_view_exposes_only_widget_values() -> None:
    plain = instantiate(parse_template(numeric_raw()), random.Random(3))
    assert to_public(plain).values == {}
    raw = numeric_raw(widget={"kind": "fraction_bars", "bind": ["a", "b"]})
    shown = to_public(instantiate(parse_template(raw), random.Random(3)))
    assert set(shown.values) == {"a", "b"}


def short_text_raw(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "type": "short_text",
        "skill": "geography.capitals",
        "difficulty": 1,
        "language": "fr",
        "prompt": "Quelle est la capitale de la Suisse ?",
        "accepted": ["Berne", "Bern"],
        "explanation": "La ville fédérale est Berne.",
    }
    return raw | overrides


def test_short_text_accepts_listed_answers_after_normalization() -> None:
    instance = instantiate(parse_template(short_text_raw()), random.Random(1))
    assert expected_answer(instance) == "Berne"
    for answer in ["Berne", "  berne. ", "BERN", "bern !"]:
        assert check_answer(instance, answer).correct, answer
    assert not check_answer(instance, "Genève").correct
    assert to_public(instance).options == []


def test_short_text_can_be_case_sensitive_and_parametric() -> None:
    raw = short_text_raw(
        prompt="Écris le symbole de l'élément {n}.",
        params={"n": {"kind": "choice", "values": [1]}},
        accepted=["H"],
        case_sensitive=True,
    )
    instance = instantiate(parse_template(raw), random.Random(1))
    assert check_answer(instance, "H").correct
    assert not check_answer(instance, "h").correct


def test_short_text_needs_an_accepted_answer() -> None:
    with pytest.raises(TemplateError):
        parse_template(short_text_raw(accepted=[]))
    with pytest.raises(TemplateError):
        parse_template(short_text_raw(accepted=["{unknown}"]))


def test_normalize_text_answer_keeps_accents() -> None:
    assert normalize_text_answer(" Où  est-il ? ", case_sensitive=False) == "où est-il"
    assert normalize_text_answer("ou", case_sensitive=False) != "où"
