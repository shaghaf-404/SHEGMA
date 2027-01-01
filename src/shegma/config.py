"""Specification loading and validation.

A SHEGMA *specification* is a YAML document that declares the target, the
identities, the operations, the baseline scenarios, and the invariants to apply.
This module parses such a document into typed model objects and constructs the
configured invariant instances. Keeping loading separate from the engine means a
specification can be validated (``shegma validate``) without touching a target.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from shegma.invariants.builtins import BUILTIN_INVARIANTS
from shegma.models.invariant import SecurityInvariant
from shegma.models.operation import Operation
from shegma.models.scenario import Identity, Scenario, Step

logger = logging.getLogger("shegma.config")

SPEC_VERSION = 1


class SpecError(ValueError):
    """Raised when a specification is structurally invalid."""


@dataclass(slots=True)
class Specification:
    """A fully parsed and validated SHEGMA specification."""

    target: str
    spec_version: int
    identities: dict[str, Identity]
    operations: dict[str, Operation]
    scenarios: list[Scenario]
    invariants: list[SecurityInvariant]
    options: dict[str, Any] = field(default_factory=dict)


def load_spec(path: str | Path) -> Specification:
    """Load and validate a specification from *path*."""
    path = Path(path)
    if not path.is_file():
        raise SpecError(f"Specification not found: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SpecError(f"Cannot read specification {path}: {exc}") from exc
    try:
        raw = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:  # pragma: no cover - passthrough
        raise SpecError(f"Invalid YAML in {path}: {exc}") from exc
    return parse_spec(raw)


def parse_spec(raw: dict[str, Any]) -> Specification:
    """Validate and build a :class:`Specification` from a mapping."""
    if not isinstance(raw, dict):
        raise SpecError("Specification root must be a mapping.")

    spec_version = raw.get("spec_version", SPEC_VERSION)
    if isinstance(spec_version, bool) or not isinstance(spec_version, int):
        raise SpecError("'spec_version' must be an integer.")
    if spec_version != SPEC_VERSION:
        raise SpecError(
            f"Unsupported spec_version {spec_version!r}; "
            f"this version supports only {SPEC_VERSION}."
        )

    target = raw.get("target")
    if not target or not isinstance(target, str):
        raise SpecError("Specification must define a string 'target'.")

    identities = _parse_identities(raw.get("identities", {}))
    operations = _parse_operations(raw.get("operations", []))
    scenarios = _parse_scenarios(raw.get("scenarios", []), operations, identities)
    invariants = _parse_invariants(raw.get("invariants", []))

    return Specification(
        target=target,
        spec_version=spec_version,
        identities=identities,
        operations=operations,
        scenarios=scenarios,
        invariants=invariants,
        options=dict(raw.get("options", {})),
    )


def _parse_identities(data: Any) -> dict[str, Identity]:
    if not isinstance(data, dict):
        raise SpecError("'identities' must be a mapping of name -> definition.")
    identities: dict[str, Identity] = {}
    for name, spec in data.items():
        spec = spec or {}
        identities[name] = Identity(
            name=name,
            role=spec.get("role", "anonymous"),
            auth=dict(spec.get("auth", {})),
        )
    return identities


def _parse_operations(data: Any) -> dict[str, Operation]:
    if not isinstance(data, list):
        raise SpecError("'operations' must be a list.")
    operations: dict[str, Operation] = {}
    for entry in data:
        if not isinstance(entry, dict):
            raise SpecError(f"Each operation must be a mapping, got {type(entry)}.")
        try:
            operation = Operation.from_dict(entry)
        except (KeyError, ValueError) as exc:
            raise SpecError(f"Invalid operation {entry!r}: {exc}") from exc
        if operation.name in operations:
            raise SpecError(f"Duplicate operation name: {operation.name!r}")
        operations[operation.name] = operation
    return operations


def _parse_scenarios(
    data: Any,
    operations: dict[str, Operation],
    identities: dict[str, Identity],
) -> list[Scenario]:
    if not isinstance(data, list):
        raise SpecError("'scenarios' must be a list.")
    scenarios: list[Scenario] = []
    for entry in data:
        if not isinstance(entry, dict) or "name" not in entry:
            raise SpecError("Each scenario needs at least a 'name'.")
        steps: list[Step] = []
        for raw_step in entry.get("steps", []):
            op_name = raw_step.get("operation")
            if op_name not in operations:
                raise SpecError(
                    f"Scenario {entry['name']!r} references unknown operation "
                    f"{op_name!r}."
                )
            identity = raw_step.get("identity")
            if identity is not None and identity not in identities:
                raise SpecError(
                    f"Scenario {entry['name']!r} references unknown identity "
                    f"{identity!r}."
                )
            steps.append(
                Step(
                    operation=op_name,
                    identity=identity,
                    overrides=dict(raw_step.get("overrides", {})),
                    label=raw_step.get("label", ""),
                )
            )
        scenarios.append(
            Scenario(
                name=entry["name"],
                steps=steps,
                description=entry.get("description", ""),
                origin="declared",
            )
        )
    return scenarios


def _parse_invariants(data: Any) -> list[SecurityInvariant]:
    if not isinstance(data, list):
        raise SpecError("'invariants' must be a list.")
    invariants: list[SecurityInvariant] = []
    for entry in data:
        name: str | None
        if isinstance(entry, str):
            name, params = entry, {}
        elif isinstance(entry, dict):
            name = entry.get("type")
            params = {k: v for k, v in entry.items() if k != "type"}
        else:
            raise SpecError(f"Invalid invariant entry: {entry!r}")
        if not isinstance(name, str):
            raise SpecError(f"Invariant entry needs a string 'type': {entry!r}")
        cls = BUILTIN_INVARIANTS.get(name)
        if cls is None:
            raise SpecError(
                f"Unknown invariant type {name!r}. "
                f"Available: {sorted(BUILTIN_INVARIANTS)}"
            )
        try:
            invariants.append(cls(**params))
        except TypeError as exc:
            raise SpecError(f"Invalid parameters for invariant {name!r}: {exc}") from exc
    return invariants
