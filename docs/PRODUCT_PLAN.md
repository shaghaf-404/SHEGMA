# SHEGMA Product and Engineering Plan

Status: active product direction and implementation guideline  
Audience: maintainers, contributors, and reviewers  
Scope: the path from the current research-stage alpha to a stable v1.0

This document describes where SHEGMA is going and the constraints that should
keep the project coherent as it grows. It does not change the maturity of any
existing feature. A capability is complete only when it is implemented, tested,
and documented in the README.

## 1. Product north star

SHEGMA is a **counterfactual authorization-testing engine**. It turns legitimate
user journeys into security experiments, changes one security-relevant condition
at a time, and produces reproducible evidence when an explicit security
invariant breaks.

The central question is not simply "did this request return HTTP 200?" It is:

> Who performed which operation, in what state, what single condition changed,
> which rule should have held, and what evidence shows that it did not?

### Positioning statement

> Other tools tell you that a request succeeded. SHEGMA shows which security
> rule should have prevented it, what condition changed, and the evidence
> connecting the two.

SHEGMA is most useful when a flaw depends on identity, operation order, or
application state, and when an assessor needs an explainable result rather than
another list of endpoints and status codes. It complements request-based
scanners, input fuzzers, and manual testing; it does not replace them.

### Product promises

- Every derived scenario has an explainable reason to exist.
- Every finding identifies the invariant, scenario, mutation, and confidence.
- Confirmed findings carry evidence that justifies their confidence.
- Offline analysis is deterministic and separated from live network activity.
- Reports describe what was tested and what remains untested.
- Absence of findings is never presented as proof that a target is secure.

## 2. Non-goals

SHEGMA should not try to become all of the following at once:

- A general-purpose injection, dependency, or known-CVE scanner.
- An unbounded brute-force sequence fuzzer.
- An autonomous penetration-testing agent.
- A service that requires target data or credentials to leave the operator's
  environment.
- A tool whose value depends on an AI model or a hosted control plane.
- A scanner that treats a successful HTTP status as sufficient proof for every
  vulnerability class.

Breadth must not come at the cost of evidence quality, determinism, or safety.

## 3. Engineering and contribution guidelines

1. **Evidence before volume.** Prefer a small number of attributable,
   well-validated findings over a large number of weak observations.
2. **One I/O boundary.** Executors perform network activity. Models, planners,
   invariants, detectors, and reporters remain side-effect free.
3. **Deterministic core.** Given the same version, specification, and evidence,
   planning and detection must produce the same result.
4. **Pure invariants.** Invariants observe evidence; they never issue requests
   or depend on an AI model.
5. **Human-owned security meaning.** Scenario and invariant suggestions may be
   generated automatically, but a human reviews the security expectations.
6. **Safe by default.** Offline commands never send traffic. Live execution
   requires explicit authorization and remains bounded.
7. **Honest maturity.** Features are labelled implemented, experimental, or
   planned. Documentation and examples must not imply unimplemented behaviour.
8. **Versioned contracts.** Specifications, evidence bundles, plans, and report
   schemas need explicit versions before integrations depend on them.
9. **Local-first privacy.** Credentials are redacted at the evidence boundary.
   Sensitive response data also needs configurable redaction and retention.
10. **Tests demonstrate behaviour.** New engine behaviour requires unit tests;
    user-facing workflows require integration or end-to-end coverage.

## 4. Capability direction

Priorities indicate sequencing, not current implementation status.

### P0: the first credible public alpha

#### 4.1 Branded, safe command-line experience

- Running bare `shegma` prints branded help and sends no traffic.
- The existing banner must actually be used or replaced by the final design.
- Large banners are limited to bare invocation; subcommands stay concise.
- Support `--no-banner`, an ASCII fallback, and the `NO_COLOR` convention.
- JSON stdout contains JSON only; logs and diagnostics go to stderr.
- Non-interactive terminals receive script-friendly output.
- SHEGMA runs as a normal user and never requires `sudo` for execution.

Proposed command surface:

