# Changelog

All notable changes to SHEGMA are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `shegma lab`, a one-command demonstration that binds only to loopback, uses
  bounded planner-to-runner execution, detects both intentional access-control
  flaws, and stops its temporary server before reporting.
- Optional `lab` pip dependencies and Flask in newly built Debian packages.
- Guided-lab unit, CLI, cleanup, and installed-package smoke tests.

### Changed
- The vulnerable example now uses an isolated application factory from
  `shegma.lab` while retaining its manual compatibility entry point.

### Planned
- Security question generation engine (M6).
- Live discovery via crawling / traffic import (M7).
- Expanded invariant library: workflow, temporal and rate invariants (M8).

## [0.2.1] — 2027-01-01

### Added
- One-line installer (`install.sh`) that configures the signed APT repository
  and installs SHEGMA.

## [0.2.0] — 2027-01-01

### Added
- Branded bare `shegma` help with Unicode/ASCII banners, banner controls, and
  `NO_COLOR` support.
- Specification schema version 1 with legacy unversioned-spec compatibility.
- Deterministic offline execution plans, stable plan IDs, secret-free JSON
  summaries, and variant/request budgets.
- `shegma plan` and plan-aware live execution that avoids duplicate derivation.
- Phase 1 parser, planner, CLI, and integration regression tests.
- `Architecture: all` Debian packaging using distribution Python dependencies.
- Signed alpha APT repository generation and tagged-release automation.
- Clean-install and offline smoke tests for Ubuntu 22.04, Ubuntu 24.04, and
  Debian 12, including installation from the published APT repository.
- User installation and maintainer signing-key documentation.

### Changed
- Minimum Requests and PyYAML versions are aligned with Ubuntu 22.04 system
  packages and verified in clean distribution containers.

## [0.1.0] — 2026-12-10

Initial public foundation.

### Added
- Core data models: `Operation`, `Capture`, `Scenario`, `Step`, `Identity`,
  `Context`, `SecurityInvariant`, `Evidence`, `Finding`.
- YAML specification loading and validation (`shegma validate`).
- `HttpExecutor` with context capture, placeholder resolution, and credential
  redaction in stored evidence.
- Counterfactual `SequenceExplorer`: identity substitution, authentication drop,
  and step omission.
- `Detector` and `Runner` orchestration.
- Three built-in invariants: `protected-requires-auth`, `ownership-enforced`,
  `privilege-boundary`.
- JSON and Markdown reporting with redacted evidence.
- `argparse` CLI with an explicit authorization gate (`run`, `validate`,
  `invariants`, `version`).
- Experimental OpenAPI draft-operation discovery.
- Bundled intentionally-vulnerable lab target with an end-to-end test.
- Project documentation, MIT license, CI workflow (ruff + mypy + pytest).

[Unreleased]: https://github.com/shaghaf-404/SHEGMA/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/shaghaf-404/SHEGMA/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/shaghaf-404/SHEGMA/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/shaghaf-404/SHEGMA/releases/tag/v0.1.0
