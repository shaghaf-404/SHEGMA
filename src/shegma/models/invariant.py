"""Security invariant model.

A :class:`SecurityInvariant` is an explicit, testable statement about behaviour
that must *always* hold, regardless of the operation sequence that led to it.
Invariants are evaluated by :mod:`shegma.engine.detector` against the evidence
log of a completed scenario run.

The base class defines the evaluation contract. Concrete, reusable invariants
live in :mod:`shegma.invariants.builtins`. Keeping the contract minimal makes it
straightforward to add project-specific invariants without touching the engine.
"""

from __future__ import annotations

import abc
from collections.abc import Iterable

from shegma.models.evidence import Evidence, Finding


class SecurityInvariant(abc.ABC):
    """Abstract base for all invariants.

    An invariant inspects the ordered :class:`Evidence` log for one scenario run
    and yields zero or more :class:`Finding` objects. Invariants must be free of
    side effects: they observe evidence, they do not issue requests. This keeps
    detection deterministic and replayable.
    """

    #: Stable identifier, unique across the loaded invariant set.
    name: str = "invariant"

    #: One-line human description, surfaced in reports.
    description: str = ""

    @abc.abstractmethod
    def evaluate(
        self, scenario_name: str, evidence_log: list[Evidence]
    ) -> Iterable[Finding]:
        """Inspect *evidence_log* and yield any violations found."""
        raise NotImplementedError

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return f"<{type(self).__name__} name={self.name!r}>"
