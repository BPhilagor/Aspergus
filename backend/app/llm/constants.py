"""Constants shared by the LLM agents."""

from typing import Final

from app.models.user import Language

LANGUAGE_NAMES: Final[dict[Language, str]] = {
    Language.FR: "French",
    Language.DE: "German",
    Language.IT: "Italian",
    Language.EN: "English",
}
"""English names of the languages, used inside prompts."""
