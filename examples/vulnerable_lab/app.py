"""Intentionally vulnerable lab application.

This Flask app exists **only** as a controlled target for SHEGMA. It deliberately
contains broken access-control bugs so the tool has something to find. Do not
deploy it, expose it to a network, or reuse its code. It binds to localhost by
default.

Deliberate bugs (so reviewers know what SHEGMA is expected to surface):

1. ``GET /api/notes/<id>`` performs **no ownership check** -- any authenticated
   user can read any note (IDOR / broken object-level authorization).
2. ``GET /api/admin/users`` performs **no role check** -- any authenticated user
   reaches an admin-only listing (privilege-boundary bypass).

A correctly implemented endpoint, ``GET /api/notes`` (list *own* notes), is
included so that true/false behaviour can be contrasted.
"""

from __future__ import annotations

import secrets

from flask import Flask, g, jsonify, request

app = Flask(__name__)

# In-memory fixtures. Tokens are issued at login and map to a user.
_USERS = {
    "alice": {"password": "alice-pw", "role": "user"},
    "bob": {"password": "bob-pw", "role": "user"},
    "admin": {"password": "admin-pw", "role": "admin"},
}
_NOTES = {
    "1": {"owner": "alice", "title": "Alice private note", "body": "ALICE_SECRET"},
    "2": {"owner": "bob", "title": "Bob private note", "body": "BOB_SECRET"},
}
_TOKENS: dict[str, str] = {}


def _authenticate() -> str | None:
    """Resolve the bearer token to a username, or ``None`` if unauthenticated."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    return _TOKENS.get(header.split(" ", 1)[1])


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    user = _USERS.get(data.get("username", ""))
    if not user or user["password"] != data.get("password"):
        return jsonify({"error": "invalid credentials"}), 401
    token = secrets.token_hex(16)
    _TOKENS[token] = data["username"]
    return jsonify({"token": token}), 200


@app.get("/api/notes")
def list_own_notes():
    """Correctly scoped: returns only the caller's notes."""
    username = _authenticate()
    if username is None:
        return jsonify({"error": "unauthorized"}), 401
    owned = [
        {"id": nid, **{k: v for k, v in note.items() if k != "owner"}}
        for nid, note in _NOTES.items()
        if note["owner"] == username
    ]
    return jsonify({"notes": owned}), 200


@app.get("/api/notes/<note_id>")
def get_note(note_id: str):
    """DELIBERATE BUG: no ownership check (IDOR)."""
    username = _authenticate()
    if username is None:
        return jsonify({"error": "unauthorized"}), 401
    note = _NOTES.get(note_id)
    if note is None:
        return jsonify({"error": "not found"}), 404
    # A correct implementation would verify note["owner"] == username here.
    return jsonify({"id": note_id, **note}), 200


@app.get("/api/admin/users")
def admin_users():
    """DELIBERATE BUG: authenticated but no role check (privilege bypass)."""
    username = _authenticate()
    if username is None:
        return jsonify({"error": "unauthorized"}), 401
    # A correct implementation would verify the caller's role is "admin".
    return jsonify({"users": list(_USERS.keys())}), 200


def create_app() -> Flask:
    return app


if __name__ == "__main__":  # pragma: no cover
    app.run(host="127.0.0.1", port=5000)
