"""Command-line entry point for DevHealth CLI.

This module is intentionally thin: it parses arguments, loads
configuration, runs diagnostics, renders a report, and maps the
result to an exit code. Business logic lives in ``config.py``,
``diagnostics.py`` and ``report.py`` so each concern can be tested in
isolation.
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional, TextIO

from devhealth import __version__
from devhealth import exit_codes
from devhealth.config import ConfigError, load_config
from devhealth.diagnostics import collect_missing_required_tools, run_all_checks
from devhealth.report import render_json, render_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devhealth",
        description="Inspect this machine's developer environment and report its health.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"devhealth {__version__}",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output the report as JSON instead of human-readable text.",
    )
    parser.add_argument(
        "--config",
        metavar="PATH",
        default=None,
        help="Path to a JSON configuration file (see config/config.example.json).",
    )
    parser.add_argument(
        "--output",
        metavar="PATH",
        default=None,
        help="Write the report to a file instead of (or in addition to) stdout.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print extra diagnostic detail (e.g. which config file was loaded).",
    )
    return parser


def main(argv: Optional[List[str]] = None, stdout: TextIO = None, stderr: TextIO = None) -> int:
    """Run the CLI and return an exit code.

    ``stdout``/``stderr`` can be injected in tests to capture output
    without relying on process-level stream redirection.
    """
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr

    parser = build_parser()
    args = parser.parse_args(argv)

    # ---- Load configuration -------------------------------------------------
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=stderr)
        return exit_codes.CONFIG_ERROR

    if args.verbose:
        source = args.config if args.config else "(built-in defaults)"
        print(f"Using configuration: {source}", file=stderr)

    # ---- Run diagnostics ------------------------------------------------------
    try:
        report = run_all_checks(config)
    except Exception as exc:  # noqa: BLE001 - last-resort safety net for the CLI boundary
        print(f"Unexpected error while running diagnostics: {exc}", file=stderr)
        return exit_codes.DEPENDENCY_ERROR

    # ---- Render report ----------------------------------------------------
    rendered = render_json(report) if args.json else render_text(report)

    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as handle:
                handle.write(rendered)
            if args.verbose:
                print(f"Report written to: {args.output}", file=stderr)
        except OSError as exc:
            print(f"Could not write report to '{args.output}': {exc}", file=stderr)
            return exit_codes.CONFIG_ERROR
    else:
        print(rendered, file=stdout, end="")

    # ---- Determine exit code -----------------------------------------------
    missing_required_tools = collect_missing_required_tools(report)
    if missing_required_tools:
        return exit_codes.DEPENDENCY_ERROR
    if report["overall_status"] != "pass":
        return exit_codes.DIAGNOSTIC_FAILURE
    return exit_codes.SUCCESS


if __name__ == "__main__":
    sys.exit(main())
