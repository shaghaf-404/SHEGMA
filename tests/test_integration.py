"""End-to-end integration test against the bundled vulnerable lab app.

The lab app is started in a background thread on an ephemeral port, then a full
SHEGMA run is executed against it. The test asserts that SHEGMA surfaces the two
intentional access-control bugs (IDOR and privilege-boundary bypass) and does so
with confirmed confidence where a marker is available.
"""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest

requests = pytest.importorskip("requests")
# Import the lab app from the examples directory.
import importlib.util  # noqa: E402

from werkzeug.serving import make_server  # noqa: E402

from shegma.config import parse_spec  # noqa: E402
from shegma.engine.detector import Detector, Runner  # noqa: E402
from shegma.engine.executor import HttpExecutor  # noqa: E402
from shegma.engine.planner import build_plan  # noqa: E402

_APP_PATH = Path(__file__).resolve().parents[1] / "examples" / "vulnerable_lab" / "app.py"


def _load_app():
    spec = importlib.util.spec_from_file_location("lab_app", _APP_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module.create_app()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def live_target():
    app = _load_app()
    port = _free_port()
    server = make_server("127.0.0.1", port, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    # Wait for readiness.
    base = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            requests.post(f"{base}/api/login", json={}, timeout=1)
            break
        except requests.RequestException:
            time.sleep(0.05)
    yield base
    server.shutdown()
    thread.join(timeout=2)


def _spec_for(base: str) -> dict:
    return {
        "spec_version": 1,
        "target": base,
        "identities": {
            "alice": {"role": "user", "auth": {"token_var": "alice_token"}},
            "bob": {"role": "user", "auth": {"token_var": "bob_token"}},
        },
        "operations": [
            {
                "name": "login_alice",
                "method": "POST",
                "path": "/api/login",
                "json_body": {"username": "alice", "password": "alice-pw"},
                "captures": [{"name": "alice_token", "expression": "token"}],
            },
            {
                "name": "login_bob",
                "method": "POST",
                "path": "/api/login",
                "json_body": {"username": "bob", "password": "bob-pw"},
                "captures": [{"name": "bob_token", "expression": "token"}],
            },
            {"name": "read_bob_note", "method": "GET", "path": "/api/notes/2"},
            {"name": "admin_users", "method": "GET", "path": "/api/admin/users"},
        ],
        "scenarios": [
            {
                "name": "read_own_note",
                "steps": [
                    {"operation": "login_bob", "label": "login bob"},
                    {"operation": "login_alice", "label": "login alice"},
                    {"operation": "read_bob_note", "identity": "bob", "label": "read2"},
                ],
            },
            {
                "name": "admin_listing",
                "steps": [
                    {"operation": "login_alice", "label": "login alice"},
                    {"operation": "admin_users", "identity": "alice", "label": "admin"},
                ],
            },
        ],
        "invariants": [
            {"type": "ownership-enforced", "owner_marker": "BOB_SECRET"},
            {"type": "privilege-boundary", "privileged_path_fragment": "/api/admin/"},
        ],
    }


def test_full_run_detects_intentional_bugs(live_target: str) -> None:
    spec = parse_spec(_spec_for(live_target))
    detector = Detector(spec.invariants)
    plan = build_plan(spec)
    with HttpExecutor(spec.target, timeout=5) as executor:
        runner = Runner(
            executor, spec.operations, spec.identities, detector, explore=False
        )
        result = runner.run_scenarios(plan.scenarios)

    invariants_hit = {f.invariant for f in result.findings}
    assert "ownership-enforced" in invariants_hit
    assert "privilege-boundary" in invariants_hit

    # The IDOR finding should be confirmed because bob's secret leaked to alice.
    idor = [f for f in result.findings if f.invariant == "ownership-enforced"]
    assert any(f.confidence.value == "confirmed" for f in idor)
    assert result.scenarios_run == plan.scenario_count
    assert result.requests_sent == plan.request_count
