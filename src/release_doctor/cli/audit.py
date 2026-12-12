"""``doctor audit`` implementation.

Phase 6 adds JSON/Markdown/HTML output, artifact-manifest integration,
``release-doctor.toml`` configuration, and release-policy exit codes. A plain
audit remains read-only; file output is enabled with ``--output``, ``--format``,
or ``--ci``.
"""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import replace
from pathlib import Path

from release_doctor.cli.config import load_config
from release_doctor.cli.context import create_context
from release_doctor.domain.enums import (
    CompletenessStatus,
    EngineStatus,
    ExitCode,
    PolicyResult,
    Severity,
)
from release_doctor.domain.errors import InputError
from release_doctor.domain.models import ArtifactsInfo, CiInfo, DoctorReport, ProjectProfile
from release_doctor.engine.runner import AuditEngine
from release_doctor.io.safe_fs import (
    resolve_directory,
    resolve_optional_directory,
    resolve_optional_file,
)
from release_doctor.modules import build_default_registry
from release_doctor.reporting.artifact_manifest import build_artifact_manifest
from release_doctor.reporting.output import (
    FORMAT_ALL,
    FORMAT_HTML,
    FORMAT_JSON,
    FORMAT_MARKDOWN,
    MANIFEST_FILENAME,
    OUTPUT_DIRNAME,
    ensure_output_available,
    write_manifest_file,
    write_report_files,
)
from release_doctor.rules.catalog import RuleCatalog
from release_doctor.rules.definitions import build_default_catalog

_DEFAULT_FORMATS = (FORMAT_JSON, FORMAT_MARKDOWN, FORMAT_HTML)
_CI_FORMATS = (FORMAT_JSON,)


def run_audit(args: argparse.Namespace, *, command: str) -> int:
    root = resolve_directory(args.path, label="project")
    artifact_root = resolve_optional_directory(args.artifact, label="artifact")
    installer_path = resolve_optional_file(args.installer, label="installer")

    config = load_config(root, explicit_path=args.config)
    output_dir = _resolve_output_dir(root, args.output) if _wants_output(args) else None
    formats = _select_formats(args) if output_dir is not None else ()
    fail_on = _parse_fail_on(args.fail_on) if args.fail_on is not None else config.policy.fail_on
    required_checks = (
        tuple(args.required_check) if args.required_check else config.policy.required_checks
    )
    allow_incomplete = bool(args.allow_incomplete or config.policy.allow_incomplete)
    exclude_dirs = (
        _parse_excludes(args.exclude) if args.exclude is not None else config.exclude_dirs
    )

    context = create_context(
        root=root,
        target_raw=args.target,
        artifact_root=artifact_root,
        installer_path=installer_path,
        verbose=args.verbose,
        exclude_dirs=exclude_dirs,
        limits=config.limits,
    )

    catalog = build_default_catalog()
    _validate_required_checks(required_checks, catalog)
    registry = build_default_registry(catalog)
    engine = AuditEngine(
        registry,
        catalog=catalog,
        fail_on=fail_on,
        required_checks=required_checks,
        allow_incomplete=allow_incomplete,
    )
    report = engine.run(context, command=command)
    exit_code = _exit_code(report)

    replacements: list[tuple[Path, str]] = [(root, ".")]
    if artifact_root is not None:
        replacements.append((artifact_root, _relative_display_path(artifact_root, root)))
    if installer_path is not None:
        replacements.append((installer_path, _relative_display_path(installer_path, root)))
    if config.path is not None:
        replacements.append((config.path, _relative_display_path(config.path, root)))
    if output_dir is not None:
        replacements.append((output_dir, _relative_display_path(output_dir, root)))

    report = replace(
        report,
        ci=CiInfo(enabled=args.ci, exit_code=exit_code),
        audit=replace(
            report.audit,
            command=_sanitize_command(command, replacements),
        ),
    )

    if report.readiness is None or report.policy is None:
        _print_report(
            report,
            root=root,
            registry_size=len(registry),
            output_paths={},
            manifest_path=None,
        )
        return int(ExitCode.ENGINE_ERROR)

    output_paths: dict[str, Path] = {}
    manifest_path: Path | None = None
    if output_dir is not None:
        manifest = None
        if artifact_root is not None:
            manifest = build_artifact_manifest(
                artifact_root,
                release_root=_relative_display_path(artifact_root, root),
                limits=config.limits,
            )
            report = replace(
                report,
                artifacts=ArtifactsInfo(
                    release_root=_relative_display_path(artifact_root, root),
                    manifest_path=_relative_display_path(output_dir / MANIFEST_FILENAME, root),
                    file_count=manifest.file_count,
                    total_bytes=manifest.total_bytes,
                ),
            )
        ensure_output_available(
            output_dir,
            formats,
            force=args.force,
            include_manifest=manifest is not None,
        )
        output_paths = write_report_files(
            report,
            output_dir,
            formats,
            force=args.force,
            redactor=context.redactor,
        )
        if manifest is not None:
            manifest_path = write_manifest_file(output_dir, manifest, force=args.force)

    _print_report(
        report,
        root=root,
        registry_size=len(registry),
        output_paths=output_paths,
        manifest_path=manifest_path,
    )
    return exit_code


def _wants_output(args: argparse.Namespace) -> bool:
    return bool(args.ci or args.output is not None or args.format is not None)


