"""SHEGMA -- stateful security-invariant testing for applications.

SHEGMA explores how an application's behaviour changes across sequences of
operations and application states, and checks whether explicit security
invariants continue to hold. It is intended for authorized security testing and
controlled research only.

Public API re-exports the most commonly used building blocks so that the package
can be driven programmatically as well as from the command line.
"""

from __future__ import annotations

__version__ = "0.1.0"

from shegma.engine.detector import Detector, Runner, RunResult
from shegma.engine.executor import HttpExecutor
from shegma.engine.sequence import SequenceExplorer
from shegma.models import (
    Confidence,
    Context,
    Evidence,
    Finding,
    Identity,
    Operation,
    Scenario,
    SecurityInvariant,
    Severity,
    Step,
)

__all__ = [
    "Confidence",
    "Context",
    "Detector",
    "Evidence",
    "Finding",
    "HttpExecutor",
    "Identity",
    "Operation",
    "RunResult",
    "Runner",
    "Scenario",
    "SecurityInvariant",
    "SequenceExplorer",
    "Severity",
    "Step",
    "__version__",
]
