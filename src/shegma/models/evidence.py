"""Evidence and finding models.

These dataclasses are the record of *what actually happened* during a run. They
are deliberately serialisable (plain types only) so that findings can be written
to JSON and reproduced later. SHEGMA's value proposition rests on reproducible
evidence, so these records capture enough to replay a sequence by hand.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


@dataclass(slots=True)
class Evidence:
    """A single request/response exchange captured during execution.

    Only metadata and bodies that the operator supplied or the target returned
    are stored. Authorization headers are redacted by the executor before an
    ``Evidence`` object is constructed (see :mod:`shegma.engine.executor`).
    """

    step_label: str
    identity: str | None
    method: str
    url: str
    actor_role: str | None = None
    request_headers: dict[str, str] = field(default_factory=dict)
    request_body: Any = None
    status: int | None = None
    response_headers: dict[str, str] = field(default_factory=dict)
    response_body: Any = None
    error: str | None = None
    elapsed_ms: float = 0.0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_label": self.step_label,
            "identity": self.identity,
            "actor_role": self.actor_role,
            "method": self.method,
            "url": self.url,
            "request_headers": self.request_headers,
            "request_body": self.request_body,
            "status": self.status,
            "response_headers": self.response_headers,
            "response_body": self.response_body,
            "error": self.error,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "timestamp": self.timestamp,
        }


class Severity(str, Enum):
    """Qualitative severity for a finding. Not a risk score."""

    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Confidence(str, Enum):
    """How strongly the evidence supports the finding.

    ``CONFIRMED`` means SHEGMA both observed the violating behaviour and, where
    applicable, confirmed the control held for a counterfactual identity.
    ``TENTATIVE`` means a single observation without counterfactual support.
    """

    TENTATIVE = "tentative"
    CONFIRMED = "confirmed"


@dataclass(slots=True)
class Finding:
    """A potential or confirmed violation of a security invariant.

    Attributes:
        invariant: Name of the invariant that produced the finding.
        title: Short human-readable headline.
        description: What was observed and why it violates the invariant.
        severity: Qualitative severity.
        confidence: Strength of evidence.
        scenario: Name of the scenario in which the violation surfaced.
        evidence: The ordered evidence log supporting the finding.
        remediation: Optional guidance text.
    """

    invariant: str
    title: str
    description: str
    severity: Severity
    confidence: Confidence
    scenario: str
    evidence: list[Evidence] = field(default_factory=list)
    remediation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "invariant": self.invariant,
            "title": self.title,
            "description": self.description,
            "severity": self.severity.value,
            "confidence": self.confidence.value,
            "scenario": self.scenario,
            "remediation": self.remediation,
            "evidence": [e.to_dict() for e in self.evidence],
        }
