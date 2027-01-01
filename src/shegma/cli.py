"""Command-line interface for SHEGMA.

The CLI deliberately keeps network activity behind explicit commands. Bare
``shegma``, ``validate``, and ``plan`` are safe to run anywhere. ``lab`` only
targets a disposable application bound to loopback. ``run`` builds the same
deterministic plan shown by ``plan`` and requires an authorization attestation
before constructing an HTTP executor.

Exit codes are stable: 0 means success/clean, 1 means findings were present when
``--fail-on-findings`` was requested, and 2 means usage, specification, planning,
or output errors.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import TextIO

from shegma import __version__
from shegma.config import SpecError, Specification, load_spec
from shegma.engine.detector import Detector, Runner
from shegma.engine.executor import HttpExecutor
from shegma.engine.planner import (
    DEFAULT_MAX_REQUESTS,
    DEFAULT_MAX_VARIANTS,
    ExecutionPlan,
    PlanError,
    build_plan,
)
from shegma.invariants.builtins import BUILTIN_INVARIANTS
from shegma.logging import configure
from shegma.reporting import report as reporting

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2

_BANNER_UNICODE = r"""
███████╗██╗  ██╗███████╗ ██████╗ ███╗   ███╗ █████╗
██╔════╝██║  ██║██╔════╝██╔════╝ ████╗ ████║██╔══██╗
███████╗███████║█████╗  ██║  ███╗██╔████╔██║███████║
╚════██║██╔══██║██╔══╝  ██║   ██║██║╚██╔╝██║██╔══██║
███████║██║  ██║███████╗╚██████╔╝██║ ╚═╝ ██║██║  ██║
╚══════╝╚═╝  ╚═╝╚══════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝  ╚═╝
""".strip("\n")

_BANNER_ASCII = r"""
  ___ _  _ ___ ___ __  __   _
 / __| || | __/ __|  \/  | /_\
 \__ \ __ | _| (_ | |\/| |/ _ \
 |___/_||_|___\___|_|  |_/_/ \_\
""".strip("\n")

_TAGLINE = "Discover the Path. Expose the Flaw."
_DESCRIPTION = "Stateful, invariant-driven counterfactual security testing."


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def _tcp_port(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if not 0 <= parsed <= 65535:
        raise argparse.ArgumentTypeError("must be between 0 and 65535")
    return parsed


def _add_planning_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--no-explore",
        action="store_true",
        help="Use only declared scenarios, skipping counterfactual derivation.",
    )
    parser.add_argument(
        "--max-variants",
        type=_positive_int,
        default=DEFAULT_MAX_VARIANTS,
        help=f"Maximum derived variants (default: {DEFAULT_MAX_VARIANTS}).",
    )
    parser.add_argument(
        "--max-requests",
        type=_positive_int,
        default=DEFAULT_MAX_REQUESTS,
        help=f"Maximum planned HTTP requests (default: {DEFAULT_MAX_REQUESTS}).",
    )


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
    parser.add_argument(
        "--no-banner",
        action="store_true",
        help="Do not display the large banner for bare invocation.",
    )
    parser.add_argument(
        "--ascii",
        action="store_true",
        help="Use the ASCII-only banner for bare invocation.",
    )
    parser.add_argument(
        "--color",
        choices=["auto", "always", "never"],
        default="auto",
        help="Banner colour policy (default: auto; auto honours NO_COLOR).",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    p_validate = sub.add_parser("validate", help="Validate a specification file.")
    p_validate.add_argument("spec", help="Path to a SHEGMA YAML specification.")

    p_plan = sub.add_parser(
        "plan", help="Preview scenarios and request budgets without network traffic."
    )
    p_plan.add_argument("spec", help="Path to a SHEGMA YAML specification.")
    p_plan.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Plan output format (default: text).",
    )
    _add_planning_arguments(p_plan)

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
    _add_planning_arguments(p_run)
    p_run.add_argument(
        "--timeout",
        type=_positive_float,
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

    p_lab = sub.add_parser(
        "lab", help="Run a self-contained demonstration on loopback only."
    )
    p_lab.add_argument(
        "--port",
        type=_tcp_port,
        default=0,
        help="Loopback port; 0 selects an ephemeral port (default: 0).",
    )
    p_lab.add_argument(
        "--timeout",
        type=_positive_float,
        default=5.0,
        help="Startup and per-request timeout in seconds (default: 5).",
    )

    sub.add_parser("invariants", help="List built-in security invariants.")
    sub.add_parser("version", help="Print the SHEGMA version.")
    return parser


def _load_requested_plan(
    args: argparse.Namespace,
) -> tuple[Specification, ExecutionPlan]:
    spec = load_spec(args.spec)
    plan = build_plan(
        spec,
        explore=not args.no_explore,
        max_variants=args.max_variants,
        max_requests=args.max_requests,
    )
    return spec, plan


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        print(f"Specification error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(
        f"OK: {args.spec} is valid "
        f"(spec version {spec.spec_version}, {len(spec.operations)} operations, "
        f"{len(spec.scenarios)} scenarios, {len(spec.invariants)} invariants, "
        f"{len(spec.identities)} identities)."
    )
    return EXIT_OK


def _cmd_plan(args: argparse.Namespace) -> int:
    try:
        _, plan = _load_requested_plan(args)
    except (SpecError, PlanError) as exc:
        print(f"Planning error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if args.format == "json":
        print(json.dumps(plan.to_dict(), indent=2, sort_keys=True))
    else:
        _print_plan(plan)
    return EXIT_OK


def _print_plan(plan: ExecutionPlan) -> None:
    print("SHEGMA execution plan")
    print(f"  Plan ID:          {plan.plan_id}")
    print(f"  Spec version:     {plan.spec_version}")
    print(f"  Target:           {plan.display_target}")
    print(f"  Identities:       {', '.join(plan.identities) or 'anonymous only'}")
    print(
        f"  Scenarios:        {plan.scenario_count} "
        f"({plan.baseline_count} baseline + {plan.variant_count} variants)"
    )
    print(f"  Variant budget:   {plan.variant_count}/{plan.max_variants}")
    print(f"  Request budget:   {plan.request_count}/{plan.max_requests}")
    print(f"  State-changing:   {plan.state_changing_requests} requests")
    mutations = ", ".join(
        f"{name}={count}" for name, count in plan.mutation_counts.items() if count
    )
    print(f"  Mutations:        {mutations or 'none'}")
    print("  Network:          no requests sent (planning only)")
    print("\nScenarios:")
    for scenario in plan.scenarios:
        mutation = scenario.name.split("::", 1)[1] if "::" in scenario.name else ""
        suffix = f"; {mutation}" if mutation else ""
        print(
            f"  - [{scenario.origin}] {scenario.name} "
            f"({len(scenario.steps)} requests{suffix})"
        )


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
        spec, plan = _load_requested_plan(args)
    except (SpecError, PlanError) as exc:
        print(f"Planning error: {exc}", file=sys.stderr)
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
            explore=False,
        )
        result = runner.run_scenarios(plan.scenarios)

    if args.format == "json":
        rendered = reporting.to_json(result, spec.target)
    else:
        rendered = reporting.to_markdown(result, spec.target)

    if args.output:
        try:
            Path(args.output).write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"Output error: {exc}", file=sys.stderr)
            return EXIT_ERROR
        print(f"Report written to {args.output} ({len(result.findings)} findings).")
    else:
        print(rendered)

    if args.fail_on_findings and result.findings:
        return EXIT_FINDINGS
    return EXIT_OK


def _cmd_lab(args: argparse.Namespace) -> int:
    try:
        from shegma.lab import LabError, run_lab
    except ModuleNotFoundError as exc:
        if exc.name not in {"flask", "werkzeug"}:
            raise
        print(
            "The guided lab requires Flask. Install the optional dependency "
            "with \"pip install shegma[lab]\", or install Flask with your "
            "system package manager.",
            file=sys.stderr,
        )
        return EXIT_ERROR

    print("SHEGMA guided lab")
    print("  Target: a disposable application bound to 127.0.0.1")
    print("  Safety: no external target or bind host is accepted")
    print("  Checks: broken object ownership and an admin privilege boundary")
    print("  The temporary server will be stopped before results are printed.")
    try:
        result, target = run_lab(port=args.port, timeout=args.timeout)
    except LabError as exc:
        print(f"Guided lab error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    print(f"\nTemporary target: {target}")
    print(reporting.to_markdown(result, target))
    print("Lab server stopped; the temporary target is no longer running.")
    expected = {"ownership-enforced", "privilege-boundary"}
    observed = {finding.invariant for finding in result.findings}
    missing = sorted(expected - observed)
    if missing:
        print(
            "Guided lab regression: expected findings were not produced: "
            + ", ".join(missing),
            file=sys.stderr,
        )
        return EXIT_ERROR
    print("Verified both intentional access-control flaws.")
    return EXIT_OK


def _cmd_invariants() -> int:
    print("Built-in security invariants:\n")
    for name, cls in sorted(BUILTIN_INVARIANTS.items()):
        print(f"  {name}")
        print(f"      {cls.description}")
    return EXIT_OK


def _unicode_supported(stream: TextIO) -> bool:
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "█".encode(encoding)
    except (LookupError, UnicodeError):
        return False
    return True


def _color_enabled(mode: str, stream: TextIO) -> bool:
    if mode == "never":
        return False
    if mode == "always":
        return True
    if "NO_COLOR" in os.environ or os.environ.get("TERM") == "dumb":
        return False
    return bool(getattr(stream, "isatty", lambda: False)())


def _print_welcome(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if not args.no_banner:
        non_interactive = not bool(getattr(sys.stdout, "isatty", lambda: False)())
        ascii_only = (
            args.ascii or non_interactive or not _unicode_supported(sys.stdout)
        )
        banner = _BANNER_ASCII if ascii_only else _BANNER_UNICODE
        if _color_enabled(args.color, sys.stdout):
            print(f"\033[35m{banner}\033[0m")
        else:
            print(banner)
    print(_TAGLINE)
    print(_DESCRIPTION)
    print()
    parser.print_help()
    print(
        "\nSafe start:\n"
        "  shegma lab           Try a safe, loopback-only demonstration\n"
        "  shegma validate SPEC  Validate without sending traffic\n"
        "  shegma plan SPEC      Preview variants and request budgets\n"
        "  shegma run SPEC --yes-i-have-authorization\n"
        "\nOnly test systems you own or have explicit permission to assess."
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure(args.log_level)

    if args.command is None:
        _print_welcome(parser, args)
        return EXIT_OK
    if args.command == "validate":
        return _cmd_validate(args)
    if args.command == "plan":
        return _cmd_plan(args)
    if args.command == "run":
        return _cmd_run(args)
    if args.command == "lab":
        return _cmd_lab(args)
    if args.command == "invariants":
        return _cmd_invariants()
    if args.command == "version":
        print(f"SHEGMA {__version__}")
        return EXIT_OK
    parser.print_help()
    return EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
