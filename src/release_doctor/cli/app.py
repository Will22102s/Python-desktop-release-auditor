"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from release_doctor.cli.audit import run_audit
from release_doctor.cli.inspect import run_inspect
from release_doctor.cli.rules import run_rules
from release_doctor.domain.enums import ExitCode
from release_doctor.domain.errors import (
    EngineError,
    InputError,
    RegistryError,
    ReleaseDoctorError,
)
from release_doctor.version import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="doctor",
        description=(
            "Audit Python desktop applications before distribution. "
            "Fingerprinting, dependency inspection, resource/path inspection, framework "
            "deployment inspection, release-artifact inspection, installer inspection, and "
            "security inspection are available. JSON, Markdown, and HTML reports can be "
            "written with --output, --format, or --ci."
        ),
        epilog=(
            "An audit is not a clean-machine guarantee. "
            "Incomplete coverage is reported instead of being treated as a pass."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Fingerprint a project without running diagnostics.",
    )
    inspect_parser.add_argument("path", help="Project directory to inspect.")
    inspect_parser.add_argument(
        "--target",
        default=None,
        help="Target platform id, for example windows-x64. Overrides inference.",
    )
    inspect_parser.add_argument(
        "--exclude",
        default=None,
        help="Comma-separated directory names to skip during source scanning.",
    )
    inspect_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Show detection evidence and per-candidate details.",
    )
    inspect_parser.add_argument(
        "--config",
        default=None,
        help="Path to release-doctor.toml (defaults to auto-discovery).",
    )

    audit_parser = subparsers.add_parser(
        "audit",
        help="Run the diagnostic engine over a project.",
    )
    audit_parser.add_argument("path", help="Project directory to audit.")
    audit_parser.add_argument(
        "--artifact",
        default=None,
        help="Optional release artifact directory to inspect.",
    )
    audit_parser.add_argument(
        "--installer",
        default=None,
        help="Optional Inno Setup .iss script (or NSIS/WiX/MSI input for detection only).",
    )
    audit_parser.add_argument(
        "--target",
        default=None,
        help="Target platform id, for example windows-x64.",
    )
    audit_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose output.",
    )
    audit_parser.add_argument(
        "--ci",
        action="store_true",
        help=("Non-interactive CI mode: write the JSON report. HTML generation is disabled."),
    )
    audit_parser.add_argument(
        "--fail-on",
        default=None,
        choices=("critical", "high", "medium", "low", "info"),
        help="Minimum finding severity that fails the release policy (default: high).",
    )
    audit_parser.add_argument(
        "--required-check",
        action="append",
        default=None,
        metavar="RULE_ID",
        help="Rule ID that must not fail, skip, or error. Repeatable.",
    )
    audit_parser.add_argument(
        "--allow-incomplete",
        action="store_true",
        help="Allow an incomplete audit to pass the release policy (still reported as incomplete).",
    )
    audit_parser.add_argument(
        "--output",
        default=None,
        help="Directory for report files (default: release-doctor-output/ in the project).",
    )
    audit_parser.add_argument(
        "--format",
        default=None,
        choices=("json", "markdown", "html", "all"),
        help=(
            "Report formats to write. JSON is authoritative. Default: all, or json in --ci mode."
        ),
    )
    audit_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing report files in the output directory.",
    )
    audit_parser.add_argument(
        "--exclude",
        default=None,
        help="Comma-separated directory names to skip during source scanning.",
    )
    audit_parser.add_argument(
        "--config",
        default=None,
        help="Path to release-doctor.toml (defaults to auto-discovery).",
    )

    rules_parser = subparsers.add_parser(
        "rules",
        help="List or show engine rule metadata.",
    )
    rules_subparsers = rules_parser.add_subparsers(
        dest="rules_command",
        metavar="ACTION",
    )
    rules_subparsers.add_parser("list", help="List known rules.")
    show_parser = rules_subparsers.add_parser("show", help="Show one rule.")
    show_parser.add_argument("rule_id", help="Rule id, for example SYS-002.")

    subparsers.add_parser("version", help="Print the application version.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    argv_list = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv_list)

    if args.command is None:
        parser.print_help()
        return int(ExitCode.INPUT_ERROR)

    command = "doctor" + (f" {' '.join(argv_list)}" if argv_list else "")
    try:
        if args.command == "inspect":
            return run_inspect(args)
        if args.command == "audit":
            return run_audit(args, command=command)
        if args.command == "rules":
            return run_rules(args)
        if args.command == "version":
            print(f"doctor {__version__}")
            return int(ExitCode.OK)
        parser.error(f"unknown command: {args.command}")
    except InputError as exc:
        return _fail(exc, ExitCode.INPUT_ERROR)
    except RegistryError as exc:
        return _fail(exc, ExitCode.ENGINE_ERROR)
    except EngineError as exc:
        return _fail(exc, ExitCode.ENGINE_ERROR)
    except ReleaseDoctorError as exc:
        return _fail(exc, ExitCode.ENGINE_ERROR)
    except OSError as exc:
        return _fail(exc, ExitCode.INPUT_ERROR)
    except Exception as exc:
        return _fail(
            RuntimeError(f"{type(exc).__name__}: {exc}"),
            ExitCode.ENGINE_ERROR,
        )
    return int(ExitCode.ENGINE_ERROR)


def _fail(error: BaseException, exit_code: ExitCode) -> int:
    print(f"error: {error}", file=sys.stderr)
    return int(exit_code)