def _resolve_output_dir(root: Path, raw: str | None) -> Path:
    if raw is None:
        return (root / OUTPUT_DIRNAME).resolve()
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def _select_formats(args: argparse.Namespace) -> tuple[str, ...]:
    requested: tuple[str, ...]
    if args.format == FORMAT_ALL:
        requested = _DEFAULT_FORMATS
    elif args.format is not None:
        requested = (args.format,)
    else:
        requested = _CI_FORMATS if args.ci else _DEFAULT_FORMATS

    if args.ci:
        if FORMAT_HTML in requested:
            raise InputError("--ci disables HTML report generation")
        if FORMAT_JSON not in requested:
            requested = (FORMAT_JSON, *requested)
    return requested


def _parse_fail_on(raw: str) -> Severity:
    try:
        return Severity(raw.upper())
    except ValueError as exc:
        raise InputError(f"invalid --fail-on severity: {raw!r}") from exc


def _parse_excludes(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return ()
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _validate_required_checks(required: tuple[str, ...], catalog: RuleCatalog) -> None:
    for check_id in required:
        if check_id not in catalog:
            raise InputError(f"unknown required check: {check_id}")


def _exit_code(report: DoctorReport) -> int:
    if report.audit.engine_status is EngineStatus.FAILED:
        return int(ExitCode.ENGINE_ERROR)
    if report.policy is not None and report.policy.result is PolicyResult.FAIL:
        return int(ExitCode.POLICY_FAILURE)
    return int(ExitCode.OK)


def _relative_display_path(path: Path, root: Path) -> str:
    try:
        relative = path.resolve().relative_to(root.resolve())
    except ValueError:
        try:
            relative = Path(os.path.relpath(path.resolve(), root.resolve()))
        except ValueError:
            relative = Path(path.name)
    return relative.as_posix() or "."


def _display_output_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _sanitize_command(command: str, replacements: list[tuple[Path, str]]) -> str:
    sanitized = command
    for path, display in sorted(
        replacements,
        key=lambda item: len(str(item[0])),
        reverse=True,
    ):
        pattern = re.compile(rf"(?<![^\s=]){re.escape(str(path))}(?![^\s])")
        sanitized = pattern.sub(display, sanitized)
    return sanitized


def _print_report(
    report: DoctorReport,
    *,
    root: Path,
    registry_size: int,
    output_paths: dict[str, Path],
    manifest_path: Path | None,
) -> None:
    summary = report.summary
    print("PYTHON DESKTOP RELEASE AUDITOR")
    print("==============================")
    print()
    print(f"Project: {root}")
    print(f"Name: {report.project.name or 'unknown'}")
    print("Framework: " + _profile_label(report.project, "framework", report.project.framework))
    print("Packager: " + _profile_label(report.project, "packager", report.project.packager))
    print(
        "Dependency manager: "
        + _profile_label(
            report.project,
            "dependency_manager",
            report.project.dependency_manager,
        )
    )
    print(f"Target: {report.target.id} ({report.target.source.value})")
    print(f"Host: {report.host.os.value}/{report.host.arch}")
    print()
    print("Audit engine: Initialized")
    print(f"Production diagnostic modules: {registry_size} registered")
    print(f"Modules executed: {summary.modules_executed} of {summary.modules_registered}")
    print(f"Checks executed: {summary.checks_total}")
    severity_parts = [
        f"{severity.value}={summary.severity_counts.get(severity, 0)}"
        for severity in Severity.ordered()
        if summary.severity_counts.get(severity, 0)
    ]
    if severity_parts:
        print("Findings: " + ", ".join(severity_parts) + f" ({summary.findings_total} total)")
    else:
        print("Findings: 0")
    print()

    incomplete = (
        summary.modules_executed == 0 or summary.completeness is not CompletenessStatus.COMPLETE
    )
    print(f"Audit status: {'INCOMPLETE' if incomplete else 'COMPLETE'}")
    if summary.modules_executed == 0:
        print("No production diagnostic checks are available in this development version.")
    print()
    readiness = "NOT EVALUATED" if report.readiness is None else report.readiness.status.value
    print(f"Project release readiness: {readiness}")
    if report.readiness is not None and report.readiness.coverage_gaps:
        print("Coverage gaps:")
        for gap in report.readiness.coverage_gaps:
            print(f"  - {gap}")
    policy = "NOT EVALUATED" if report.policy is None else report.policy.result.value
    print(f"Release policy: {policy}")
    print(f"CI mode: {'enabled' if report.ci.enabled else 'disabled'}")
    print(f"Exit code: {report.ci.exit_code}")
    print()

    if report.findings:
        print("Findings:")
        for finding in report.findings[:10]:
            location = f" ({finding.file})" if finding.file else ""
            print(f"  [{finding.severity.value}] {finding.rule_id}: {finding.title}{location}")
        if len(report.findings) > 10:
            print(f"  ... and {len(report.findings) - 10} more")
        print()

    if output_paths:
        print("Reports written:")
        for fmt in (FORMAT_JSON, FORMAT_MARKDOWN, FORMAT_HTML):
            if fmt in output_paths:
                print(f"  {fmt.upper()}: {_display_output_path(output_paths[fmt], root)}")
        if manifest_path is not None:
            print(f"  MANIFEST: {_display_output_path(manifest_path, root)}")
        print()
    else:
        print("Reports: not written (use --output or --ci to write report files).")
        print()

    print("Static audit only: no executable, installer, or target code was run.")
    print("A static audit is not a clean-machine validation.")


def _profile_label(profile: ProjectProfile, kind: str, value: str | None) -> str:
    if value is not None:
        return value
    if any(detection.kind == kind for detection in profile.detections):
        return "ambiguous"
    return "not detected"
