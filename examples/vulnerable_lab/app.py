"""Compatibility entry point for the intentionally vulnerable SHEGMA lab.

Run this file directly only for local experimentation. Prefer 'shegma lab',
which chooses an ephemeral loopback port and always stops the server afterward.
Never deploy or expose this deliberately vulnerable application.
"""

from shegma.lab import create_app

app = create_app()

__all__ = ["app", "create_app"]


if __name__ == "__main__":  # pragma: no cover
    app.run(host="127.0.0.1", port=5000)
