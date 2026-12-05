"""Language guess of short texts, shared by the benchmark and the assistant."""

import re
from typing import Final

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


def detect_language(text: str) -> str:
    """Guess the language of a short text by counting frequent short words.

    A heuristic: the word lists overlap (Italian and Romansh), so ties return
    `UNKNOWN_LANGUAGE`. Used to score benchmark replies and to answer a user in
    the language of their message.

    Args:
        text: Text to classify.

    Returns:
        A language code of `STOPWORDS`, or `UNKNOWN_LANGUAGE`.
    """
    words = [word.lower() for word in WORD_PATTERN.findall(text)]
    scores = {code: sum(word in vocab for word in words) for code, vocab in STOPWORDS.items()}
    ranked = sorted(scores.values(), reverse=True)
    if not ranked[0] or ranked[0] == ranked[1]:
        return UNKNOWN_LANGUAGE
    return max(scores, key=lambda code: scores[code])
