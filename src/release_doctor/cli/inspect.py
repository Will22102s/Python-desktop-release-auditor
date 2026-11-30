"""``doctor inspect`` implementation.

Phase 2 runs project fingerprinting and prints the detected profile. It does
not run dependency inspection or any release-readiness evaluation.
"""

from __future__ import annotations

import argparse

from release_doctor.cli.context import create_context
from release_doctor.domain.enums import EngineStatus
from release_doctor.engine.registry import ModuleRegistry
from release_doctor.engine.runner import AuditEngine
from release_doctor.io.safe_fs import resolve_directory
from release_doctor.modules.fingerprint import FingerprintModule
from release_doctor.rules.definitions import build_default_catalog


def run_inspect(args: argparse.Namespace) -> int:
    root = resolve_directory(args.path, label="project")
    context = create_context(root=root, target_raw=args.target)
    catalog = build_default_catalog()
    registry = ModuleRegistry()
    registry.register(FingerprintModule(catalog))
    report = AuditEngine(registry, catalog=catalog).run(context, command="doctor inspect")
    profile = report.project

    print("PYTHON DESKTOP RELEASE DOCTOR")
    print("=============================")
    print()
    print(f"Project: {root}")
    print(f"Project name: {profile.name or 'unknown'}")
    print(f"Framework: {profile.framework or 'not detected'}")
    if profile.framework_confidence is not None:
        print(f"Framework confidence: {profile.framework_confidence.value}")
    print(f"Packager: {profile.packager or 'not detected'}")
    if profile.packager_mode is not None:
        print(f"Packager mode: {profile.packager_mode.value}")
    print(f"Dependency manager: {profile.dependency_manager or 'not detected'}")
    print(f"Build backend: {profile.build_backend or 'not detected'}")
    print(f"Python requirement: {profile.python_requires or 'not declared'}")
    print(f"Entry points: {', '.join(profile.entry_points) or 'not detected'}")
    print(f"Target: {report.target.id} ({report.target.source.value})")
    print()
    print("Path validation: OK")
    print(f"Fingerprint findings: {len(report.findings)}")
    for finding in report.findings:
        print(f"  [{finding.severity.value}] {finding.rule_id}: {finding.title}")
    return 0 if report.audit.engine_status is not EngineStatus.FAILED else 3
