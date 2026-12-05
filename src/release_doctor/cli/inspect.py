"""``doctor inspect`` implementation.

Phase 2 fingerprints the project and prints the detected profile. It does not
run dependency inspection or any release-readiness evaluation.
"""

from __future__ import annotations

import argparse

from release_doctor.cli.config import load_config
from release_doctor.cli.context import create_context
from release_doctor.domain.enums import EngineStatus, TargetSource
from release_doctor.domain.models import Detection, DoctorReport, ProjectProfile
from release_doctor.engine.registry import ModuleRegistry
from release_doctor.engine.runner import AuditEngine
from release_doctor.io.safe_fs import resolve_directory
from release_doctor.modules.fingerprint import FingerprintModule
from release_doctor.rules.definitions import build_default_catalog


def run_inspect(args: argparse.Namespace) -> int:
    root = resolve_directory(args.path, label="project")
    config = load_config(root, explicit_path=getattr(args, "config", None))
    exclude_dirs = (
        _parse_excludes(args.exclude) if args.exclude is not None else config.exclude_dirs
    )
    context = create_context(
        root=root,
        target_raw=args.target,
        verbose=args.verbose,
        exclude_dirs=exclude_dirs,
        limits=config.limits,
    )
    catalog = build_default_catalog()
    registry = ModuleRegistry()
    registry.register(FingerprintModule(catalog))
    report = AuditEngine(registry, catalog=catalog).run(context, command="doctor inspect")
    profile = report.project
    fingerprint_failed = any(
        finding.rule_id in {"SYS-002", "SYS-003", "SYS-004"} for finding in report.findings
    )

    print("PYTHON DESKTOP RELEASE AUDITOR")
    print("==============================")
    print()
    print(f"Project: {root}")
    print("Path validation: OK")
    print()
    _print_project(profile, failed=fingerprint_failed)
    _print_python(profile, report)
    _print_dependency_manager(profile, verbose=args.verbose)
    _print_build_backend(profile, verbose=args.verbose)
    _print_packaging(profile, verbose=args.verbose)
    _print_frameworks(profile, verbose=args.verbose)
    _print_entry_points(profile, verbose=args.verbose)
    _print_environment(profile, report, verbose=args.verbose)
    _print_scan(profile, report, failed=fingerprint_failed)
    print()
    print(f"Fingerprint findings: {len(report.findings)}")
    for finding in report.findings:
        location = f" ({finding.file})" if finding.file else ""
        print(f"  [{finding.severity.value}] {finding.rule_id}: {finding.title}{location}")
    return 0 if report.audit.engine_status is not EngineStatus.FAILED else 3


def _parse_excludes(raw: str | None) -> tuple[str, ...]:
    if raw is None:
        return ()
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _print_project(profile: ProjectProfile, *, failed: bool) -> None:
    print("PROJECT")
    print("-------")
    if failed:
        print("Name: unknown (fingerprinting did not complete)")
        print("Version: unknown")
    else:
        print(f"Name: {profile.name or 'unknown'}")
        print(f"Version: {profile.version or 'not declared'}")
    print(f"Root: {profile.project_root}")
    print()


def _print_python(profile: ProjectProfile, report: DoctorReport) -> None:
    print("PYTHON")
    print("------")
    print(f"Declared requirement: {profile.python_requires or 'not declared'}")
    print(f"Local project interpreter: {profile.python_version or 'not declared'}")
    print(f"Inspection interpreter: {report.host.python_version}")
    print()


def _print_dependency_manager(profile: ProjectProfile, *, verbose: bool) -> None:
    print("DEPENDENCY MANAGEMENT")
    print("---------------------")
    label = profile.dependency_manager or (
        "ambiguous" if _has_kind(profile, "dependency_manager") else "not detected"
    )
    print(f"Detected: {label}")
    detection = _detection(profile, "dependency_manager", profile.dependency_manager)
    if detection is not None:
        print(f"Confidence: {detection.confidence.value}")
        _print_evidence(detection, verbose=verbose)
    elif _has_kind(profile, "dependency_manager"):
        _print_ambiguous_candidates(profile, "dependency_manager")
    alternatives = _alternatives(profile, "dependency_manager", profile.dependency_manager)
    if alternatives:
        print("Additional candidates: " + ", ".join(alternatives))
    print()


def _print_build_backend(profile: ProjectProfile, *, verbose: bool) -> None:
    print("BUILD BACKEND")
    print("-------------")
    print(f"Detected: {profile.build_backend or 'not declared'}")
    detection = _detection(profile, "build_backend", profile.build_backend)
    if detection is not None:
        print(f"Confidence: {detection.confidence.value}")
        _print_evidence(detection, verbose=verbose)
    print()


