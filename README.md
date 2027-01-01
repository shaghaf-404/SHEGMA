<!-- SHEGMA README -->
<div align="center">

<img src="assets/images/shegma-hero.png" alt="SHEGMA — stateful security-invariant testing" width="100%" />

# SHEGMA

**Discover the Path. Expose the Flaw.**

Stateful, invariant-driven security testing for applications. SHEGMA explores how
an application's behaviour changes across *sequences* of operations and
*application states*, and checks whether explicit security invariants still hold.

[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/status-alpha-orange)](#roadmap)
[![CI](https://github.com/shaghaf-404/SHEGMA/actions/workflows/ci.yml/badge.svg)](https://github.com/shaghaf-404/SHEGMA/actions/workflows/ci.yml)

[Overview](#overview) · [Methodology](#core-methodology) · [Install](#installation) · [Usage](#usage) · [Architecture](#project-architecture) · [Roadmap](#roadmap) · [Responsible use](#responsible-use)

</div>

---

## Overview

Most automated security testing is **request-by-request**: send one input to one
endpoint, judge the response in isolation. That model is effective for injection
and input-validation flaws, but it is structurally blind to a large class of
real-world vulnerabilities — broken object-level authorization, missing access
control, and business-logic bypasses — which only appear when you consider *who*
performed *which operations* in *what order*, and against *what state*.

SHEGMA takes a different unit of analysis. Instead of a single request, its unit
is an **ordered scenario** executed against a target, judged against explicit,
testable **security invariants** such as *"a principal must not read another
principal's resource."* It then systematically derives **counterfactual
variants** of each scenario — the same flow performed by a different identity,
without authentication, or with a step omitted — and reports where an invariant
that should always hold is observed to break, with reproducible evidence.

**Intended users.** Application security engineers, penetration testers, and
security researchers who are testing systems they own or are explicitly
authorized to assess. SHEGMA is a research-stage tool, not a turnkey scanner —
see [Responsible use](#responsible-use) and [current maturity](#features).

> SHEGMA is a hypothesis under active development, not a proven replacement for
> existing tools. It makes no claim of superiority over established scanners; it
> investigates a specific, complementary research direction.

**Product direction.** The product north star, engineering constraints, AI
policy, distribution strategy, and implementation roadmap live in the
[Product and Engineering Plan](docs/PRODUCT_PLAN.md).

---

## Core methodology

SHEGMA's workflow is a pipeline from operation modelling to evidence-backed
reporting. The diagram below reflects the **actual current implementation
status**: solid nodes are implemented, dashed nodes are planned.

```mermaid
flowchart TD
    A[Operation Discovery] --> B[Scenario Modelling]
    B --> C[Security Invariant Definition]
    C --> D[Sequence Exploration]
    D --> E[Execution against target]
    E --> F[Violation Detection]
    F --> G[Evidence and Validation]
    G --> H[Security Reporting]

    A -. planned: live crawling / traffic import .-> A2[(Auto-discovery)]
    C -. planned: question generation .-> C2[(Security Question Engine)]

    classDef impl fill:#15181d,stroke:#c7cdd6,stroke-width:1px,color:#e8eaed;
    classDef plan fill:#1a1113,stroke:#c8102e,stroke-dasharray:4 3,color:#e8c7cd;
    class A,B,C,D,E,F,G,H impl;
    class A2,C2 plan;
```

1. **Operation discovery.** Model the target's operations (method, path,
   required identity, captures). Can be hand-written or bootstrapped from an
   OpenAPI document; live crawling is planned.
2. **Scenario modelling.** Compose operations into ordered, stateful scenarios
   with named identities and values captured between steps.
3. **Security invariant definition.** Declare the properties that must always
   hold, as explicit, parameterised rules.
4. **Sequence exploration.** Derive counterfactual scenarios by changing one
   relevant condition at a time (substitute identity, drop authentication, omit
   a step).
5. **Violation detection.** Evaluate every invariant against the ordered
   evidence log of each run.
6. **Evidence & validation.** Record redacted request/response exchanges;
   distinguish confirmed violations from tentative observations.
7. **Security reporting.** Emit structured JSON or human-readable Markdown.

---

## Technical differentiation

SHEGMA combines several established ideas; none of the individual techniques is
novel, and SHEGMA does not claim otherwise. What it investigates is their
**combination** around an invariant-first, counterfactual core.

| Approach | Unit of analysis | What it is good at | What it misses |
| --- | --- | --- | --- |
| Request-based scanning | One request | Injection, input validation | Order- and state-dependent flaws |
| Input fuzzing | One field's values | Crashes, parsing bugs | Authorization logic |
| Stateful fuzzing | Request sequences | Reachability, server errors | *Whether access control is correct* |
| Invariant testing | A declared property | Explicit security rules | Requires the rules to be written |
| **SHEGMA** | **Ordered scenario + counterfactual** | **Access-control & logic invariants across sequences** | **Not a substitute for broad vulnerability scanning** |

**Research hypothesis.** *If security requirements are expressed as explicit
invariants and evaluated against counterfactual variations of legitimate
operation sequences, then a meaningful class of broken-access-control and
business-logic vulnerabilities can be surfaced with reproducible evidence and a
low false-positive rate — flaws that request-by-request testing does not model.*

---

## Features

Features are labelled by maturity. Nothing below is marked complete unless it is
implemented and covered by tests in this repository.

### Implemented

- Operation / scenario / identity / invariant data models with validation.
- YAML specification loading with `spec_version: 1` validation and legacy
  unversioned-spec compatibility (`shegma validate`, `shegma run`).
- Deterministic offline execution plans with stable plan IDs, variant/request
  budgets, and secret-free JSON summaries (`shegma plan`).
- HTTP executor with context capture, placeholder resolution, and **credential
  redaction** in stored evidence.
- Counterfactual **sequence explorer**: identity substitution, authentication
  drop, step omission.
- Three built-in invariants: `protected-requires-auth`, `ownership-enforced`
  (IDOR / BOLA), `privilege-boundary`.
- Violation detection with tentative/confirmed confidence.
- JSON and Markdown reporting with redacted evidence.
- CLI with an explicit authorization gate.
- A bundled, intentionally vulnerable lab target and an end-to-end test.
- One-command `shegma lab` demonstration: an ephemeral loopback server, bounded
  execution, both intentional findings, and automatic server cleanup.

### Experimental

- OpenAPI → draft operations discovery (`shegma.discovery.openapi`). Produces
  drafts that require human review; identities and captures are not inferred.

### Planned

- Live discovery (crawling / traffic import).
- Security question generation engine.
- Richer invariant library (rate / workflow / temporal invariants).
- Pluggable transports beyond HTTP.
- Replay of saved runs.

See the [roadmap](#roadmap) for sequencing.

---

## Installation

SHEGMA targets Python 3.10+ and has a deliberately small core dependency set
(`requests`, `PyYAML`). The optional guided lab adds Flask.

### APT on Debian and Ubuntu

Install with one command. It adds SHEGMA's signed APT repository and installs
the package:

```bash
curl -fsSL https://shaghaf-404.github.io/SHEGMA/install.sh | sudo bash
```

To configure the repository by hand instead:

```bash
sudo apt update
sudo apt install -y --no-install-recommends ca-certificates curl gnupg
sudo install -d -m 0755 /usr/share/keyrings

curl -fsSL https://shaghaf-404.github.io/SHEGMA/apt/key.asc \
  | sudo gpg --dearmor --yes \
      -o /usr/share/keyrings/shegma-archive-keyring.gpg

echo "deb [signed-by=/usr/share/keyrings/shegma-archive-keyring.gpg] https://shaghaf-404.github.io/SHEGMA/apt alpha main" \
  | sudo tee /etc/apt/sources.list.d/shegma.list
```

Then install or upgrade SHEGMA:

```bash
sudo apt update
sudo apt install shegma
shegma
```

APT must know a repository containing SHEGMA; downloading a `.deb` alone does
not enable `apt install shegma`. The signed source configuration is therefore
required until SHEGMA enters an official distribution archive. See the
[packaging and release guide](packaging/README.md) for fingerprint verification,
clean-install support, local builds, and maintainer setup.

> **Guided-lab availability:** the source tree and newly built Debian packages
> include `shegma lab`. The currently published APT 0.2.1 release predates this
> command; use the source installation below until the next signed APT release.

### Source and pip

```bash
# Clone
git clone https://github.com/shaghaf-404/SHEGMA.git
cd SHEGMA

# (Recommended) create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install the package with the guided-lab dependency
pip install -e ".[lab]"

# Alternatively, install only the minimal core (without 'shegma lab')
pip install -e .

# For development (tests, linting, the lab app)
pip install -e ".[dev]"
```

Verify the installation:

```bash
shegma version
shegma invariants
```

---

## Usage

SHEGMA is driven by a YAML **specification** that declares the target,
identities, operations, scenarios, and invariants. New specifications should
declare `spec_version: 1`. Legacy documents without the field are treated as
version 1; unsupported versions are rejected before planning or execution.

```bash
# Show branded command help without sending traffic
shegma

# Run the self-contained demonstration against loopback only
shegma lab

# Validate a specification without sending any traffic
shegma validate examples/vulnerable_lab/shegma.yaml

# Preview variants and request totals without constructing an HTTP executor
shegma plan examples/vulnerable_lab/shegma.yaml

# Emit the same plan as secret-free JSON
shegma plan examples/vulnerable_lab/shegma.yaml --format json

# List the built-in invariants
shegma invariants

# Run against a target with explicit authorization and bounded execution
shegma run examples/vulnerable_lab/shegma.yaml --yes-i-have-authorization \
    --max-variants 100 --max-requests 500

# Machine-readable output for pipelines; non-zero exit if findings are present
shegma run spec.yaml --yes-i-have-authorization --format json \
    --output report.json --fail-on-findings
```

Without `--yes-i-have-authorization`, `run` refuses to send traffic:

```text
Refusing to run without authorization confirmation.
SHEGMA sends live requests to the target. Only test systems you own or have
explicit written permission to assess, then re-run with --yes-i-have-authorization.
```

> The example output in the next section is produced by the bundled lab target.
> It is a real run against `127.0.0.1`, not a mock-up.

---

## Example workflow

The repository ships a small Flask app under `examples/vulnerable_lab/` with two
**intentional** access-control bugs, so you can see SHEGMA work end to end on a
target you own.

### Five-minute guided start

```bash
shegma lab
```

The command creates a fresh application, binds only to `127.0.0.1` on an
ephemeral port, executes a plan capped at 25 variants and 100 requests, and
checks for both `ownership-enforced` and `privilege-boundary` findings. It stops
the server before printing the report and returns an error if either expected
demonstration finding is absent.

No external-target authorization attestation is needed because this command
cannot accept a target or bind host: it only tests the disposable application it
created. The separate `run` command always requires the attestation. Do not
deploy or expose the vulnerable application.

### Manual lab workflow

Two users, `alice` and `bob`, each have private notes. The baseline flow is
legitimate — *bob authenticates and reads bob's own note*. SHEGMA derives a
counterfactual — *what if **alice** performed the read step?* — and evaluates
the `ownership-enforced` invariant against the result. To inspect the YAML and
run the same target manually:

```bash
# Terminal 1: start the lab target (localhost only)
python examples/vulnerable_lab/app.py

# Terminal 2: run SHEGMA against it
shegma run examples/vulnerable_lab/shegma.yaml --yes-i-have-authorization
```

Abridged report (illustrative of real output):

```markdown
### Broken object-level authorization on GET /api/notes/2 (high/confirmed)

- Invariant: `ownership-enforced`
- Scenario: `read_own_note::sub[2:alice]`

Identity 'alice' successfully accessed note #2 (HTTP 200) on a resource it is
not expected to own. The response contained owner-scoped content, confirming the
data was exposed.
```

The confidence is **confirmed** because the derived run both succeeded *and*
leaked an owner-scoped marker that the legitimate (bob) path would return — a
counterfactual comparison, not a single observation.

---

## Project architecture

```text
SHEGMA/
├── src/shegma/
│   ├── models/            # Passive data models
│   │   ├── operation.py       # Operation + Capture
│   │   ├── scenario.py        # Scenario, Step, Identity, Context
│   │   ├── invariant.py       # SecurityInvariant base class
│   │   └── evidence.py        # Evidence, Finding, Severity, Confidence
│   ├── discovery/         # Draft-operation discovery (OpenAPI; experimental)
│   ├── engine/
│   │   ├── executor.py        # The only I/O component; redacts credentials
│   │   ├── planner.py         # Deterministic plans and execution budgets
│   │   ├── sequence.py        # Counterfactual sequence explorer
│   │   └── detector.py        # Detector + Runner (orchestration)
│   ├── invariants/
│   │   └── builtins.py        # protected-requires-auth, ownership-enforced, privilege-boundary
│   ├── reporting/
│   │   └── report.py          # JSON + Markdown
│   ├── config.py          # YAML spec loading & validation
│   ├── logging.py         # Shared logging setup
│   ├── cli.py             # argparse CLI with authorization gate
│   └── lab.py             # Loopback-only guided target and lifecycle
├── examples/vulnerable_lab/   # Compatibility entry point + spec
├── docs/                      # Architecture & methodology notes
└── tests/                     # Unit + end-to-end tests
```

**Design decisions.**

- **One assessment I/O boundary.** The executor performs assessment requests;
  models, planners, invariants, detectors, and reporters operate on its evidence.
  The guided lab's lifecycle adds only a loopback readiness probe and always
  shuts down its temporary server.
- **Credentials never land in evidence.** Authorization, cookie and API-key
  headers are redacted before an evidence record is constructed, so saved runs
  and reports are safe to share.
- **Deterministic exploration.** The explorer applies a small, well-defined set
  of security-relevant mutations rather than brute-forcing permutations, which
  keeps output explainable and noise low.
- **Invariants are side-effect free.** They observe evidence; they never issue
  requests. Detection is a pure function of a run.

Fuller notes live in [`docs/architecture.md`](docs/architecture.md) and
[`docs/methodology.md`](docs/methodology.md).

---

## Research & technical foundations

SHEGMA builds on established work in application-security testing. These are
reference points for the concepts it uses, not claims of equivalence:

- **OWASP API Security Project** — *Broken Object Level Authorization (API1)* and
  related access-control risks that SHEGMA's invariants target.
  <https://owasp.org/www-project-api-security/>
- **OWASP Web Security Testing Guide** — business-logic and authorization testing
  methodology. <https://owasp.org/www-project-web-security-testing-guide/>
- **RESTler: Stateful REST API Fuzzing** (Atlidakis, Godefroid, Polishchuk,
  ICSE 2019) — stateful, dependency-aware sequence generation for REST APIs.
  <https://www.microsoft.com/en-us/research/publication/restler-stateful-rest-api-fuzzing/>
- **Model-based & invariant testing** — the general practice of expressing
  expected behaviour as explicit, checkable properties and testing a system
  against them.

---

## Roadmap

Staged and honest about current progress.

- [x] **M1 — Foundation & operation modelling.** Models, spec loading, executor.
- [x] **M2 — Scenario modelling & counterfactual exploration.** Explorer, runner.
- [x] **M3 — Security invariant representation.** Base class + three built-ins.
- [x] **M4 — Violation validation & evidence.** Confidence levels, redaction.
- [x] **M5 — Evidence-driven reporting.** JSON + Markdown.
- [ ] **M6 — Security question generation.** Derive candidate invariants to review.
- [ ] **M7 — Live discovery.** Crawling / traffic import beyond OpenAPI drafts.
- [ ] **M8 — Expanded invariant library.** Workflow, temporal and rate invariants.
- [ ] **M9 — Advanced application & agent testing.** Broader target types.

---

## Contributing

Contributions are welcome. Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) for
the development setup, coding standards (ruff + mypy + pytest), and the pull-
request checklist, and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) for community
expectations.

```bash
pip install -e ".[dev]"
ruff check src tests
mypy
pytest
```

---

## Responsible use

SHEGMA sends live requests and is intended **only** for authorized security
testing and controlled research.

- Test only systems you **own** or have **explicit written permission** to assess.
- The `run` command requires `--yes-i-have-authorization`, an intentional point
  of friction — it is your attestation, not a formality.
- Unauthorized testing of systems you do not control may be illegal in your
  jurisdiction and is never endorsed by this project.
- Reports may contain data observed from the target. Treat them as sensitive;
  the default `.gitignore` excludes report artefacts.

Security issues in SHEGMA itself: see [`SECURITY.md`](SECURITY.md).

---

## License

Released under the **MIT License** — see [`LICENSE`](LICENSE). MIT is permissive:
anyone may use, modify and redistribute the code, including commercially,
provided the copyright and licence notice are retained, and the software is
provided without warranty. The project was previously unlicensed (all rights
reserved); adopting MIT is a deliberate choice to make it openly reusable. If a
patent grant matters for your use, the Apache License 2.0 is a common
alternative — maintainers can revisit this before a tagged release.

---

<div align="center">
<sub>SHEGMA is research-stage software. Use it responsibly.</sub>
</div>
