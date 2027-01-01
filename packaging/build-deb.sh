#!/usr/bin/env bash
# Build SHEGMA's Architecture: all Debian package from a pure-Python wheel.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

version="$(
python3 - <<'PY'
import re
from pathlib import Path

match = re.search(
    r'(?m)^version = "([^"\n]+)"$',
    Path("pyproject.toml").read_text(encoding="utf-8"),
)
if match is None:
    raise SystemExit("Could not read the project version from pyproject.toml")
print(match.group(1))
PY
)"

wheel="${1:-dist/shegma-${version}-py3-none-any.whl}"
output="${2:-dist/shegma_${version}_all.deb}"
if [[ ! -f "$wheel" ]]; then
    echo "Wheel not found: $wheel" >&2
    echo "Run 'python3 -m build' before building the Debian package." >&2
    exit 2
fi
if [[ ! "$version" =~ ^[0-9][0-9A-Za-z.+:~_-]*$ ]]; then
    echo "Unsupported Debian package version: $version" >&2
    exit 2
fi

staging="$(mktemp -d)"
trap 'rm -rf "$staging"' EXIT

# Unpacking the wheel avoids pip at install time. Runtime dependencies are
# supplied by the distribution and are tested in clean containers.
python3 - "$wheel" "$staging" <<'PY'
from pathlib import Path
import sys
from zipfile import ZipFile

wheel = Path(sys.argv[1])
staging = Path(sys.argv[2])
destination = staging / "usr" / "lib" / "python3" / "dist-packages"
destination.mkdir(parents=True)
with ZipFile(wheel) as archive:
    archive.extractall(destination)
PY

install -Dm755 packaging/debian/shegma "$staging/usr/bin/shegma"
install -Dm644 packaging/debian/copyright \
    "$staging/usr/share/doc/shegma/copyright"
mkdir -p "$staging/DEBIAN"
sed "s/^Version: .*/Version: ${version}/" packaging/debian/control \
    > "$staging/DEBIAN/control"
installed_size="$(du -sk --exclude=DEBIAN "$staging" | cut -f1)"
printf 'Installed-Size: %s\n' "$installed_size" >> "$staging/DEBIAN/control"

mkdir -p "$(dirname "$output")"
dpkg-deb --root-owner-group --build "$staging" "$output"
dpkg-deb --info "$output"
dpkg-deb --contents "$output"