```text
shegma                       Branded help; no network activity
shegma lab                   Guided, localhost-only demonstration
shegma init                  Create a project interactively
shegma discover              Draft operations from OpenAPI or imported traffic
shegma validate SPEC         Validate without sending traffic
shegma plan SPEC             Preview variants, side effects, and request budget
shegma run SPEC              Execute an explicitly authorized assessment
shegma show FINDING          Inspect a counterfactual evidence card
shegma replay RUN            Re-evaluate saved evidence offline
shegma reproduce FINDING     Send a live reproduction with renewed authorization
shegma report RUN            Render JSON, Markdown, HTML, SARIF, or JUnit
shegma invariants            List available security invariants
shegma doctor                Check installation and project configuration
shegma version               Print version information
```

The visual identity should represent SHEGMA's method rather than generic hacker
imagery: one path splits into a baseline and a counterfactual, then passes
through an invariant gate. Colour never carries meaning without a text label.

```text
baseline   bob   --login--> read note#2 --> allowed
variant    alice ---------> read note#2 --> ?
invariant  actor != owner                  => deny
```

#### 4.2 Execution plans before traffic

Add a no-traffic `shegma plan` command that reports:

- Target and declared scope.
- Baseline scenarios and derived variants.
- Mutation counts and the reasons each mutation applies.
- Maximum request count and request budget.
- Identities and roles involved.
- Potential write or destructive operations.
- A deterministic plan identifier or hash for traceability.

The initial `run` implementation may execute a specification directly, but it
must apply the same planner and enforce the displayed budget. A later version
may accept a reviewed plan artefact.

#### 4.3 Counterfactual evidence bundles

A finding should connect five things:

1. The legitimate baseline.
2. The exact condition that changed.
3. The invariant expected to hold.
4. The observed result and confidence rationale.
5. The saved run data needed to inspect or reproduce it.

Use stable identifiers for runs, scenarios, mutations, and findings. Version the
bundle schema. Include ordered, redacted evidence and explicit links between a
variant and its baseline. Call these **evidence bundles**, not mathematical
proofs.

A human-facing evidence card should make the following example possible:

```text
CF-017  BROKEN OBJECT-LEVEL AUTHORIZATION
Severity: high                    Confidence: confirmed

BASELINE        bob   -> GET /api/notes/2 -> 200
COUNTERFACTUAL  alice -> GET /api/notes/2 -> 200
ONLY CHANGE     step[2].identity: bob -> alice
INVARIANT       ownership-enforced
RATIONALE       The variant returned the configured owner-scoped marker.
```

#### 4.4 Separate offline replay from live reproduction

These operations must have different names and safety behaviour:

- `replay` reads saved evidence and re-evaluates detectors without network I/O.
- `reproduce` sends live requests and therefore requires the authorization
  confirmation again, along with normal scope and budget checks.

Offline replay supports detector debugging, regression tests, and evaluating
improved invariants against old evidence. It must not imply that previously
unrequested counterfactuals can be reconstructed without new traffic.

#### 4.5 Explicit confidence semantics

Document confidence-promotion rules for every invariant. A generic successful
status is tentative unless the invariant's declared semantics and corroborating
evidence justify confirmation. Examples of corroboration include:

- An owner-scoped marker or protected object appears in the response.
- A protected state change is observed through a subsequent operation.
- A baseline and counterfactual differ only by the declared mutation.
- A negative control shows that the detector can distinguish denial from
  success.

Do not use one global status-code rule to claim equal confidence across missing
authentication, ownership, workflow, and privilege findings.

### P1: evidence quality and everyday usability

#### 4.6 Minimal reproducible violations

Add a minimizer that attempts to shorten a violating sequence while preserving:

- The same invariant violation.
- The same essential counterfactual mutation.
- The same confidence-supporting observation.

Minimization must respect request budgets and side-effect policy. Reports should
retain both the original run and the minimal reproduction lineage.

#### 4.7 Semantic response comparison

Build a comparison layer that can:

- Normalize timestamps, request IDs, and configured volatile fields.
- Compare JSON structure and ownership-related fields.
- Compare baseline and counterfactual response bodies.
- Distinguish a generic success page from protected content.
- Support negative controls and owner-scoped canary values.

All normalization and comparison rules must be deterministic and testable.

#### 4.8 Invariant Studio

Generate **candidate security questions**, not automatic verdicts. Initial
suggestions should come from deterministic sources such as OpenAPI operations,
resource paths, declared roles, existing scenarios, and imported traffic.

Examples:

