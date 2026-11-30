"""``doctor audit`` implementation.

Phase 2 runs fingerprinting and dependency inspection. It still writes no
report files; Phase 6 adds the report writers.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from release_doctor.cli.context import create_context
from release_doctor.domain.enums import CompletenessStatus, EngineStatus, Severity
from release_doctor.domain.models import DoctorReport
from release_doctor.engine.runner import AuditEngine
from release_doctor.io.safe_fs import (
    resolve_directory,
    resolve_optional_directory,
    resolve_optional_file,
)
from release_doctor.modules import build_default_registry
from release_doctor.rules.definitions import build_default_catalog


def run_audit(args: argparse.Namespace, *, command: str) -> int:
    root = resolve_directory(args.path, label="project")
    artifact_root = resolve_optional_directory(args.artifact, label="artifact")
    installer_path = resolve_optional_file(args.installer, label="installer")
    context = create_context(
        root=root,
        target_raw=args.target,
        artifact_root=artifact_root,
        installer_path=installer_path,
        verbose=args.verbose,
    )

    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    engine = AuditEngine(registry, catalog=catalog)
    report = engine.run(context, command=command)
    _print_report(report, root=root, registry_size=len(registry))
    return 0 if report.audit.engine_status is not EngineStatus.FAILED else 3


def _print_report(report: DoctorReport, *, root: Path, registry_size: int) -> None:
    summary = report.summary
    print("PYTHON DESKTOP RELEASE DOCTOR")
    print("=============================")
    print()
    print(f"Project: {root}")
    print(f"Name: {report.project.name or 'unknown'}")
    print(f"Framework: {report.project.framework or 'not detected'}")
    print(f"Packager: {report.project.packager or 'not detected'}")
    print(f"Dependency manager: {report.project.dependency_manager or 'not detected'}")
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
    print()

    if report.findings:
        print("Findings:")
        for finding in report.findings[:10]:
            location = f" ({finding.file})" if finding.file else ""
            print(f"  [{finding.severity.value}] {finding.rule_id}: {finding.title}{location}")
        if len(report.findings) > 10:
            print(f"  ... and {len(report.findings) - 10} more")
        print()

    if summary.modules_executed == 0:
        print("Next: Project fingerprinting will be introduced in Phase 2.")
    else:
        print("Phase 2 implements fingerprinting and dependency inspection.")
        print("Later phases add resources, frameworks, artifacts, security, and reporting.")
