"""Deterministic, side-effect-free execution planning.

The planner is the single place that expands baseline scenarios into their
counterfactual variants and calculates execution budgets. It never constructs an
executor or performs network I/O. The CLI executes the exact scenarios returned
by this module so a displayed plan and a live run cannot silently diverge.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from shegma.config import Specification
from shegma.engine.sequence import SequenceExplorer
from shegma.models.scenario import Scenario

PLAN_VERSION = 1
DEFAULT_MAX_VARIANTS = 100
DEFAULT_MAX_REQUESTS = 500

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
_MUTATION_MARKERS = (
    ("::sub[", "identity-substitution"),
    ("::noauth[", "authentication-drop"),
    ("::omit[", "step-omission"),
)


class PlanError(ValueError):
    """Raised when an execution plan is invalid or exceeds its budgets."""


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    """A bounded scenario list with a stable, content-derived identifier."""

    plan_id: str
    spec_version: int
    target: str
    identities: tuple[str, ...]
    scenarios: tuple[Scenario, ...]
    baseline_count: int
    variant_count: int
    request_count: int
    state_changing_requests: int
    mutation_counts: dict[str, int]
    explore: bool
    max_variants: int
    max_requests: int

    @property
    def scenario_count(self) -> int:
        """Return the total number of scenarios in the plan."""
        return len(self.scenarios)

    @property
    def display_target(self) -> str:
        """Return the target with URL userinfo removed for safe display."""
        return redact_url_userinfo(self.target)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe summary without request or credential material."""
        return {
            "plan_version": PLAN_VERSION,
            "plan_id": self.plan_id,
            "spec_version": self.spec_version,
            "target": self.display_target,
            "identities": list(self.identities),
            "explore": self.explore,
            "scenario_count": self.scenario_count,
            "baseline_count": self.baseline_count,
            "variant_count": self.variant_count,
            "request_count": self.request_count,
            "state_changing_requests": self.state_changing_requests,
            "mutation_counts": dict(self.mutation_counts),
            "budgets": {
                "max_variants": self.max_variants,
                "max_requests": self.max_requests,
            },
            "scenarios": [
                {
                    "name": scenario.name,
                    "origin": scenario.origin,
                    "requests": len(scenario.steps),
                    "mutation": _mutation_for(scenario),
                }
                for scenario in self.scenarios
            ],
        }


def build_plan(
    spec: Specification,
    *,
    explore: bool = True,
    max_variants: int = DEFAULT_MAX_VARIANTS,
    max_requests: int = DEFAULT_MAX_REQUESTS,
) -> ExecutionPlan:
    """Expand *spec* and return a bounded plan, or fail before any traffic."""
    _validate_budget("Variant budget", max_variants)
    _validate_budget("Request budget", max_requests)

    baselines = list(spec.scenarios)
    derived: list[Scenario] = []
    if explore:
        derived = SequenceExplorer(spec.identities.keys()).derive_all(baselines)

    if len(derived) > max_variants:
        raise PlanError(
            f"Variant budget exceeded: {len(derived)} variants derived, "
            f"limit is {max_variants}. Increase --max-variants or use "
            "--no-explore."
        )

    scenarios = tuple([*baselines, *derived])
    request_count = sum(len(scenario.steps) for scenario in scenarios)
    if request_count > max_requests:
        raise PlanError(
            f"Request budget exceeded: plan needs {request_count} requests, "
            f"limit is {max_requests}. Increase --max-requests, reduce the "
            "scope, or use --no-explore."
        )

    state_changing_requests = _count_state_changing(spec, scenarios)
    mutation_counts = {
        name: sum(1 for scenario in derived if _mutation_for(scenario) == name)
        for _, name in _MUTATION_MARKERS
    }
    identities = tuple(spec.identities.keys())
    plan_id = _plan_id(
        spec,
        scenarios=scenarios,
        identities=identities,
        explore=explore,
        max_variants=max_variants,
        max_requests=max_requests,
    )
    return ExecutionPlan(
        plan_id=plan_id,
        spec_version=spec.spec_version,
        target=spec.target,
        identities=identities,
        scenarios=scenarios,
        baseline_count=len(baselines),
        variant_count=len(derived),
        request_count=request_count,
        state_changing_requests=state_changing_requests,
        mutation_counts=mutation_counts,
        explore=explore,
        max_variants=max_variants,
        max_requests=max_requests,
    )


