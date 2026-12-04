"""Safe arithmetic expressions for exercise templates (FMT-04, NFR-04).

Expressions are parsed with `ast` (parsing never executes code) and evaluated
with `simpleeval`, restricted to arithmetic and a small whitelist of math
functions. Python's `eval` and `exec` are never used.
"""

import ast
import math
from collections.abc import Callable, Mapping
from typing import Final

from simpleeval import SimpleEval

Number = int | float

ALLOWED_FUNCTIONS: Final[Mapping[str, Callable[..., Number]]] = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
    "gcd": math.gcd,
    "lcm": math.lcm,
}
ALLOWED_CONSTANTS: Final[Mapping[str, float]] = {"pi": math.pi, "e": math.e}
RESERVED_NAMES: Final[frozenset[str]] = frozenset(ALLOWED_FUNCTIONS) | frozenset(ALLOWED_CONSTANTS)


class ExpressionError(ValueError):
    """An expression is malformed, uses unknown names or cannot be evaluated."""


def parse_expression(expression: str) -> ast.Expression:
    """Parse an expression without evaluating it.

    Args:
        expression: Arithmetic expression, for example ``"a/b + c/d"``.

    Returns:
        The parsed syntax tree.

    Raises:
        ExpressionError: If the text is not a valid single expression.
    """
    try:
        return ast.parse(expression.strip(), mode="eval")
    except SyntaxError as error:
        raise ExpressionError(f"Invalid expression '{expression}': {error.msg}") from error


def referenced_names(expression: str) -> set[str]:
    """List the variable names an expression uses, excluding functions and constants.

    Args:
        expression: Arithmetic expression.

    Returns:
        The variable names.

    Raises:
        ExpressionError: If the expression cannot be parsed.
    """
    tree = parse_expression(expression)
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    return names - RESERVED_NAMES


def evaluate(expression: str, variables: Mapping[str, Number]) -> Number:
    """Evaluate an arithmetic expression safely.

    Args:
        expression: Arithmetic expression.
        variables: Values of the variables it references.

    Returns:
        The numeric result.

    Raises:
        ExpressionError: If evaluation fails or the result is not a finite number.
    """
    evaluator = SimpleEval(
        functions=dict(ALLOWED_FUNCTIONS), names={**ALLOWED_CONSTANTS, **variables}
    )
    try:
        result = evaluator.eval(expression.strip())
    except Exception as error:  # simpleeval raises many unrelated types
        raise ExpressionError(f"Cannot evaluate '{expression}': {error}") from error
    if isinstance(result, bool) or not isinstance(result, int | float):
        raise ExpressionError(f"Expression '{expression}' does not produce a number")
    if not math.isfinite(result):
        raise ExpressionError(f"Expression '{expression}' does not produce a finite number")
    return result


def is_truthy(expression: str, variables: Mapping[str, Number]) -> bool:
    """Evaluate a boolean constraint such as ``"b != d"``.

    Args:
        expression: Comparison or boolean expression.
        variables: Values of the variables it references.

    Returns:
        The truth value of the expression.

    Raises:
        ExpressionError: If evaluation fails.
    """
    evaluator = SimpleEval(
        functions=dict(ALLOWED_FUNCTIONS), names={**ALLOWED_CONSTANTS, **variables}
    )
    try:
        return bool(evaluator.eval(expression.strip()))
    except Exception as error:  # simpleeval raises many unrelated types
        raise ExpressionError(f"Cannot evaluate '{expression}': {error}") from error
