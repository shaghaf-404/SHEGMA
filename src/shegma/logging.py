"""Structured logging configuration.

A single helper so the CLI and library share one logging setup. Logging is kept
plain (no third-party dependency) but structured enough to be useful: a level, a
logger name and the message. Call :func:`configure` once at process start.
"""

from __future__ import annotations

import logging
import sys

_CONFIGURED = False


def configure(level: str = "INFO") -> None:
    """Configure the ``shegma`` logger hierarchy.

    Safe to call multiple times; only the first call installs a handler.
    """
    global _CONFIGURED
    if _CONFIGURED:
        logging.getLogger("shegma").setLevel(level.upper())
        return

    handler = logging.StreamHandler(stream=sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(levelname)-7s %(name)s: %(message)s")
    )
    root = logging.getLogger("shegma")
    root.addHandler(handler)
    root.setLevel(level.upper())
    root.propagate = False
    _CONFIGURED = True
