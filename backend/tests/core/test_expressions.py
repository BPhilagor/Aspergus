import pytest

from app.core.expressions import ExpressionError, evaluate, is_truthy, referenced_names


def test_evaluate_computes_arithmetic_with_variables() -> None:
    assert evaluate("a/b + c/d", {"a": 1, "b": 2, "c": 1, "d": 4}) == pytest.approx(0.75)


def test_evaluate_supports_whitelisted_functions() -> None:
    assert evaluate("lcm(a, b) + sqrt(16)", {"a": 4, "b": 6}) == 16


@pytest.mark.parametrize(
    "expression",
    ["__import__('os')", "open('x')", "a.__class__", "1/0", "'text'", "1 < 2"],
)
def test_evaluate_rejects_unsafe_or_non_numeric_expressions(expression: str) -> None:
    with pytest.raises(ExpressionError):
        evaluate(expression, {"a": 1})


def test_referenced_names_excludes_functions_and_constants() -> None:
    assert referenced_names("sqrt(a) * pi + b") == {"a", "b"}


def test_referenced_names_rejects_syntax_errors() -> None:
    with pytest.raises(ExpressionError):
        referenced_names("a +")


def test_is_truthy_evaluates_constraints() -> None:
    assert is_truthy("b != d", {"b": 2, "d": 3})
    assert not is_truthy("b != d", {"b": 3, "d": 3})