def _validate_budget(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise PlanError(f"{name} must be a positive integer.")


def _count_state_changing(
    spec: Specification, scenarios: tuple[Scenario, ...]
) -> int:
    count = 0
    for scenario in scenarios:
        for step in scenario.steps:
            operation = spec.operations.get(step.operation)
            if operation is None:
                raise PlanError(
                    f"Scenario {scenario.name!r} references unknown operation "
                    f"{step.operation!r}."
                )
            if operation.method.upper() not in _SAFE_METHODS:
                count += 1
    return count


def _mutation_for(scenario: Scenario) -> str | None:
    if scenario.origin != "derived":
        return None
    for marker, name in _MUTATION_MARKERS:
        if marker in scenario.name:
            return name
    return "unknown"


_SENSITIVE_KEYS = frozenset(
    {
        "api_key",
        "apikey",
        "auth",
        "authorization",
        "cookie",
        "credential",
        "credentials",
        "passwd",
        "password",
        "private_key",
        "secret",
        "session",
        "token",
    }
)


def redact_url_userinfo(url: str) -> str:
    """Remove URL username/password material from a display string."""
    try:
        parts = urlsplit(url)
        if parts.username is None and parts.password is None:
            return url
        hostname = parts.hostname or ""
        if ":" in hostname:
            hostname = f"[{hostname}]"
        port = f":{parts.port}" if parts.port is not None else ""
        netloc = f"<redacted>@{hostname}{port}"
        return urlunsplit(
            (parts.scheme, netloc, parts.path, parts.query, parts.fragment)
        )
    except ValueError:
        return "<redacted-target>"


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return normalized in _SENSITIVE_KEYS or normalized.endswith(
        ("_password", "_secret", "_token", "_api_key")
    )


def _safe_for_hash(value: Any) -> Any:
    """Return deterministic content with likely secret values replaced."""
    if isinstance(value, dict):
        return {
            str(key): (
                "<redacted>"
                if _is_sensitive_key(str(key))
                else _safe_for_hash(item)
            )
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
        }
    if isinstance(value, (list, tuple)):
        return [_safe_for_hash(item) for item in value]
    return value


def _auth_shape(auth: dict[str, Any]) -> dict[str, Any]:
    """Describe authentication configuration without hashing literal secrets."""
    return {
        str(key): (
            "<redacted>"
            if str(key).lower() in {"value", "password", "secret", "token"}
            else _safe_for_hash(item)
        )
        for key, item in sorted(auth.items(), key=lambda pair: str(pair[0]))
    }


def _plan_id(
    spec: Specification,
    *,
    scenarios: tuple[Scenario, ...],
    identities: tuple[str, ...],
    explore: bool,
    max_variants: int,
    max_requests: int,
) -> str:
    payload = {
        "plan_version": PLAN_VERSION,
        "spec_version": spec.spec_version,
        "target": redact_url_userinfo(spec.target),
        "identities": identities,
        "identity_definitions": [
            {
                "name": identity.name,
                "role": identity.role,
                "auth": _auth_shape(identity.auth),
            }
            for identity in sorted(
                spec.identities.values(), key=lambda identity: identity.name
            )
        ],
        "operations": [
            {
                "name": operation.name,
                "method": operation.method,
                "path": operation.path,
                "summary": operation.summary,
                "requires_identity": operation.requires_identity,
                "query": _safe_for_hash(operation.query),
                "headers": _safe_for_hash(operation.headers),
                "json_body": _safe_for_hash(operation.json_body),
                "captures": [
                    {
                        "name": capture.name,
                        "source": capture.source,
                        "expression": capture.expression,
                    }
                    for capture in operation.captures
                ],
                "expected_status": operation.expected_status,
                "tags": operation.tags,
            }
            for operation in sorted(
                spec.operations.values(), key=lambda operation: operation.name
            )
        ],
        "explore": explore,
        "max_variants": max_variants,
        "max_requests": max_requests,
        "scenarios": [
            {
                "name": scenario.name,
                "origin": scenario.origin,
                "description": scenario.description,
                "steps": [
                    {
                        "operation": step.operation,
                        "identity": step.identity,
                        "overrides": _safe_for_hash(step.overrides),
                        "label": step.label,
                    }
                    for step in scenario.steps
                ],
            }
            for scenario in scenarios
        ],
    }
    try:
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            default=str,
        )
    except (TypeError, ValueError) as exc:
        raise PlanError(f"Plan cannot be serialised deterministically: {exc}") from exc
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
