#!/usr/bin/env bash
# Build a signed, flat-component APT repository for GitHub Pages.
set -euo pipefail

deb="${1:-}"
output="${2:-public}"
fingerprint="${3:-${APT_GPG_FINGERPRINT:-}}"
if [[ -z "$deb" || ! -f "$deb" ]]; then
    echo "Usage: bash packaging/build-apt-repo.sh PACKAGE.deb [OUTPUT] [FINGERPRINT]" >&2
    exit 2
fi
if [[ ! "$fingerprint" =~ ^[0-9A-Fa-f]{40}$ ]]; then
    echo "A full 40-character OpenPGP signing-key fingerprint is required." >&2
    exit 2
fi
if [[ "$output" == "/" || "$output" == "." ]]; then
    echo "Refusing to use an unsafe output directory: $output" >&2
    exit 2
fi
command -v apt-ftparchive >/dev/null
command -v gpg >/dev/null
gpg --list-secret-keys "$fingerprint" >/dev/null

installer="$(realpath "$(dirname "${BASH_SOURCE[0]}")/install.sh")"
deb="$(realpath "$deb")"
mkdir -p "$output"
output="$(realpath "$output")"
rm -rf "$output/apt"
mkdir -p "$output/apt/pool/main"
mkdir -p "$output/apt/dists/alpha/main/binary-all"
cp "$deb" "$output/apt/pool/main/"
touch "$output/.nojekyll"

(
    cd "$output/apt"
    apt-ftparchive packages pool/main > dists/alpha/main/binary-all/Packages
    gzip -9n -c dists/alpha/main/binary-all/Packages \
        > dists/alpha/main/binary-all/Packages.gz
    apt-ftparchive \
        -o APT::FTPArchive::Release::Origin="SHEGMA" \
        -o APT::FTPArchive::Release::Label="SHEGMA" \
        -o APT::FTPArchive::Release::Suite="alpha" \
        -o APT::FTPArchive::Release::Codename="alpha" \
        -o APT::FTPArchive::Release::Architectures="all" \
        -o APT::FTPArchive::Release::Components="main" \
        -o APT::FTPArchive::Release::Description="SHEGMA alpha APT repository" \
        release dists/alpha > dists/alpha/Release

    gpg --batch --yes --pinentry-mode loopback --passphrase-fd 3 \
        --local-user "$fingerprint" --detach-sign --armor \
        --output dists/alpha/Release.gpg dists/alpha/Release \
        3<<<"${APT_GPG_PASSPHRASE:-}"
    gpg --batch --yes --pinentry-mode loopback --passphrase-fd 3 \
        --local-user "$fingerprint" --clearsign \
        --output dists/alpha/InRelease dists/alpha/Release \
        3<<<"${APT_GPG_PASSPHRASE:-}"
)

gpg --armor --export "$fingerprint" > "$output/apt/key.asc"
gpg --export "$fingerprint" > "$output/apt/shegma-archive-keyring.gpg"
printf '%s\n' "$fingerprint" > "$output/apt/keyring-fingerprint.txt"

install -m 0644 "$installer" "$output/install.sh"

cat > "$output/index.html" <<'HTML'
<!doctype html>
<meta charset="utf-8">
<title>SHEGMA APT repository</title>
<h1>SHEGMA APT repository</h1>
<p>Signed alpha packages for Debian and Ubuntu.</p>
<p>See <a href="https://github.com/shaghaf-404/SHEGMA#installation">the installation guide</a>.</p>
HTML

printf 'Signed APT repository written to %s\n' "$output"
find "$output" -type f -print | sort
