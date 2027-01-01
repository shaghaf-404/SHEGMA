"""Regression tests for CLI safety, branding, and planning behaviour."""

from __future__ import annotations

import io
import json
from pathlib import Path

import yaml

import shegma.cli as cli
from shegma.engine.detector import RunResult


def _write_spec(
    tmp_path: Path, target: str = "http://127.0.0.1:5000"
) -> Path:
    data = {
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
    path = tmp_path / "shegma.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


class _ForbiddenExecutor:
    def __init__(self, *args, **kwargs) -> None:
        raise AssertionError("HTTP executor must not be constructed")


class _TTY(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_bare_invocation_prints_branded_help_and_succeeds(capsys) -> None:
    assert cli.main([]) == cli.EXIT_OK
    captured = capsys.readouterr()

    assert "SHEGMA" in captured.out
    assert cli._TAGLINE in captured.out
    assert cli._BANNER_ASCII in captured.out
    assert cli._BANNER_UNICODE not in captured.out
    assert "usage: shegma" in captured.out
    assert "plan" in captured.out
    assert captured.err == ""


def test_no_banner_keeps_help_available(capsys) -> None:
    assert cli.main(["--no-banner"]) == cli.EXIT_OK
    captured = capsys.readouterr()

    assert "usage: shegma" in captured.out
    assert cli._BANNER_UNICODE not in captured.out
    assert cli._BANNER_ASCII not in captured.out


def test_ascii_banner_fallback(capsys) -> None:
    assert cli.main(["--ascii"]) == cli.EXIT_OK
    captured = capsys.readouterr()

    assert cli._BANNER_ASCII in captured.out
    assert "█" not in captured.out


def test_colour_policy_honours_no_color_and_explicit_controls(monkeypatch) -> None:
    stream = _TTY()
    monkeypatch.setenv("NO_COLOR", "1")

    assert cli._color_enabled("auto", stream) is False
    assert cli._color_enabled("always", stream) is True
    assert cli._color_enabled("never", stream) is False


def test_validate_reports_spec_version(tmp_path: Path, capsys) -> None:
    spec = _write_spec(tmp_path)

    assert cli.main(["validate", str(spec)]) == cli.EXIT_OK
    captured = capsys.readouterr()
    assert "spec version 1" in captured.out


def test_plan_json_is_offline_and_excludes_secrets(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    spec = _write_spec(tmp_path)
    monkeypatch.setattr(cli, "HttpExecutor", _ForbiddenExecutor)

    assert cli.main(["plan", str(spec), "--format", "json"]) == cli.EXIT_OK
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert payload["variant_count"] == 5
    assert payload["request_count"] == 11
    assert len(payload["plan_id"]) == 64
    assert "correct-horse" not in captured.out
    assert captured.err == ""


def test_run_budget_failure_happens_before_executor(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    spec = _write_spec(tmp_path)
    monkeypatch.setattr(cli, "HttpExecutor", _ForbiddenExecutor)

    exit_code = cli.main(
        [
            "run",
            str(spec),
            "--yes-i-have-authorization",
            "--max-variants",
            "1",
        ]
    )

    assert exit_code == cli.EXIT_ERROR
    captured = capsys.readouterr()
    assert "Variant budget exceeded" in captured.err


def test_run_authorization_precedes_spec_loading(capsys) -> None:
    assert cli.main(["run", "does-not-exist.yaml"]) == cli.EXIT_ERROR
    captured = capsys.readouterr()

    assert "Refusing to run without authorization" in captured.err
    assert "Specification not found" not in captured.err


def test_run_executes_exact_computed_plan(tmp_path: Path, capsys, monkeypatch) -> None:
    spec = _write_spec(tmp_path)
    observed: dict = {}

    class FakeExecutor:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            pass

    class FakeRunner:
        def __init__(
            self, executor, operations, identities, detector, *, explore: bool
        ) -> None:
            observed["explore"] = explore

        def run_scenarios(self, scenarios) -> RunResult:
            observed["names"] = [scenario.name for scenario in scenarios]
            return RunResult()

    monkeypatch.setattr(cli, "HttpExecutor", FakeExecutor)
    monkeypatch.setattr(cli, "Runner", FakeRunner)

    exit_code = cli.main(
        ["run", str(spec), "--yes-i-have-authorization", "--format", "json"]
    )

    assert exit_code == cli.EXIT_OK
    assert observed["explore"] is False
    assert len(observed["names"]) == 6
    assert len(set(observed["names"])) == 6
    json.loads(capsys.readouterr().out)


def test_plan_text_redacts_url_userinfo(tmp_path: Path, capsys) -> None:
    spec = _write_spec(tmp_path, "https://alice:topsecret@example.test/api")

    assert cli.main(["plan", str(spec)]) == cli.EXIT_OK
    captured = capsys.readouterr()

    assert "https://<redacted>@example.test/api" in captured.out
    assert "topsecret" not in captured.out
