# Contributing to SHEGMA

Thanks for your interest in SHEGMA. It is an early-stage, research-oriented
security tool, and contributions that improve its engineering foundation,
correctness, and clarity are very welcome.

## Scope and philosophy

- **Honesty over surface area.** We never mark a feature complete unless it is
  implemented and tested. If you add a module, add tests and document its
  maturity (implemented / experimental / planned).
- **Small, deterministic core.** Detection must stay a pure function of a run.
  Invariants observe evidence; they do not perform I/O. Keep the executor the
  single I/O boundary.
- **Responsible by default.** Changes must not weaken the authorization gate or
  the redaction of credentials from evidence.

## Product direction

The [Product and Engineering Plan](docs/PRODUCT_PLAN.md) is the canonical guide
for SHEGMA's counterfactual, invariant-first direction, priorities, AI policy,
safety constraints, and release roadmap. Check it before proposing a major
feature. Core planning and detection must remain deterministic; optional AI
features must follow the plan's AI policy and must not make findings or execute
network activity autonomously.

## Development setup

```bash
git clone https://github.com/shaghaf-404/SHEGMA.git
cd SHEGMA
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Checks to run before opening a PR

```bash
ruff check src tests      # lint
mypy                      # type-check
pytest                    # unit + integration tests
```

All three must pass. The integration test starts the bundled lab app on a local
ephemeral port — no external network is required.

## Pull-request checklist

- [ ] Tests added or updated, and `pytest` passes.
- [ ] `ruff` and `mypy` are clean.
- [ ] Public functions and classes have docstrings and type hints.
- [ ] Feature maturity is labelled honestly in code and README.
- [ ] No credentials, tokens, or real target data committed.
- [ ] Documentation updated where behaviour changed.

## Adding an invariant

1. Subclass `SecurityInvariant` in `src/shegma/invariants/`.
2. Give it a unique `name` and a one-line `description`.
3. Implement `evaluate(scenario_name, evidence_log)` as a pure generator of
   `Finding` objects.
4. Register it in `BUILTIN_INVARIANTS`.
5. Add unit tests with synthetic evidence, and extend the integration test if it
   applies to the lab target.

## Commit messages

Use clear, imperative summaries (e.g. "Add temporal-ordering invariant"). Group
logically related changes.

## Reporting bugs and ideas

Open an issue describing the behaviour, the specification you ran, and the
observed vs expected result. Do not include real target data or credentials.
