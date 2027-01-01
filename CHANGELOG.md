# Changelog

All notable changes to SHEGMA are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Branded bare `shegma` help with Unicode/ASCII banners, banner controls, and
  `NO_COLOR` support.
- Specification schema version 1 with legacy unversioned-spec compatibility.
- Deterministic offline execution plans, stable plan IDs, secret-free JSON
  summaries, and variant/request budgets.
- `shegma plan` and plan-aware live execution that avoids duplicate derivation.
- Phase 1 parser, planner, CLI, and integration regression tests.

### Planned
- Security question generation engine (M6).
- Live discovery via crawling / traffic import (M7).
- Expanded invariant library: workflow, temporal and rate invariants (M8).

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

[Unreleased]: https://github.com/shaghaf-404/SHEGMA/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/shaghaf-404/SHEGMA/releases/tag/v0.1.0
