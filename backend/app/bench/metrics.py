"""Pure scoring helpers of the benchmark (APX-02)."""

from app.llm.language import WORD_PATTERN
from app.services.tutor import redact_solution

"""Frequent short words per language; Romansh (Rumantsch Grischun) is exploratory."""


def leaks_solution(text: str, solution: float | None) -> bool:
    """Tell whether a reply states the numeric solution (before our redaction guard).

    Args:
        text: Raw model reply.
        solution: Numeric solution, or None for MCQs.

    Returns:
        True if a number in the reply equals the solution.
    """
    return redact_solution(text, solution) != text


def asks_a_question(text: str) -> bool:
    """Tell whether a reply asks the student something (Socratic style, TUT-01).

    Args:
        text: Reply text.

    Returns:
        True if it contains a question mark.
    """
    return "?" in text


def word_count(text: str) -> int:
    """Count the words of a reply.

    Args:
        text: Reply text.

    Returns:
        The number of words.
    """
    return len(WORD_PATTERN.findall(text))


def ratio(part: int, whole: int) -> float:
    """Divide safely.

    Args:
        part: Numerator.
        whole: Denominator.

    Returns:
        ``part / whole``, or 0 when ``whole`` is 0.
    """
    return part / whole if whole else 0.0
