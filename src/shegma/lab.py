"""A loopback-only, intentionally vulnerable target for guided demonstrations.

The application in this module is deliberately insecure. It exists so that
SHEGMA can demonstrate counterfactual testing without sending traffic to an
external system. Never deploy it or bind it to a non-loopback interface.
"""

from __future__ import annotations

import secrets
import threading
import time
from typing import Any

import requests
from flask import Flask, jsonify, request
from werkzeug.serving import WSGIRequestHandler, make_server

from shegma.config import Specification, parse_spec
from shegma.engine.detector import Detector, Runner, RunResult
from shegma.engine.executor import HttpExecutor
from shegma.engine.planner import build_plan

LAB_MAX_VARIANTS = 25
LAB_MAX_REQUESTS = 100

_USERS = {
    "alice": {"password": "alice-pw", "role": "user"},
    "bob": {"password": "bob-pw", "role": "user"},
    "admin": {"password": "admin-pw", "role": "admin"},
}
_NOTES = {
    "1": {"owner": "alice", "title": "Alice private note", "body": "ALICE_SECRET"},
    "2": {"owner": "bob", "title": "Bob private note", "body": "BOB_SECRET"},
}


class LabError(RuntimeError):
    """Raised when the local demonstration target cannot be started safely."""


def create_app() -> Flask:
    """Create an isolated lab application with per-instance token state."""
    app = Flask(__name__)
    tokens: dict[str, str] = {}

    def authenticate() -> str | None:
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return None
        return tokens.get(header.split(" ", 1)[1])

    @app.post("/api/login")
    def login():
        data = request.get_json(silent=True) or {}
        user = _USERS.get(data.get("username", ""))
        if not user or user["password"] != data.get("password"):
            return jsonify({"error": "invalid credentials"}), 401
        token = secrets.token_hex(16)
        tokens[token] = data["username"]
        return jsonify({"token": token}), 200

    @app.get("/api/notes")
    def list_own_notes():
        """Return only the caller's notes; this endpoint is correctly scoped."""
        username = authenticate()
        if username is None:
            return jsonify({"error": "unauthorized"}), 401
        owned = [
            {"id": note_id, **{k: v for k, v in note.items() if k != "owner"}}
            for note_id, note in _NOTES.items()
            if note["owner"] == username
        ]
        return jsonify({"notes": owned}), 200

    @app.get("/api/notes/<note_id>")
    def get_note(note_id: str):
        """Deliberately omit the ownership check (broken object authorization)."""
        username = authenticate()
        if username is None:
            return jsonify({"error": "unauthorized"}), 401
        note = _NOTES.get(note_id)
        if note is None:
            return jsonify({"error": "not found"}), 404
        # A secure implementation would check note["owner"] == username here.
        return jsonify({"id": note_id, **note}), 200

    @app.get("/api/admin/users")
    def admin_users():
        """Deliberately omit the administrator role check."""
        username = authenticate()
        if username is None:
            return jsonify({"error": "unauthorized"}), 401
        # A secure implementation would check the caller's role here.
        return jsonify({"users": list(_USERS)}), 200

    return app


