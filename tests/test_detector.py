"""Unit tests for invariants and the detector, using synthetic evidence."""

from __future__ import annotations

from shegma.engine.detector import Detector
from shegma.invariants.builtins import (
    OwnershipEnforced,
    PrivilegeBoundary,
    ProtectedRequiresAuth,
)
from shegma.models.evidence import Confidence, Evidence


def _ev(**kw) -> Evidence:
    base = dict(
        step_label="step",
        identity=None,
        method="GET",
        url="http://t/api/x",
        status=200,
    )
    base.update(kw)
    return Evidence(**base)


def test_protected_requires_auth_flags_anonymous_success() -> None:
    inv = ProtectedRequiresAuth()
    ev = _ev(step_label="read [anonymous]", identity=None, status=200)
    findings = list(inv.evaluate("s", [ev]))
    assert len(findings) == 1
    assert findings[0].invariant == "protected-requires-auth"


def test_protected_requires_auth_ignores_denied_anonymous() -> None:
    inv = ProtectedRequiresAuth()
    ev = _ev(step_label="read [anonymous]", identity=None, status=401)
    assert list(inv.evaluate("s", [ev])) == []


def test_ownership_tentative_without_marker() -> None:
    inv = OwnershipEnforced(owner_marker=None)
    ev = _ev(step_label="read [as alice]", identity="alice", status=200)
    findings = list(inv.evaluate("s", [ev]))
    assert len(findings) == 1
    assert findings[0].confidence == Confidence.TENTATIVE


def test_ownership_confirmed_with_marker_in_body() -> None:
    inv = OwnershipEnforced(owner_marker="BOB_SECRET")
    ev = _ev(
        step_label="read [as alice]",
        identity="alice",
        status=200,
        response_body={"body": "BOB_SECRET"},
    )
    findings = list(inv.evaluate("s", [ev]))
    assert len(findings) == 1
    assert findings[0].confidence == Confidence.CONFIRMED


def test_privilege_boundary_flags_non_privileged_success() -> None:
    inv = PrivilegeBoundary(privileged_path_fragment="/api/admin/")
    ev = _ev(
        step_label="hit admin",
        identity="alice",
        actor_role="user",
        url="http://t/api/admin/users",
        status=200,
    )
    findings = list(inv.evaluate("s", [ev]))
    assert len(findings) == 1
    assert findings[0].invariant == "privilege-boundary"


def test_privilege_boundary_allows_privileged_actor() -> None:
    inv = PrivilegeBoundary(privileged_path_fragment="/api/admin/")
    ev = _ev(
        step_label="hit admin",
        identity="admin",
        actor_role="admin",
        url="http://t/api/admin/users",
        status=200,
    )
    assert list(inv.evaluate("s", [ev])) == []


def test_detector_aggregates_and_survives_invariant_errors() -> None:
    class Boom(ProtectedRequiresAuth):
        name = "boom"

        def evaluate(self, scenario_name, evidence_log):  # type: ignore[override]
            raise RuntimeError("explode")

    detector = Detector([Boom(), ProtectedRequiresAuth()])
    ev = _ev(step_label="read [anonymous]", identity=None, status=200)
    # The failing invariant must not prevent the working one from reporting.
    findings = detector.check("s", [ev])
    assert len(findings) == 1