def _print_packaging(profile: ProjectProfile, *, verbose: bool) -> None:
    print("DESKTOP PACKAGING")
    print("-----------------")
    label = profile.packager or ("ambiguous" if _has_kind(profile, "packager") else "not detected")
    print(f"Detected: {label}")
    if profile.packager_mode is not None:
        print(f"Mode: {profile.packager_mode.value}")
    detection = _detection(profile, "packager", profile.packager)
    if detection is not None:
        print(f"Confidence: {detection.confidence.value}")
        _print_evidence(detection, verbose=verbose)
    elif _has_kind(profile, "packager"):
        _print_ambiguous_candidates(profile, "packager")
    alternatives = _alternatives(profile, "packager", profile.packager)
    if alternatives:
        print("Additional candidates: " + ", ".join(alternatives))
    print()


def _print_frameworks(profile: ProjectProfile, *, verbose: bool) -> None:
    print("GUI FRAMEWORK")
    print("-------------")
    label = (profile.framework or "ambiguous") if profile.frameworks else "not detected"
    print(f"Framework: {label}")
    print(f"Primary candidate: {label}")
    detection = _detection(profile, "framework", profile.framework)
    if detection is not None:
        print(f"Confidence: {detection.confidence.value}")
        _print_evidence(detection, verbose=verbose)
    elif profile.frameworks:
        _print_ambiguous_candidates(profile, "framework")
    additional = tuple(item for item in profile.frameworks if item != profile.framework)
    print("Additional frameworks: " + (", ".join(additional) if additional else "None"))
    print()


def _print_entry_points(profile: ProjectProfile, *, verbose: bool) -> None:
    print("ENTRY POINTS")
    print("------------")
    if not profile.entry_point_candidates:
        print("None detected")
        print()
        return
    for candidate in profile.entry_point_candidates:
        print(f"{candidate.path}")
        print(f"  Confidence: {candidate.confidence.value}")
        print(f"  Source: {candidate.source}")
        if verbose:
            print(f"  Detail: {candidate.detail}")
    print()


def _print_environment(
    profile: ProjectProfile,
    report: DoctorReport,
    *,
    verbose: bool,
) -> None:
    print("ENVIRONMENT")
    print("-----------")
    print(f"Host: {report.host.os.value} {report.host.arch}")
    print(f"Target: {report.target.id} ({report.target.source.value})")
    if report.target.source is TargetSource.EXPLICIT:
        print("Target evidence: user-provided --target")
    else:
        detection = _detection(profile, "target", report.target.id)
        if detection is not None:
            evidence = "; ".join(item.source for item in detection.evidence)
            print(f"Target evidence: {evidence}")
        elif report.target.source is TargetSource.UNKNOWN:
            print("Target evidence: none; target remains unknown")
        if verbose and detection is not None:
            for item in detection.evidence:
                print(f"  {item.source}: {item.detail}")
    print()


def _print_scan(
    profile: ProjectProfile,
    report: DoctorReport,
    *,
    failed: bool,
) -> None:
    scan = profile.scan
    print("FINGERPRINT RESULT")
    print("------------------")
    complete = scan.complete and not failed
    print(f"Scan status: {'COMPLETE' if complete else 'INCOMPLETE'}")
    print(f"Files inspected: {scan.files_inspected}")
    print(f"Files skipped: {scan.files_skipped}")
    print(f"Conflicts: {len(profile.conflicts)}")
    for conflict in profile.conflicts:
        print(f"  - {conflict}")
    warnings = list(scan.warnings)
    warnings.extend(scan.parse_errors)
    if failed:
        warnings.extend(
            f"{finding.rule_id}: {finding.title}"
            for finding in report.findings
            if finding.rule_id in {"SYS-002", "SYS-003", "SYS-004"}
        )
    print(f"Warnings: {len(warnings)}")
    for warning in warnings:
        print(f"  - {warning}")


def _has_kind(profile: ProjectProfile, kind: str) -> bool:
    return any(detection.kind == kind for detection in profile.detections)


def _print_ambiguous_candidates(profile: ProjectProfile, kind: str) -> None:
    print("Candidates:")
    for detection in profile.detections:
        if detection.kind == kind:
            print(f"  {detection.value} ({detection.confidence.value})")


def _detection(
    profile: ProjectProfile,
    kind: str,
    value: str | None,
) -> Detection | None:
    if value is None:
        return None
    for detection in profile.detections:
        if detection.kind == kind and detection.value == value:
            return detection
    return None


def _alternatives(
    profile: ProjectProfile,
    kind: str,
    value: str | None,
) -> tuple[str, ...]:
    detection = _detection(profile, kind, value)
    return () if detection is None else detection.alternatives


def _print_evidence(detection: Detection, *, verbose: bool) -> None:
    for item in detection.evidence:
        line = f" (line {item.line})" if item.line is not None else ""
        print(f"Evidence: {item.source}{line}")
        if verbose:
            print(f"  {item.detail}")
