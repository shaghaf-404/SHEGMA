# Debian package and signed APT distribution

SHEGMA ships an `Architecture: all` Debian package that uses the distribution's
Python 3, Requests, and PyYAML packages. Installation requires `sudo`; running
`shegma` does not.

A standalone `.deb` does not make `apt install shegma` globally discoverable.
Until SHEGMA is accepted into an official distribution archive, users configure
this project's signed repository once. Never use `trusted=yes` to bypass APT
signature verification.

## User installation

One command configures the alpha channel and installs the package:

```bash
curl -fsSL https://shaghaf-404.github.io/SHEGMA/install.sh | sudo bash
```

To configure the channel by hand instead:

```bash
sudo apt update
sudo apt install -y --no-install-recommends ca-certificates curl gnupg
sudo install -d -m 0755 /usr/share/keyrings

curl -fsSL https://shaghaf-404.github.io/SHEGMA/apt/key.asc \
  | sudo gpg --dearmor --yes \
      -o /usr/share/keyrings/shegma-archive-keyring.gpg

echo "deb [signed-by=/usr/share/keyrings/shegma-archive-keyring.gpg] https://shaghaf-404.github.io/SHEGMA/apt alpha main" \
  | sudo tee /etc/apt/sources.list.d/shegma.list

sudo apt update
sudo apt install shegma
shegma
```

The public-key fingerprint is published at:

```text
https://shaghaf-404.github.io/SHEGMA/apt/keyring-fingerprint.txt
```

The same fingerprint and public key are attached to each GitHub release. Compare
them before trusting a newly downloaded key. Future releases should also keep a
stable, independently documented fingerprint in the project documentation.

Later installations and upgrades need only:

```bash
sudo apt update
sudo apt install shegma
```

## Build the artifacts locally

From the repository root on a Debian/Ubuntu build host:

```bash
python3 -m pip install --upgrade build
python3 -m build
bash packaging/build-deb.sh
```

Outputs are written under `dist/`:

- `shegma-VERSION-py3-none-any.whl`
- `shegma-VERSION.tar.gz`
- `shegma_VERSION_all.deb`

Install and smoke-test the local package:

```bash
sudo apt update
sudo apt install "./dist/shegma_0.2.1_all.deb"
bash packaging/smoke-test.sh 0.2.1
```

The smoke test performs no live target requests. CI additionally performs clean
installs on Ubuntu 22.04, Ubuntu 24.04, and Debian 12.

## One-time maintainer setup

### 1. Create a dedicated signing key

On your own trusted machine, create a dedicated OpenPGP signing identity with a
strong passphrase and a defined expiry/rotation date. Do not reuse an SSH key, a
personal commit-signing key, or a key whose private material is already in CI.

```bash
gpg --full-generate-key
gpg --list-secret-keys --keyid-format LONG
```

Use a 4096-bit RSA signing-capable key (or a strong modern equivalent) and the
identity `SHEGMA APT Archive`. Record its full 40-character fingerprint. Back up
the private key and revocation certificate securely offline.

Export the private key only for the secret upload:

```bash
gpg --armor --export-secret-keys 'SHEGMA APT Archive'
```

### 2. Protect the release secrets

Open **Settings → Secrets and variables → Actions** in the repository and add:

- `APT_GPG_PRIVATE_KEY`: the complete ASCII-armored private key, including its
  `BEGIN` and `END` lines.
- `APT_GPG_PASSPHRASE`: the private key's strong passphrase.

Only the public key is published. Never commit or attach the private key to an
issue, pull request, workflow log, or GitHub release.

### 3. Enable GitHub Pages

Under **Settings → Pages → Build and deployment**, select **GitHub Actions** as
the source. The tagged-release workflow deploys the generated `public/` site.

### 4. Tag a release

The tag must match both `pyproject.toml` and `src/shegma/__init__.py`:

```bash
git checkout main
git pull origin main
git tag -a v0.2.1 -m "SHEGMA 0.2.1"
git push origin v0.2.1
```

The workflow then:

1. Runs Ruff, mypy, and pytest on Python 3.10, 3.11, and 3.12.
2. Builds wheel, source, and Debian artifacts.
3. Smoke-tests clean installations on all three supported distributions.
4. Builds and signs the alpha APT metadata.
5. Deploys GitHub Pages and publishes release artifacts and verification keys.
6. Installs SHEGMA from the published APT repository in clean containers and
   repeats the offline smoke test.

## Repository scope and key rotation

The initial alpha repository publishes the current package version. Older
`.deb` files remain available on their GitHub releases, but are not retained as
separate APT versions by this minimal publisher.

Rotate the archive key before expiry. During rotation, publish a migration
fingerprint and keep the old key available long enough for existing users to
update their keyring. Revoke and replace the key immediately if private material
may have been exposed.
