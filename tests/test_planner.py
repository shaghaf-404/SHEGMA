"""Tests for deterministic, bounded execution planning."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from shegma.config import parse_spec
from shegma.engine.planner import PlanError, build_plan


def _spec(target: str = "http://127.0.0.1:5000"):
    return parse_spec(
        {
            "spec_version": 1,
            "target": target,
            "identities": {
                "alice": {"role": "user"},
                "bob": {"role": "user"},
            },
            "operations": [
                {
                    "name": "login",
                    "method": "POST",
                    "path": "/login",
                    "json_body": {"password": "correct-horse"},
                },
                {"name": "read", "method": "GET", "path": "/notes/1"},
            ],
            "scenarios": [
                {
                    "name": "base",
                    "steps": [
                        {"operation": "login", "identity": "alice"},
                        {"operation": "read", "identity": "alice"},
                    ],
                }
            ],
            "invariants": ["ownership-enforced"],
        }
    )


def test_plan_expands_deterministically_and_counts_budgets() -> None:
    first = build_plan(_spec())
    second = build_plan(_spec())

    assert first.plan_id == second.plan_id
    assert len(first.plan_id) == 64
    assert first.baseline_count == 1
    assert first.variant_count == 5
    assert first.scenario_count == 6
    assert first.request_count == 11
    assert first.state_changing_requests == 5
    assert first.mutation_counts == {
        "identity-substitution": 2,
        "authentication-drop": 2,
        "step-omission": 1,
    }


def test_no_explore_returns_only_declared_scenarios() -> None:
    plan = build_plan(_spec(), explore=False)

    assert plan.scenario_count == 1
    assert plan.variant_count == 0
    assert plan.request_count == 2
    assert all(scenario.origin == "declared" for scenario in plan.scenarios)


def test_variant_budget_fails_before_returning_a_plan() -> None:
    with pytest.raises(PlanError, match="Variant budget exceeded"):
        build_plan(_spec(), max_variants=4)


def test_request_budget_fails_before_returning_a_plan() -> None:
    with pytest.raises(PlanError, match="Request budget exceeded"):
        build_plan(_spec(), max_requests=10)


@pytest.mark.parametrize(
    "options",
    [
        {"max_variants": 0},
        {"max_requests": 0},
        {"max_requests": True},
    ],
)
def test_budget_values_must_be_positive_integers(options: dict) -> None:
    with pytest.raises(PlanError, match="positive integer"):
        build_plan(_spec(), **options)


def test_json_summary_omits_request_and_credential_material() -> None:
    payload = build_plan(_spec()).to_dict()
    rendered = json.dumps(payload)

    assert "correct-horse" not in rendered
    assert "json_body" not in rendered
    assert "request_headers" not in rendered
    assert "steps" not in payload["scenarios"][0]
    assert payload["scenarios"][0]["requests"] == 2


def test_plan_id_covers_operation_definitions() -> None:
    original = build_plan(_spec()).plan_id
    changed = _spec()
    changed.operations["read"] = replace(
        changed.operations["read"], path="/notes/2"
    )

    assert build_plan(changed).plan_id != original


def test_url_userinfo_is_redacted_from_output_and_fingerprint() -> None:
    first = build_plan(_spec("https://alice:topsecret1@example.test/api"))
    second = build_plan(_spec("https://alice:topsecret2@example.test/api"))

    assert first.plan_id == second.plan_id
    assert first.display_target == "https://<redacted>@example.test/api"
    rendered = json.dumps(first.to_dict())
    assert "topsecret1" not in rendered
    assert "topsecret2" not in rendered
