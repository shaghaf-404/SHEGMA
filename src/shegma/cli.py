"""Command-line interface.

Built on the standard library ``argparse`` to avoid a runtime dependency. The
CLI exposes a small, consistent set of subcommands:

* ``validate``  -- parse a specification and report problems without touching a
  target. Safe to run anywhere.
* ``run``       -- execute baseline and derived scenarios against the target and
  emit a report.
* ``invariants``-- list the built-in invariants available for use in a spec.
* ``version``   -- print the installed version.

Every command returns a conventional process exit code so SHEGMA composes with
CI pipelines: ``0`` success/clean, ``1`` findings present (for ``run`` with
``--fail-on-findings``), ``2`` usage or specification error.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from shegma import __version__
from shegma.config import SpecError, load_spec
from shegma.engine.detector import Detector, Runner
from shegma.engine.executor import HttpExecutor
from shegma.invariants.builtins import BUILTIN_INVARIANTS
from shegma.logging import configure
from shegma.reporting import report as reporting

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2

_BANNER = r"""
  ___ _  _ ___ ___ __  __   _
 / __| || | __/ __|  \/  | /_\     Discover the Path. Expose the Flaw.
 \__ \ __ | _| (_ | |\/| |/ _ \    stateful security-invariant testing
 |___/_||_|___\___|_|  |_/_/ \_\
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shegma",
        description="SHEGMA -- stateful security-invariant testing for applications.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="Validate a specification file.")
    p_validate.add_argument("spec", help="Path to a SHEGMA YAML specification.")

    p_run = sub.add_parser("run", help="Run scenarios against a target.")
    p_run.add_argument("spec", help="Path to a SHEGMA YAML specification.")
    p_run.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Report format (default: markdown).",
    )
    p_run.add_argument(
        "--output",
        "-o",
        help="Write the report to a file instead of stdout.",
    )
    p_run.add_argument(
        "--no-explore",
        action="store_true",
        help="Run only declared scenarios, skipping counterfactual derivation.",
    )
    p_run.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Per-request timeout in seconds (default: 10).",
    )
    p_run.add_argument(
        "--insecure",
        action="store_true",
        help="Disable TLS certificate verification (lab use only).",
    )
    p_run.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="Exit with code 1 if any findings are produced (useful in CI).",
    )
    p_run.add_argument(
        "--yes-i-have-authorization",
        action="store_true",
        help="Confirm you are authorized to test the target. Required to run.",
    )

    sub.add_parser("invariants", help="List built-in security invariants.")
    sub.add_parser("version", help="Print the SHEGMA version.")
    return parser


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        print(f"Specification error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(
        f"OK: {args.spec} is valid "
        f"({len(spec.operations)} operations, {len(spec.scenarios)} scenarios, "
        f"{len(spec.invariants)} invariants, {len(spec.identities)} identities)."
    )
    return EXIT_OK


def _cmd_run(args: argparse.Namespace) -> int:
    if not args.yes_i_have_authorization:
        print(
            "Refusing to run without authorization confirmation.\n"
            "SHEGMA sends live requests to the target. Only test systems you own "
            "or have explicit written permission to assess, then re-run with "
            "--yes-i-have-authorization.",
            file=sys.stderr,
        )
        return EXIT_ERROR

    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        print(f"Specification error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    detector = Detector(spec.invariants)
    with HttpExecutor(
        spec.target, timeout=args.timeout, verify_tls=not args.insecure
    ) as executor:
        runner = Runner(
            executor,
            spec.operations,
            spec.identities,
            detector,
            explore=not args.no_explore,
        )
        result = runner.run(spec.scenarios)

    if args.format == "json":
        rendered = reporting.to_json(result, spec.target)
    else:
        rendered = reporting.to_markdown(result, spec.target)

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
        print(f"Report written to {args.output} ({len(result.findings)} findings).")
    else:
        print(rendered)

    if args.fail_on_findings and result.findings:
        return EXIT_FINDINGS
    return EXIT_OK


def _cmd_invariants() -> int:
    print("Built-in security invariants:\n")
    for name, cls in sorted(BUILTIN_INVARIANTS.items()):
        print(f"  {name}")
        print(f"      {cls.description}")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure(args.log_level)

    if args.command == "validate":
        return _cmd_validate(args)
    if args.command == "run":
        return _cmd_run(args)
    if args.command == "invariants":
        return _cmd_invariants()
    if args.command == "version":
        print(f"SHEGMA {__version__}")
        return EXIT_OK
    parser.print_help()
    return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
