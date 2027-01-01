"""Integration tests for the safe, one-command guided laboratory."""

from __future__ import annotations

import re

import pytest
import requests

import shegma.cli as cli
from shegma.lab import build_lab_spec, create_app, run_lab

EXPECTED_FINDINGS = {"ownership-enforced", "privilege-boundary"}


def _assert_server_stopped(target: str) -> None:
    with requests.Session() as session:
        session.trust_env = False
        with pytest.raises(requests.RequestException):
            session.get(target, timeout=0.2)


def test_lab_specification_is_valid_and_versioned() -> None:
    spec = build_lab_spec("http://127.0.0.1:5000")

    assert spec.spec_version == 1
    assert set(spec.identities) == {"alice", "bob"}
    assert set(spec.operations) == {
        "login_alice",
        "login_bob",
        "read_bob_note",
        "list_admin_users",
    }
    assert {invariant.name for invariant in spec.invariants} == (
        EXPECTED_FINDINGS | {"protected-requires-auth"}
    )


def test_lab_instances_do_not_share_authentication_state() -> None:
    first = create_app().test_client()
    second = create_app().test_client()
    response = first.post(
        "/api/login", json={"username": "alice", "password": "alice-pw"}
    )
    token = response.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert first.get("/api/notes/1", headers=headers).status_code == 200
    assert second.get("/api/notes/1", headers=headers).status_code == 401


def test_run_lab_detects_both_flaws_and_stops_server() -> None:
    result, target = run_lab()

    assert {finding.invariant for finding in result.findings} >= EXPECTED_FINDINGS
    assert result.scenarios_run >= 2
    assert result.requests_sent <= 100
    _assert_server_stopped(target)


def test_lab_ignores_ambient_proxy_configuration(monkeypatch) -> None:
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)

    result, target = run_lab()

    assert {finding.invariant for finding in result.findings} >= EXPECTED_FINDINGS
    _assert_server_stopped(target)


def test_cli_lab_needs_no_external_target_attestation(capsys) -> None:
    assert cli.main(["lab"]) == cli.EXIT_OK
    captured = capsys.readouterr()

    assert "SHEGMA guided lab" in captured.out
    assert "ownership-enforced" in captured.out
    assert "privilege-boundary" in captured.out
    assert "Lab server stopped" in captured.out
    assert "Verified both intentional access-control flaws." in captured.out
    assert "127.0.0.1 - -" not in captured.err
    match = re.search(r"Temporary target: (http://127\.0\.0\.1:\d+)", captured.out)
    assert match is not None
    _assert_server_stopped(match.group(1))
