"""Unit tests for the sequence explorer."""

from __future__ import annotations

from shegma.engine.sequence import SequenceExplorer
from shegma.models.scenario import Scenario, Step


def _baseline() -> Scenario:
    return Scenario(
        name="base",
        steps=[
            Step(operation="login", identity="alice", label="login"),
            Step(operation="read", identity="alice", label="read"),
        ],
    )


def test_identity_substitution_swaps_other_identities() -> None:
    explorer = SequenceExplorer(["alice", "bob"])
    derived = list(explorer._identity_substitutions(_baseline()))
    # Two steps bound to alice, one other identity (bob) each -> 2 derivations.
    assert len(derived) == 2
    for scenario in derived:
        assert scenario.origin == "derived"
        assert any(s.identity == "bob" for s in scenario.steps)


def test_auth_drop_makes_step_anonymous() -> None:
    explorer = SequenceExplorer(["alice", "bob"])
    derived = list(explorer._auth_drops(_baseline()))
    assert len(derived) == 2
    assert all(
        any(s.identity is None for s in scenario.steps) for scenario in derived
    )


def test_step_omission_removes_one_non_final_step() -> None:
    explorer = SequenceExplorer(["alice"])
    derived = list(explorer._step_omissions(_baseline()))
    # Only the first (non-final) step may be omitted.
    assert len(derived) == 1
    assert len(derived[0].steps) == 1


def test_derive_all_counts() -> None:
    explorer = SequenceExplorer(["alice", "bob"])
    derived = explorer.derive_all([_baseline()])
    # 2 substitutions + 2 auth-drops + 1 omission.
    assert len(derived) == 5
