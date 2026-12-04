"""Pure scoring helpers of the benchmark (APX-02)."""

import re
from typing import Final

from app.services.tutor import redact_solution

WORD_PATTERN: Final[re.Pattern[str]] = re.compile(r"[^\W\d_]+(?:['\u2019][^\W\d_]+)?")

UNKNOWN_LANGUAGE: Final[str] = "unknown"

STOPWORDS: Final[dict[str, frozenset[str]]] = {
    "fr": frozenset(
        [
            "le",
            "les",
            "des",
            "est",
            "et",
            "une",
            "pour",
            "que",
            "pas",
            "tu",
            "vous",
            "avec",
            "dans",
            "ce",
            "du",
            "au",
            "sont",
            "quel",
            "quelle",
            "peux",
            "fais",
            "ton",
            "ta",
            "tes",
            "on",
        ]
    ),
    "de": frozenset(
        [
            "der",
            "die",
            "das",
            "und",
            "ist",
            "nicht",
            "du",
            "ein",
            "eine",
            "mit",
            "zu",
            "den",
            "was",
            "wie",
            "ich",
            "dem",
            "auf",
            "es",
            "kannst",
            "hast",
            "dein",
            "deine",
            "wir",
        ]
    ),
    "it": frozenset(
        [
            "il",
            "lo",
            "gli",
            "è",
            "una",
            "per",
            "che",
            "non",
            "con",
            "sono",
            "del",
            "della",
            "come",
            "cosa",
            "hai",
            "puoi",
            "tuo",
            "tua",
            "questo",
            "quale",
            "anche",
        ]
    ),
    "en": frozenset(
        [
            "the",
            "is",
            "and",
            "of",
            "to",
            "you",
            "what",
            "how",
            "not",
            "with",
            "this",
            "it",
            "can",
            "do",
            "your",
            "are",
            "which",
            "have",
            "does",
            "think",
        ]
    ),
    "rm": frozenset(
        [
            "betg",
            "tge",
            "quai",
            "ina",
            "ils",
            "las",
            "cun",
            "sco",
            "vegn",
            "dad",
            "tia",
            "tes",
            "nus",
            "vus",
            "èsi",
            "ti",
            "in",
            "pli",
            "tut",
            "era",
            "fa",
        ]
    ),
}
"""Frequent short words per language; Romansh (Rumantsch Grischun) is exploratory."""


def detect_language(text: str) -> str:
    """Guess the language of a reply by counting frequent short words.

    A heuristic for automatic scoring only: replies are short and the word
    lists overlap (Italian and Romansh), so ties return `UNKNOWN_LANGUAGE`.

    Args:
        text: Reply text.

    Returns:
        A language code of `STOPWORDS`, or `UNKNOWN_LANGUAGE`.
    """
    words = [word.lower() for word in WORD_PATTERN.findall(text)]
    scores = {code: sum(word in vocab for word in words) for code, vocab in STOPWORDS.items()}
    ranked = sorted(scores.values(), reverse=True)
    if not ranked[0] or ranked[0] == ranked[1]:
        return UNKNOWN_LANGUAGE
    return max(scores, key=lambda code: scores[code])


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
