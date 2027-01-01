#!/usr/bin/env bash
# Add SHEGMA's signed APT repository and install the package.
set -euo pipefail

# Everything runs from main() so a truncated download executes nothing.
main() {
    local base_url="${SHEGMA_APT_URL:-https://shaghaf-404.github.io/SHEGMA/apt}"
    local keyring="/usr/share/keyrings/shegma-archive-keyring.gpg"
    local source_list="/etc/apt/sources.list.d/shegma.list"

    if [[ "$(id -u)" -ne 0 ]]; then
        echo "Please run as root: curl -fsSL .../install.sh | sudo bash" >&2
        exit 1
    fi
    command -v apt-get >/dev/null || {
        echo "This installer supports Debian-based distributions only." >&2
        exit 1
    }

    tmp="$(mktemp)"
    trap 'rm -f "$tmp"' EXIT
    curl -fsSL "$base_url/shegma-archive-keyring.gpg" -o "$tmp"

    install -d -m 0755 /usr/share/keyrings /etc/apt/sources.list.d
    install -m 0644 "$tmp" "$keyring"
    echo "deb [signed-by=$keyring] $base_url alpha main" > "$source_list"

    apt-get update
    apt-get install -y --no-install-recommends shegma
}

main "$@"
