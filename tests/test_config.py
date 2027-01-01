"""Unit tests for specification parsing and validation."""

from __future__ import annotations

import pytest

from shegma.config import SpecError, parse_spec


def _minimal() -> dict:
    return {
        "target": "http://127.0.0.1:5000",
        "identities": {"alice": {"role": "user", "auth": {"token_var": "t"}}},
        "operations": [
            {"name": "login", "method": "POST", "path": "/login"},
            {"name": "read", "method": "GET", "path": "/notes/1"},
        ],
        "scenarios": [
            {
                "name": "base",
                "steps": [
                    {"operation": "login"},
                    {"operation": "read", "identity": "alice"},
                ],
            }
        ],
        "invariants": ["protected-requires-auth"],
    }


def test_parse_minimal_spec() -> None:
    spec = parse_spec(_minimal())
    assert spec.target.endswith(":5000")
    assert spec.spec_version == 1
    assert set(spec.operations) == {"login", "read"}
    assert len(spec.scenarios) == 1
    assert spec.invariants[0].name == "protected-requires-auth"


def test_missing_target_rejected() -> None:
    data = _minimal()
    del data["target"]
    with pytest.raises(SpecError):
        parse_spec(data)


def test_unknown_operation_in_scenario_rejected() -> None:
    data = _minimal()
    data["scenarios"][0]["steps"].append({"operation": "ghost"})
    with pytest.raises(SpecError):
        parse_spec(data)


def test_unknown_identity_rejected() -> None:
    data = _minimal()
    data["scenarios"][0]["steps"][1]["identity"] = "nobody"
    with pytest.raises(SpecError):
        parse_spec(data)


def test_unknown_invariant_rejected() -> None:
    data = _minimal()
    data["invariants"] = ["does-not-exist"]
    with pytest.raises(SpecError):
        parse_spec(data)


def test_duplicate_operation_rejected() -> None:
    data = _minimal()
    data["operations"].append({"name": "login", "method": "GET", "path": "/x"})
    with pytest.raises(SpecError):
        parse_spec(data)


def test_invariant_with_params() -> None:
    data = _minimal()
    data["invariants"] = [
        {"type": "privilege-boundary", "privileged_path_fragment": "/api/admin/"}
    ]
    spec = parse_spec(data)
    assert spec.invariants[0].name == "privilege-boundary"


def test_explicit_spec_version_is_accepted() -> None:
    data = _minimal()
    data["spec_version"] = 1
    assert parse_spec(data).spec_version == 1


def test_unsupported_spec_version_is_rejected() -> None:
    data = _minimal()
    data["spec_version"] = 2
    with pytest.raises(SpecError, match="Unsupported spec_version"):
        parse_spec(data)


def test_non_integer_spec_version_is_rejected() -> None:
    data = _minimal()
    data["spec_version"] = "1"
    with pytest.raises(SpecError, match="must be an integer"):
        parse_spec(data)