- Can user A read user B's resource?
- Can an anonymous principal invoke this protected operation?
- Can a member perform an administrator-only action?
- Can confirmation occur before a required authorization step?
- Can a single-use token be consumed twice?
- Can a principal approve their own request?
- Can one tenant access another tenant's resource?

Generated suggestions are drafts until reviewed and accepted by the operator.

#### 4.9 Counterfactual coverage maps

Represent tested and untested combinations of actor, operation, resource, and
state. Reports should distinguish allowed, denied, violated, inconclusive, and
untested cells. This makes coverage claims measurable and prevents "no findings"
from being confused with complete security.

#### 4.10 Security regression testing

Support specifications and invariants as version-controlled regression assets.
Add stable JSON, SARIF, JUnit, HTML, and Markdown outputs as each is implemented.
CI reports should distinguish new, fixed, unchanged, and confidence-changed
findings without silently hiding existing violations.

#### 4.11 Expanded invariant library

Prioritize invariants that fit ordered evidence and explicit state:

- Required-step and workflow ordering.
- Single-use and replay constraints.
- Separation of duties.
- Tenant isolation.
- Monotonic state transitions.
- Temporal and rate constraints, with their timing limitations documented.

Each invariant needs synthetic-evidence unit tests and, where practical, a
corresponding lab scenario.

### P2: expand only after the core is credible

- HAR and other traffic import before building a general live crawler.
- Interactive access graphs and a terminal UI.
- A stable extension API for invariants, importers, and transports.
- Additional transports behind the same evidence model.
- Advanced application and agent testing.

These features must not delay the evidence, safety, packaging, and usability
work in P0 and P1.

## 5. Safety and privacy requirements

- Preserve the explicit `--yes-i-have-authorization` gate for live execution.
- Add target-host allowlists and prevent silent cross-host scope expansion.
- Add request, variant, and execution-time budgets with tested enforcement.
- Default to conservative concurrency and expose side-effect controls.
- Require explicit review for destructive or high-risk operations.
- Keep authorization material separate from reports and run artefacts.
- Redact credentials before constructing evidence; add configurable response
  redaction for sensitive application data.
- Document retention and secure-deletion expectations for local run data.
- Never send target data to an external service without explicit opt-in.
- Keep installation privileges separate from execution privileges: APT uses
  `sudo`, SHEGMA itself does not.

## 6. AI policy

**SHEGMA does not need an AI model for its core engine or for v1.0.** Its
counterfactual planning, request execution, invariant evaluation, confidence
decisions, and evidence generation should remain deterministic.

### Appropriate optional uses later

- Drafting scenarios from reviewed OpenAPI documents or imported traffic.
- Suggesting candidate invariants for a human to accept, edit, or reject.
- Helping users write specifications through a guided interface.
- Explaining findings and drafting remediation guidance from an evidence bundle.
- Improving natural-language documentation and onboarding.

### Non-negotiable constraints

- AI is optional, disabled by default, and never required for offline use.
- AI output is always labelled as generated and treated as untrusted input.
- AI cannot create a confirmed finding or change severity/confidence directly.
- AI cannot authorize, start, or expand live testing.
- AI-generated scenarios pass the same validation, planning, human review,
  authorization, scope, and budget controls as hand-written scenarios.
- No credentials, evidence, or target data are sent to a model provider without
  explicit informed opt-in and redaction controls.
- Deterministic heuristic alternatives remain available for core workflows.

If AI is introduced, put it behind an optional assistant interface outside the
detector and executor. The first implementation should be evaluated on useful,
reviewable suggestions—not on the number of findings it claims to discover.

## 7. Distribution and release strategy

### Installation goal

After a one-time APT source configuration, users should be able to run:

```bash
sudo apt update
sudo apt install shegma
shegma
```

Creating a `.deb` alone does not make that command globally available. APT must
know a repository that contains the package.

### Recommended sequence

1. Publish Python packages for `pipx install shegma`.
2. Build an `Architecture: all` Debian package using the existing console entry
   point and declared Python dependencies.
3. Operate a signed SHEGMA APT repository, initially with an alpha channel.
4. Test Ubuntu 22.04, Ubuntu 24.04, and Debian 12 in clean environments.
5. Consider a Launchpad PPA for Ubuntu users and official distribution inclusion
   only after the project and maintenance processes mature.

