"""Structured logging configuration.

A single helper so the CLI and library share one logging setup. Logging is kept
plain (no third-party dependency) but structured enough to be useful: a level, a
logger name and the message. Reconfiguration replaces only SHEGMA's managed
handler so repeated CLI calls cannot retain a closed stream or add duplicates.
"""

from __future__ import annotations

import logging
import sys

_HANDLER: logging.StreamHandler | None = None


def configure(level: str = "INFO") -> None:
    """Configure the ``shegma`` logger hierarchy for the current stderr."""
    global _HANDLER

    root = logging.getLogger("shegma")
    if _HANDLER is not None and _HANDLER in root.handlers:
        root.removeHandler(_HANDLER)

    handler = logging.StreamHandler(stream=sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(levelname)-7s %(name)s: %(message)s")
    )
    root.addHandler(handler)
    root.setLevel(level.upper())
    root.propagate = False
    _HANDLER = handler
