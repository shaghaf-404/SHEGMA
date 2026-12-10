"""Core data models for SHEGMA.

This package contains the passive, serialisable data structures that the engine
operates on: operations, scenarios and their runtime context, security
invariants, and the evidence/finding records produced by a run.
"""

from shegma.models.evidence import (
    Confidence,
    Evidence,
    Finding,
    Severity,
)
from shegma.models.invariant import SecurityInvariant
from shegma.models.operation import Capture, Operation
from shegma.models.scenario import Context, Identity, Scenario, Step

__all__ = [
    "Capture",
    "Confidence",
    "Context",
    "Evidence",
    "Finding",
    "Identity",
    "Operation",
    "Scenario",
    "SecurityInvariant",
    "Severity",
    "Step",
]
