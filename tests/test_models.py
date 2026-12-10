"""Unit tests for the core data models."""

from __future__ import annotations

import pytest

from shegma.models import Context, Identity, Operation
from shegma.models.operation import Capture


def test_operation_normalises_method() -> None:
    op = Operation(name="x", method="get", path="/a")
    assert op.method == "GET"


def test_operation_rejects_bad_method() -> None:
    with pytest.raises(ValueError):
        Operation(name="x", method="FETCH", path="/a")


def test_operation_rejects_relative_path() -> None:
    with pytest.raises(ValueError):
        Operation(name="x", method="GET", path="a")


def test_operation_from_dict_round_trip() -> None:
    op = Operation.from_dict(
        {
            "name": "login",
            "method": "POST",
            "path": "/login",
            "captures": [{"name": "token", "source": "json", "expression": "data.token"}],
            "expected_status": [200],
        }
    )
    assert op.name == "login"
    assert op.captures[0].name == "token"
    assert op.expected_status == (200,)


def test_capture_rejects_bad_source() -> None:
    with pytest.raises(ValueError):
        Capture(name="t", source="xml")


def test_context_resolves_placeholders() -> None:
    ctx = Context()
    ctx.set("id", 42)
    assert ctx.resolve("/notes/{id}") == "/notes/42"


def test_context_leaves_unknown_placeholders() -> None:
    ctx = Context()
    assert ctx.resolve("/notes/{missing}") == "/notes/{missing}"


def test_context_identities_isolated() -> None:
    ids = {"alice": Identity(name="alice", role="user")}
    ctx = Context(identities=ids)
    assert ctx.identities["alice"].role == "user"
