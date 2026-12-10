# Security Policy

## Scope

This policy covers vulnerabilities in **SHEGMA itself** — the tool's code, its
handling of credentials and evidence, and its dependencies. It does not cover
vulnerabilities you discover in *other* systems using SHEGMA; those are between
you and the owner of the system you are authorized to test.

## Reporting a vulnerability

Please report security issues **privately** rather than opening a public issue.

- Use GitHub's **private vulnerability reporting** for this repository
  (Security → Report a vulnerability), if enabled, or
- Open a minimal issue asking for a private contact channel, without disclosing
  details.

Include, where possible:

- A description of the issue and its impact.
- Steps to reproduce (a specification and command, with any real data removed).
- The SHEGMA version (`shegma version`) and your environment.

Please do not include real credentials, tokens, or target data in a report.

## What to expect

As an early-stage project maintained on a best-effort basis, we aim to
acknowledge a report promptly, confirm the issue, and work on a fix. We will
credit reporters who wish to be credited once a fix is available.

## Handling of sensitive data by SHEGMA

By design, SHEGMA redacts `Authorization`, `Cookie`, and API-key headers before
writing them into evidence, and the default `.gitignore` excludes report
artefacts. If you find a path by which credentials or sensitive target data can
leak into stored evidence or logs, please treat it as a security issue and report
it privately.
