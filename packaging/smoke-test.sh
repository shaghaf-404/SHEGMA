#!/usr/bin/env bash
# Smoke-test an installed SHEGMA package without contacting an external target.
set -euo pipefail

expected_version="${1:-}"
workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT

command -v shegma
version_output="$(shegma version)"
printf '%s\n' "$version_output"
if [[ -n "$expected_version" ]]; then
    [[ "$version_output" == "SHEGMA $expected_version" ]]
fi

shegma > "$workdir/help.txt"
grep -F "usage: shegma" "$workdir/help.txt"
shegma invariants > "$workdir/invariants.txt"
grep -F "ownership-enforced" "$workdir/invariants.txt"

shegma lab > "$workdir/lab.txt"
grep -F "ownership-enforced" "$workdir/lab.txt"
grep -F "privilege-boundary" "$workdir/lab.txt"
grep -F "Lab server stopped" "$workdir/lab.txt"

cat > "$workdir/smoke.yaml" <<'YAML'
spec_version: 1
target: "http://127.0.0.1:9"
identities:
  alice:
    role: user
  bob:
    role: user
operations:
  - name: read_note
    method: GET
    path: /notes/1
scenarios:
  - name: read_note_baseline
    steps:
      - operation: read_note
        identity: alice
invariants:
  - type: protected-requires-auth
YAML

shegma validate "$workdir/smoke.yaml"
shegma plan "$workdir/smoke.yaml" --format json > "$workdir/plan.json"
python3 - "$workdir/plan.json" <<'PY'
import json
from pathlib import Path
import sys

import requests
import shegma
import yaml

plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert plan["plan_version"] == 1
assert plan["spec_version"] == 1
assert len(plan["plan_id"]) == 64
assert plan["scenario_count"] >= 1
assert plan["request_count"] >= 1
assert shegma.__version__
assert requests.__version__
assert yaml.__version__
print("Installed-package offline smoke test passed.")
PY
