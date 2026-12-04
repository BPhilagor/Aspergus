"""Privacy layer applied to every text sent to a model (PRIV-01, PRIV-02, D-15).

Student names are replaced with stable pseudonyms such as ``Student_3``;
emails and phone numbers are removed. The mapping stays on our server so the
UI can re-identify pseudonyms in model answers.
"""

import re
from collections.abc import Mapping
from typing import Final

EMAIL_PATTERN: Final[re.Pattern[str]] = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# International or Swiss-style numbers: +41 79 123 45 67, 079 123 45 67, 0791234567.
PHONE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?<!\w)(\+\d{1,3}[\s./-]?)?\(?0?\d{2}\)?(?:[\s./-]?\d{2,3}){3,4}(?!\w)"
)
EMAIL_PLACEHOLDER: Final[str] = "[email]"
PHONE_PLACEHOLDER: Final[str] = "[phone]"
PSEUDONYM_PREFIX: Final[str] = "Student_"
MIN_NAME_LENGTH: Final[int] = 2


def pseudonym_for(user_id: int) -> str:
    """Return the stable pseudonym of a student.

    Args:
        user_id: Database identifier of the student.

    Returns:
        A pseudonym such as ``Student_12``.
    """
    return f"{PSEUDONYM_PREFIX}{user_id}"


class Pseudonymizer:
    """Replaces known names and removes contact details from texts.

    Args:
        names: Real display names mapped to their pseudonyms. Each name and
            each of its words (first name, last name) is replaced.
    """

    def __init__(self, names: Mapping[str, str]) -> None:
        """Build the replacement table from display names to pseudonyms."""
        self._to_pseudonym = _expand_names(names)
        self._to_name = {pseudonym: name for name, pseudonym in names.items()}
        alternatives = sorted(self._to_pseudonym, key=len, reverse=True)
        self._pattern = (
            re.compile(
                r"\b(" + "|".join(re.escape(a) for a in alternatives) + r")\b", re.IGNORECASE
            )
            if alternatives
            else None
        )

    def sanitize(self, text: str) -> str:
        """Pseudonymize names and remove emails and phone numbers.

        Args:
            text: Text that may contain personal data.

        Returns:
            The text safe to send to a model.
        """
        text = EMAIL_PATTERN.sub(EMAIL_PLACEHOLDER, text)
        text = PHONE_PATTERN.sub(PHONE_PLACEHOLDER, text)
        if self._pattern is None:
            return text
        return self._pattern.sub(lambda m: self._to_pseudonym[m.group(0).casefold()], text)

    def reidentify(self, text: str) -> str:
        """Replace pseudonyms with real names, for display in our UI only.

        Args:
            text: Model output that may contain pseudonyms.

        Returns:
            The text with real display names.
        """
        for pseudonym, name in self._to_name.items():
            text = re.sub(rf"\b{re.escape(pseudonym)}\b", name, text)
        return text


def _expand_names(names: Mapping[str, str]) -> dict[str, str]:
    """Map each full name and each of its words (case-folded) to its pseudonym.

    Args:
        names: Display names mapped to pseudonyms.

    Returns:
        Case-folded name variants mapped to pseudonyms.
    """
    table: dict[str, str] = {}
    for name, pseudonym in names.items():
        for variant in [name, *name.split()]:
            if len(variant) >= MIN_NAME_LENGTH:
                table[variant.casefold()] = pseudonym
    return table
