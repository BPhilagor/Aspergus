"""Logging configuration."""

import logging
from typing import Final

LOG_FORMAT: Final[str] = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configure_logging(level: str) -> None:
    """Configure the root logger once for the whole process.

    Args:
        level: Name of the minimum log level, for example ``"INFO"``.
    """
    logging.basicConfig(level=level.upper(), format=LOG_FORMAT)
