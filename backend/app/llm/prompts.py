"""Loads versioned prompt templates from `app/llm/prompts/` (section 7 of the rules).

Each prompt file starts with a front matter block holding at least its
``version``. Placeholders use ``{name}`` and are filled with `Prompt.render`.
"""

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Final

PROMPTS_DIR: Final[Path] = Path(__file__).parent / "prompts"
FRONT_MATTER: Final[re.Pattern[str]] = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.DOTALL)
PLACEHOLDER: Final[re.Pattern[str]] = re.compile(r"\{([a-z_]+)\}")


@dataclass(frozen=True)
class Prompt:
    """A prompt template and its version, logged with LLM feedback (FB-02)."""

    name: str
    version: int
    template: str

    def render(self, **values: str) -> str:
        """Fill the ``{name}`` placeholders.

        Unlike `str.format`, braces in values are kept as is and attribute
        access is impossible.

        Args:
            **values: Text for every placeholder of the template.

        Returns:
            The rendered prompt.

        Raises:
            KeyError: If a placeholder has no value.
        """
        return PLACEHOLDER.sub(lambda match: values[match.group(1)], self.template).strip()

    @property
    def label(self) -> str:
        """Return ``name@version``, recorded with every generated output."""
        return f"{self.name}@{self.version}"


@cache
def load_prompt(name: str) -> Prompt:
    """Read and parse a prompt file once.

    Args:
        name: File name without the ``.md`` extension.

    Returns:
        The prompt.

    Raises:
        ValueError: If the file has no front matter with a version.
    """
    text = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    match = FRONT_MATTER.match(text)
    if match is None:
        raise ValueError(f"Prompt '{name}' has no front matter")
    fields = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    if "version" not in fields:
        raise ValueError(f"Prompt '{name}' has no version")
    return Prompt(name=name, version=int(fields["version"]), template=match.group(2))


@cache
def load_prompt_asset(filename: str) -> str:
    """Read a raw text file inserted into prompts, such as a format reference.

    Assets are not templates: their braces are never treated as placeholders,
    so they can contain JSON examples. Insert them with `Prompt.render`.

    Args:
        filename: File name inside the prompts directory, with its extension.

    Returns:
        The file content.
    """
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8").strip()
