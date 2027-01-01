# Vulnerable Lab Target

A tiny Flask application with **intentional** broken-access-control bugs, used as
a controlled target for SHEGMA. It is not a real service and must never be
deployed or exposed to a network.

## What's deliberately broken

| Endpoint | Bug | Invariant that catches it |
| --- | --- | --- |
| `GET /api/notes/<id>` | No ownership check (IDOR) | `ownership-enforced` |
| `GET /api/admin/users` | No role check | `privilege-boundary` |

`GET /api/notes` (list own notes) is implemented correctly, as a contrast.

## One-command demonstration

From a source checkout, install the optional dependency and run the demo:

```bash
pip install -e ".[lab]"
shegma lab
```

The command uses an ephemeral loopback port, checks for both intentional flaws,
and stops the temporary server before printing results. It accepts no external
target or bind host.

## Running it manually

```bash
# From the repository root, with the dev dependencies installed:
python examples/vulnerable_lab/app.py
# serves on http://127.0.0.1:5000
```

Then, in another shell:

```bash
shegma run examples/vulnerable_lab/shegma.yaml --yes-i-have-authorization
```

The target is `127.0.0.1`, which you own, so this run is authorized. SHEGMA
should report the IDOR and the privilege-boundary bypass with supporting
evidence.
