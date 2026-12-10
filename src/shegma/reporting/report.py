"""Report generation.

Turns a :class:`~shegma.engine.detector.RunResult` into a structured report.
Two formats are supported: machine-readable JSON (for pipelines and later
replay) and a human Markdown summary. Reports intentionally include the redacted
evidence so that a reader can reproduce a finding by hand.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from shegma.engine.detector import RunResult
from shegma.models.evidence import Finding, Severity

_SEVERITY_ORDER = {
    Severity.HIGH: 0,
    Severity.MEDIUM: 1,
    Severity.LOW: 2,
    Severity.INFO: 3,
}


def _sorted_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: _SEVERITY_ORDER.get(f.severity, 9))


def build_summary(result: RunResult, target: str) -> dict[str, Any]:
    """Return a serialisable summary dictionary for a run."""
    severity_counts = Counter(f.severity.value for f in result.findings)
    return {
        "tool": "SHEGMA",
        "target": target,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scenarios_run": result.scenarios_run,
        "requests_sent": result.requests_sent,
        "findings_total": len(result.findings),
        "findings_by_severity": dict(severity_counts),
    }


def to_json(result: RunResult, target: str, *, indent: int = 2) -> str:
    """Render the full run (summary + findings) as a JSON string."""
    payload = {
        "summary": build_summary(result, target),
        "findings": [f.to_dict() for f in _sorted_findings(result.findings)],
    }
    return json.dumps(payload, indent=indent, default=str)


def to_markdown(result: RunResult, target: str) -> str:
    """Render a human-readable Markdown report."""
    summary = build_summary(result, target)
    lines: list[str] = []
    lines.append("# SHEGMA Security Report")
    lines.append("")
    lines.append(f"- **Target:** `{target}`")
    lines.append(f"- **Generated:** {summary['generated_at']}")
    lines.append(f"- **Scenarios run:** {summary['scenarios_run']}")
    lines.append(f"- **Requests sent:** {summary['requests_sent']}")
    lines.append(f"- **Findings:** {summary['findings_total']}")
    lines.append("")

    if not result.findings:
        lines.append("No invariant violations were observed in this run.")
        lines.append("")
        lines.append(
            "> Absence of findings is not proof of absence of vulnerabilities; it "
            "reflects only the invariants and scenarios exercised."
        )
        return "\n".join(lines)

    by_sev = summary["findings_by_severity"]
    lines.append("## Summary by severity")
    lines.append("")
    lines.append("| Severity | Count |")
    lines.append("| --- | --- |")
    for sev in ("high", "medium", "low", "info"):
        if sev in by_sev:
            lines.append(f"| {sev.title()} | {by_sev[sev]} |")
    lines.append("")

    lines.append("## Findings")
    lines.append("")
    for index, finding in enumerate(_sorted_findings(result.findings), start=1):
        lines.append(
            f"### {index}. {finding.title} "
            f"({finding.severity.value}/{finding.confidence.value})"
        )
        lines.append("")
        lines.append(f"- **Invariant:** `{finding.invariant}`")
        lines.append(f"- **Scenario:** `{finding.scenario}`")
        lines.append("")
        lines.append(finding.description)
        lines.append("")
        if finding.remediation:
            lines.append(f"**Remediation.** {finding.remediation}")
            lines.append("")
        lines.append("<details><summary>Evidence</summary>")
        lines.append("")
        for ev in finding.evidence:
            actor = ev.identity or "anonymous"
            lines.append(f"- `{ev.method} {ev.url}` as **{actor}** -> HTTP {ev.status}")
        lines.append("")
        lines.append("</details>")
        lines.append("")
    return "\n".join(lines)
