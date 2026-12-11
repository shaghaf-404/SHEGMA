# SHEGMA Methodology

SHEGMA treats a security test as a question about **invariants under
counterfactual variation**, rather than a question about a single request.

## 1. Operations

An *operation* is a template for one interaction with the target: method, path
(with `{placeholder}` tokens), optional required identity, body, and values to
*capture* from the response (e.g. a session token). Operations are passive — they
describe a request, they do not send it.

## 2. Scenarios and state

A *scenario* is an ordered list of steps, each binding an operation to an
*identity*. State flows between steps through a `Context`: a token captured at a
login step resolves a placeholder in a later step. This ordering is what makes
SHEGMA *stateful* — an invariant is judged against the whole evidence log, not a
single response.

## 3. Invariants

A *security invariant* is an explicit property that must always hold. SHEGMA ships
three:

| Invariant | Property |
| --- | --- |
| `protected-requires-auth` | An endpoint requiring authentication must reject anonymous access. |
| `ownership-enforced` | A principal must not access a resource owned by another principal (IDOR / BOLA). |
| `privilege-boundary` | An operation restricted to a role must reject lower-privileged actors. |

Invariants are parameterised (success statuses, an owner marker, a privileged
path fragment and roles) so they adapt to a target without code changes.

## 4. Counterfactual exploration

Given a *legitimate* baseline scenario, the explorer derives variants by changing
one relevant condition at a time:

- **Identity substitution** — perform a step as a different principal. Surfaces
  broken object-level authorization.
- **Authentication drop** — perform a step anonymously. Surfaces missing
  authentication.
- **Step omission** — remove a non-final precondition. Surfaces flows that reach a
  protected state without a required step.

Changing *one* condition at a time is deliberate: it keeps each finding
attributable to a specific cause and keeps the search space small.

## 5. Detection and confidence

The detector runs every invariant over each scenario's evidence log. A finding is:

- **tentative** when a single observation violates the invariant, or
- **confirmed** when a counterfactual comparison supports it — for example, a
  cross-identity read that returns a marker which only the owner's data should
  contain.

This confidence split is SHEGMA's main lever against false positives: a status
code alone is tentative; corroborating evidence promotes it.

## 6. Evidence and reproduction

Every exchange is recorded as redacted `Evidence`: method, URL, acting identity,
status, and bodies (credentials removed). Because the evidence log is complete and
ordered, a finding can be reproduced by replaying the sequence by hand.

## Limitations

- Invariants and scenarios must be written (or reviewed) by a human; SHEGMA does
  not yet infer them.
- The explorer's mutation set is intentionally narrow; it is not an exhaustive
  sequence search.
- Absence of findings reflects only the invariants and scenarios exercised — it
  is not proof that a target is secure.
