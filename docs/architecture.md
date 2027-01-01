# SHEGMA Architecture

This document describes how SHEGMA is put together and why. It reflects the
**current** implementation; planned components are marked as such.

## Layered view

```mermaid
flowchart LR
    subgraph Input
      SPEC[YAML specification]
      OAPI[(OpenAPI doc)]:::plan
    end
    subgraph Core
      CFG[config loader]
      EXP[sequence explorer]
      PLN[execution planner]
      EXE[http executor]
      DET[detector]
      INV[invariants]
    end
    subgraph Output
      REP[reporter]
    end

    SPEC --> CFG
    OAPI -. experimental .-> CFG
    CFG --> PLN
    EXP --> PLN
    PLN --> EXE --> DET
    INV --> DET
    DET --> REP

    classDef plan fill:#1a1113,stroke:#c8102e,stroke-dasharray:4 3;
```

## Components

### Models (`shegma.models`)

Passive, serialisable dataclasses: `Operation`/`Capture`, `Scenario`/`Step`/
`Identity`/`Context`, `SecurityInvariant` (abstract), and `Evidence`/`Finding`.
They contain no I/O and little logic beyond validation, which keeps them easy to
reason about and to serialise for reproducible runs.

### Config (`shegma.config`)

Parses and validates a YAML specification into model objects and constructs the
configured invariant instances. Validation is strict and fails fast: unknown
operations, identities or invariant types are rejected before any traffic is
sent. Version 1 is the current schema; unversioned legacy documents load as
version 1 and unsupported versions are rejected. This is what `shegma validate`
exercises.

### Engine (`shegma.engine`)

- **executor.py** — the single I/O boundary. Builds a request from an operation
  bound to a step, resolves `{placeholder}` tokens from the context, sends it,
  applies captures, and returns a redacted `Evidence` record. Credentials are
  redacted *before* an evidence object exists.
- **sequence.py** — the counterfactual `SequenceExplorer`. Given a baseline
  scenario, it derives variants by changing one relevant condition at a time.
  The mutation set is deliberately small and deterministic.
- **planner.py** — expands baselines through the explorer, calculates request and
  state-change totals, enforces variant/request budgets, and returns a stable
  plan identifier without performing I/O or exposing request material in JSON.
- **detector.py** — `Detector` applies invariants to one run's evidence; `Runner`
  executes either its legacy expanded scenarios or an exact computed plan, with
  a fresh `Context` for each scenario.

### Invariants (`shegma.invariants`)

Concrete, parameterised access-control invariants. Each is a pure function of a
run's evidence log, which makes detection deterministic and replayable, and makes
invariants independently unit-testable with synthetic evidence.

### Reporting (`shegma.reporting`)

Renders a `RunResult` to JSON (for pipelines and later replay) or Markdown (for
humans). Reports include redacted evidence so a reader can reproduce a finding.

### CLI (`shegma.cli`)

A standard-library `argparse` interface. Bare invocation prints branded help;
`plan` performs offline planning; and `run` is gated behind an explicit
`--yes-i-have-authorization` flag. Stable exit codes keep SHEGMA composable with
CI. Banner colour follows `NO_COLOR` in automatic mode, with explicit ASCII and
colour controls available. The `lab` subcommand imports its optional Flask
dependency lazily, so minimal core installations retain all other commands.

### Guided lab (`shegma.lab`)

The lab owns a deliberately vulnerable Flask application and its complete
lifecycle. It binds only `127.0.0.1`, uses an ephemeral port by default, performs
a readiness probe against that temporary target, and sends the same version-1
specification through the normal planner, executor, runner, detector, and
reporter path. Readiness and assessment sessions disable environment-proxy
inheritance so configured proxies cannot redirect this traffic. Variant and
request budgets are fixed at 25 and 100 respectively.

`run_lab()` shuts down and closes the server in a `finally` block before returning
results. The CLI also requires both intentional invariant findings, making the
demo an end-to-end regression check. No authorization attestation is required
because callers cannot supply an external target or bind host; this exception
never applies to `shegma run`. Application factories isolate token state between
instances, and the example module remains a compatibility entry point.

## Key design decisions

1. **One assessment I/O boundary** keeps everything downstream deterministic.
   The guided lab lifecycle performs only a loopback readiness probe; assessment
   traffic still passes through the executor.
2. **Credential redaction at the source** means saved runs and reports are safe
   to share.
3. **Deterministic, bounded exploration** avoids combinatorial blow-up and keeps
   findings explainable.
4. **Pure invariants** make detection a function of evidence, not of timing.

## Planned extensions

- **Discovery beyond OpenAPI drafts**: live crawling and traffic import, feeding
  the same `Operation` model.
- **Security question engine**: derive candidate invariants for an operator to
  review, rather than requiring every invariant to be written by hand.
- **Transport abstraction**: a non-HTTP executor behind the same interface.