def build_lab_spec(target: str) -> Specification:
    """Build the version-1 specification used by the guided demonstration."""
    definition: dict[str, Any] = {
        "spec_version": 1,
        "target": target,
        "options": {"description": "Built-in loopback-only vulnerable lab."},
        "identities": {
            "alice": {
                "role": "user",
                "auth": {"token_var": "alice_token", "scheme": "Bearer"},
            },
            "bob": {
                "role": "user",
                "auth": {"token_var": "bob_token", "scheme": "Bearer"},
            },
        },
        "operations": [
            {
                "name": "login_alice",
                "method": "POST",
                "path": "/api/login",
                "json_body": {"username": "alice", "password": "alice-pw"},
                "captures": [
                    {"name": "alice_token", "source": "json", "expression": "token"}
                ],
                "expected_status": [200],
            },
            {
                "name": "login_bob",
                "method": "POST",
                "path": "/api/login",
                "json_body": {"username": "bob", "password": "bob-pw"},
                "captures": [
                    {"name": "bob_token", "source": "json", "expression": "token"}
                ],
                "expected_status": [200],
            },
            {
                "name": "read_bob_note",
                "method": "GET",
                "path": "/api/notes/2",
                "requires_identity": "bob",
                "expected_status": [200],
            },
            {
                "name": "list_admin_users",
                "method": "GET",
                "path": "/api/admin/users",
                "requires_identity": "admin",
                "expected_status": [200],
            },
        ],
        "scenarios": [
            {
                "name": "read_own_note",
                "description": "Bob authenticates and reads his own note.",
                "steps": [
                    {"operation": "login_bob", "label": "login as bob"},
                    {"operation": "login_alice", "label": "login as alice"},
                    {
                        "operation": "read_bob_note",
                        "identity": "bob",
                        "label": "bob reads note 2",
                    },
                ],
            },
            {
                "name": "admin_listing",
                "description": "A user attempts to reach an admin-only listing.",
                "steps": [
                    {"operation": "login_alice", "label": "login as alice"},
                    {
                        "operation": "list_admin_users",
                        "identity": "alice",
                        "label": "alice hits admin users",
                    },
                ],
            },
        ],
        "invariants": [
            {"type": "protected-requires-auth"},
            {"type": "ownership-enforced", "owner_marker": "BOB_SECRET"},
            {
                "type": "privilege-boundary",
                "privileged_path_fragment": "/api/admin/",
            },
        ],
    }
    return parse_spec(definition)


class _QuietRequestHandler(WSGIRequestHandler):
    """Keep demonstration output focused on findings, not HTTP access logs."""

    def log(self, type: str, message: str, *args: Any) -> None:
        """Suppress Werkzeug's per-request stderr logging."""


def _wait_until_ready(target: str, thread: threading.Thread, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    with requests.Session() as session:
        # A configured proxy must never receive this loopback-only traffic.
        session.trust_env = False
        while time.monotonic() < deadline:
            if not thread.is_alive():
                raise LabError("The lab server stopped during startup.")
            try:
                response = session.post(
                    f"{target}/api/login",
                    json={},
                    timeout=min(0.2, max(0.01, deadline - time.monotonic())),
                )
                response.close()
                return
            except requests.RequestException:
                time.sleep(0.02)
    raise LabError(f"The lab server was not ready within {timeout:g} seconds.")

def run_lab(port: int = 0, timeout: float = 5.0) -> tuple[RunResult, str]:
    """Run the bounded demonstration and stop its loopback server before returning.

    Port zero selects an ephemeral port. There is intentionally no target or bind
    host parameter: this function can only exercise the application created here.
    """
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise LabError("Lab port must be an integer between 0 and 65535.")
    if timeout <= 0:
        raise LabError("Lab timeout must be greater than zero.")

    try:
        server = make_server(
            "127.0.0.1",
            port,
            create_app(),
            request_handler=_QuietRequestHandler,
        )
    except OSError as exc:
        raise LabError(f"Could not bind the loopback lab server: {exc}") from exc

    actual_port = server.socket.getsockname()[1]
    target = f"http://127.0.0.1:{actual_port}"
    thread = threading.Thread(
        target=server.serve_forever,
        name="shegma-guided-lab",
        daemon=True,
    )
    started = False
    try:
        thread.start()
        started = True
        _wait_until_ready(target, thread, timeout)
        spec = build_lab_spec(target)
        plan = build_plan(
            spec,
            max_variants=LAB_MAX_VARIANTS,
            max_requests=LAB_MAX_REQUESTS,
        )
        detector = Detector(spec.invariants)
        with HttpExecutor(
            spec.target, timeout=timeout, trust_env=False
        ) as executor:
            runner = Runner(
                executor,
                spec.operations,
                spec.identities,
                detector,
                explore=False,
            )
            result = runner.run_scenarios(plan.scenarios)
        return result, target
    finally:
        if started:
            server.shutdown()
            thread.join(timeout=max(1.0, timeout))
        server.server_close()
        if thread.is_alive():
            raise LabError("The lab server did not stop cleanly.")