The initial native package should depend on Python 3.10+ and the distribution's
`requests` and `PyYAML` packages unless a documented packaging decision changes.
Publish the APT signing-key fingerprint and use `signed-by` repository
configuration. Installation examples must not make `curl | sh` the primary or
only supported method.

### Release automation

A tagged release should:

1. Run Ruff, mypy, pytest, and the localhost end-to-end lab.
2. Build wheel, source distribution, and Debian artefacts.
3. Install and smoke-test the artefacts in clean containers.
4. Verify bare `shegma`, `shegma version`, and the lab workflow.
5. Sign and publish APT metadata and the GitHub release.
6. Test installation from the published APT repository.

Package signing keys and release credentials require documented ownership and
protection. Schema and compatibility changes require release notes.

## 8. Six-month implementation roadmap

This is a planning baseline for one primary maintainer working approximately
15–20 hours per week. Re-estimate after each phase based on measured progress.

| Phase | Weeks | Focus | Exit outcome |
| --- | --- | --- | --- |
| 1 | 1–2 | CLI and specification hardening | Bare-command UX, banner controls, stable errors and exit codes, schema versioning, initial planner |
| 2 | 3–4 | Public alpha distribution | pipx package, Debian package, signed alpha APT repository, release CI, guided local lab |
| 3 | 5–8 | Evidence engine | Versioned bundles, baseline/variant links, documented confidence rules, offline replay, safer reproduction |
| 4 | 9–12 | Discovery and authoring | Improved OpenAPI flow, initial HAR import, deterministic Invariant Studio, first new invariants, scenario minimizer |
| 5 | 13–16 | Visualization and CI | Evidence cards, coverage matrix, HTML and CI formats, new/fixed finding comparisons |
| 6 | 17–20 | Beta hardening | Scope and budget enforcement, side-effect controls, redaction tests, performance tests, benchmark labs |
| 7 | 21–24 | v1.0 stabilization | Compatibility policy, complete docs, project security review, reproducible releases, stable APT channel |

Target milestones:

- **v0.1 alpha, week 4:** installable, branded, and understandable through a
  five-minute localhost demonstration.
- **v0.2, week 8:** credible evidence bundles and deterministic offline replay.
- **v0.3, week 12:** easier discovery and human-reviewed invariant authoring.
- **v0.4 beta, week 16:** useful visualization, reporting, and CI integration.
- **v1.0, week 24:** stable contracts, documented limitations, and signed,
  tested distribution.

## 9. v1.0 quality gates

SHEGMA should not be called stable until all of the following are demonstrated:

- A new user can install and obtain the first local-lab finding in five minutes.
- The same version and specification generate the same execution plan.
- Every confirmed finding links its baseline, mutation, invariant, and evidence.
- Saved runs can be re-evaluated offline without network access.
- Tests show that credentials are redacted before evidence is stored.
- Request and variant budgets cannot be silently exceeded.
- Clean installation works on every advertised platform.
- Public benchmark labs record true positives, false positives, missed cases,
  and requests per finding.
- Reports identify untested coverage and avoid claims of overall security.
- Specification, evidence, and report compatibility policies are documented.

## 10. Initial implementation backlog

These checkboxes track the first coherent release slice, not the whole roadmap.

- [x] Define the versioned execution-plan schema.
- [ ] Define the versioned evidence-bundle schema.
- [x] Make bare `shegma` render the branded help without network activity.
- [x] Add banner, colour, ASCII, and non-interactive output tests.
- [x] Implement `plan` and enforce request/variant budgets in `run`.
- [ ] Link every derived scenario and finding to its baseline and mutation.
- [ ] Document and test confidence-promotion rules for each built-in invariant.
- [x] Add a one-command, localhost-only guided lab experience.
- [ ] Add offline replay and keep live reproduction behind the authorization gate.
- [x] Add Debian packaging and clean-install smoke tests.
- [x] Publish a signed alpha APT repository through release automation.
- [ ] Publish benchmark results and a clear list of known limitations.

## 11. Responsible use

SHEGMA sends live requests during authorized execution and is intended only for
systems the operator owns or has explicit permission to assess. Planning,
validation, offline replay, documentation, and the bundled localhost lab are the
default ways to explore the project safely.

The authorization flag is an attestation, not proof of permission. Reports may
contain sensitive target data even after credential redaction and must be
handled accordingly. Unauthorized testing is not endorsed by the project.
