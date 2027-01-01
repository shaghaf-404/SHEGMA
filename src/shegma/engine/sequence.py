"""Sequence exploration.

Given a set of baseline scenarios, the :class:`SequenceExplorer` derives
*alternative* scenarios by changing one relevant condition at a time. This is
the counterfactual core of SHEGMA: rather than only running the flow as the
developer intended, it asks "what if a different identity performed this step?"
or "what if this authentication step were skipped?" and lets invariants judge
the result.

The explorer is intentionally conservative and deterministic. It does not
brute-force arbitrary permutations (which explodes combinatorially and produces
noise); it applies a small set of well-defined, security-relevant mutations.
Each derived scenario records how it was produced in its ``description`` so that
findings are explainable.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator

from shegma.models.scenario import Scenario, Step

logger = logging.getLogger("shegma.sequence")


class SequenceExplorer:
    """Derive counterfactual scenarios from declared baselines."""

    def __init__(self, identities: Iterable[str]) -> None:
        # Identities available to substitute in, excluding ``None`` (anonymous).
        self._identities = [i for i in identities]

    def derive(self, baseline: Scenario) -> Iterator[Scenario]:
        """Yield derived scenarios for a single baseline.

        Three mutation families are applied:

        1. **Identity substitution** -- for each step bound to an identity, swap
           in every *other* known identity. Surfaces access-control and IDOR
           style issues where another principal reaches a resource they should
           not.
        2. **Authentication drop** -- remove the identity from a single step,
           performing it anonymously. Surfaces missing authentication checks.
        3. **Step omission** -- drop a single non-final step. Surfaces flows that
           reach a protected state without a required precondition.
        """
        yield from self._identity_substitutions(baseline)
        yield from self._auth_drops(baseline)
        yield from self._step_omissions(baseline)

    def derive_all(self, baselines: Iterable[Scenario]) -> list[Scenario]:
        """Convenience wrapper returning all derivations as a list."""
        derived: list[Scenario] = []
        for baseline in baselines:
            derived.extend(self.derive(baseline))
        logger.debug("derived %d scenarios from baselines", len(derived))
        return derived

    # -- mutation families ----------------------------------------------------

    def _identity_substitutions(self, baseline: Scenario) -> Iterator[Scenario]:
        for index, step in enumerate(baseline.steps):
            if step.identity is None:
                continue
            for other in self._identities:
                if other == step.identity:
                    continue
                new_steps = _clone_steps(baseline.steps)
                new_steps[index] = Step(
                    operation=step.operation,
                    identity=other,
                    overrides=dict(step.overrides),
                    label=f"{step.label or step.operation} [as {other}]",
                )
                yield baseline.copy_with(
                    name=f"{baseline.name}::sub[{index}:{other}]",
                    steps=new_steps,
                    origin="derived",
                )

    def _auth_drops(self, baseline: Scenario) -> Iterator[Scenario]:
        for index, step in enumerate(baseline.steps):
            if step.identity is None:
                continue
            new_steps = _clone_steps(baseline.steps)
            new_steps[index] = Step(
                operation=step.operation,
                identity=None,
                overrides=dict(step.overrides),
                label=f"{step.label or step.operation} [anonymous]",
            )
            yield baseline.copy_with(
                name=f"{baseline.name}::noauth[{index}]",
                steps=new_steps,
                origin="derived",
            )

    def _step_omissions(self, baseline: Scenario) -> Iterator[Scenario]:
        # Omit a single non-final step; the final step is the observation point.
        if len(baseline.steps) < 2:
            return
        for index in range(len(baseline.steps) - 1):
            new_steps = _clone_steps(baseline.steps)
            omitted = new_steps.pop(index)
            yield baseline.copy_with(
                name=f"{baseline.name}::omit[{index}:{omitted.operation}]",
                steps=new_steps,
                origin="derived",
            )


def _clone_steps(steps: list[Step]) -> list[Step]:
    return [
        Step(
            operation=s.operation,
            identity=s.identity,
            overrides=dict(s.overrides),
            label=s.label,
        )
        for s in steps
    ]
