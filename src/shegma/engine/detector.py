"""Violation detection and the orchestration runner.

Two responsibilities live here:

* :class:`Detector` -- applies a set of invariants to the evidence log of a
  single scenario run and collects findings.
* :class:`Runner` -- ties the pieces together: it runs baseline scenarios,
  derives counterfactual scenarios via the :class:`SequenceExplorer`, executes
  every scenario with the :class:`HttpExecutor`, and runs the detector over each
  resulting evidence log.

The runner is where "stateful" testing actually happens end to end, but it keeps
no global mutable state of its own beyond accumulated findings: each scenario is
executed with a fresh :class:`Context` so runs cannot contaminate one another.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from shegma.engine.executor import HttpExecutor
from shegma.engine.sequence import SequenceExplorer
from shegma.models.evidence import Evidence, Finding
from shegma.models.invariant import SecurityInvariant
from shegma.models.operation import Operation
from shegma.models.scenario import Context, Identity, Scenario

logger = logging.getLogger("shegma.detector")


class Detector:
    """Apply invariants to a completed scenario's evidence log."""

    def __init__(self, invariants: Sequence[SecurityInvariant]) -> None:
        self._invariants = list(invariants)

    @property
    def invariants(self) -> list[SecurityInvariant]:
        return list(self._invariants)

    def check(
        self, scenario_name: str, evidence_log: list[Evidence]
    ) -> list[Finding]:
        findings: list[Finding] = []
        for invariant in self._invariants:
            try:
                findings.extend(invariant.evaluate(scenario_name, evidence_log))
            except Exception:  # noqa: BLE001 - an invariant bug must not abort a run
                logger.exception("invariant %s raised during evaluation", invariant.name)
        return findings


class RunResult:
    """Aggregated output of a full run."""

    def __init__(self) -> None:
        self.findings: list[Finding] = []
        self.scenarios_run: int = 0
        self.requests_sent: int = 0
        self.evidence_by_scenario: dict[str, list[Evidence]] = {}

    def add(
        self,
        scenario: Scenario,
        evidence: list[Evidence],
        findings: list[Finding],
    ) -> None:
        self.scenarios_run += 1
        self.requests_sent += len(evidence)
        self.evidence_by_scenario[scenario.name] = evidence
        self.findings.extend(findings)


class Runner:
    """Orchestrate discovery, exploration, execution and detection."""

    def __init__(
        self,
        executor: HttpExecutor,
        operations: dict[str, Operation],
        identities: dict[str, Identity],
        detector: Detector,
        *,
        explore: bool = True,
    ) -> None:
        self._executor = executor
        self._operations = operations
        self._identities = identities
        self._detector = detector
        self._explore = explore
        self._explorer = SequenceExplorer(identities.keys())

    def run(self, baselines: Sequence[Scenario]) -> RunResult:
        """Expand and execute baselines using the legacy convenience API."""
        scenarios: list[Scenario] = list(baselines)
        if self._explore:
            scenarios.extend(self._explorer.derive_all(baselines))
        return self.run_scenarios(scenarios)

    def run_scenarios(self, scenarios: Sequence[Scenario]) -> RunResult:
        """Execute an already computed scenario sequence without re-expanding it."""
        result = RunResult()
        for scenario in scenarios:
            evidence = self._execute_scenario(scenario)
            findings = self._detector.check(scenario.name, evidence)
            result.add(scenario, evidence, findings)
            if findings:
                logger.info(
                    "scenario %s produced %d finding(s)", scenario.name, len(findings)
                )
        return result

    def _execute_scenario(self, scenario: Scenario) -> list[Evidence]:
        context = Context(identities=self._identities)
        evidence_log: list[Evidence] = []
        for step in scenario.steps:
            operation = self._operations.get(step.operation)
            if operation is None:
                logger.warning(
                    "scenario %s references unknown operation %r",
                    scenario.name,
                    step.operation,
                )
                continue
            evidence = self._executor.execute(operation, step, context)
            evidence_log.append(evidence)
        return evidence_log
