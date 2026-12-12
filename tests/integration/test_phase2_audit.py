"""Phase 2 end-to-end audit tests against committed fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
from tests.support.context import make_context

from release_doctor.cli.context import create_context
from release_doctor.domain.enums import CompletenessStatus, EngineStatus, HostOS, ReadinessStatus
from release_doctor.engine.runner import AuditEngine
from release_doctor.modules import build_default_registry
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"
SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))


def run_fixture(name: str, target: str | None = "windows-x64"):
    root = FIXTURES / name
    context = create_context(root=root, target_raw=target)
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    return AuditEngine(registry, catalog=catalog).run(context)


def run_fixture_with_artifact(name: str, artifact: str):
    context = make_context(
        FIXTURES / name,
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=ARTIFACTS / artifact,
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    return AuditEngine(registry, catalog=catalog).run(context)


def test_healthy_pyside6_is_ready() -> None:
    report = run_fixture_with_artifact("healthy_pyside6", "healthy_pyside6")
    assert report.project.framework == "PySide6"
    assert report.project.packager == "PyInstaller"
    # Phase 5 adds signature verification, which needs a Windows verifier.
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert not [
        finding for finding in report.findings if finding.severity.value in {"CRITICAL", "HIGH"}
    ]
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_healthy_tkinter_is_ready() -> None:
    report = run_fixture_with_artifact("healthy_tkinter", "healthy_tkinter")
    assert report.project.framework == "Tkinter"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_ambiguous_frameworks_require_review() -> None:
    report = run_fixture("ambiguous_frameworks")
    assert report.project.framework is None
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any(finding.rule_id == "PROJ-006" for finding in report.findings)


def test_dependency_mismatch_findings() -> None:
    report = run_fixture("dependency_mismatch")
    rule_ids = {finding.rule_id for finding in report.findings}
    assert {"DEP-001", "DEP-006", "DEP-008"} <= rule_ids
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_dynamic_import_is_warning() -> None:
    report = run_fixture("dynamic_import")
    rule_ids = {finding.rule_id for finding in report.findings}
    assert {"DEP-003", "DEP-004"} <= rule_ids
    assert report.readiness is not None
    # Phase 4 makes an absent artifact a coverage gap.
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_unsupported_packager_is_coverage_gap() -> None:
    report = run_fixture("nuitka_project")
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert any(
        skipped.check_id == "SYS-005" and skipped.reason.value == "UNSUPPORTED_PACKAGER"
        for skipped in report.completeness.skipped_checks
    )
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_setup_py_cx_freeze_is_detected_and_is_a_coverage_gap() -> None:
    report = run_fixture("packager_cxfreeze_setup")
    assert report.project.packager == "cx_Freeze"
    assert not [finding for finding in report.findings if finding.rule_id == "PROJ-008"]
    assert any(
        skipped.check_id == "SYS-005" and skipped.reason.value == "UNSUPPORTED_PACKAGER"
        for skipped in report.completeness.skipped_checks
    )
    assert report.completeness.status is CompletenessStatus.PARTIAL
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_setup_py_py2exe_is_detected_and_is_a_coverage_gap() -> None:
    report = run_fixture("packager_py2exe_setup")
    assert report.project.packager == "py2exe"
    assert not [finding for finding in report.findings if finding.rule_id == "PROJ-008"]
    assert any(
        skipped.check_id == "SYS-005" and skipped.reason.value == "UNSUPPORTED_PACKAGER"
        for skipped in report.completeness.skipped_checks
    )
    assert report.completeness.status is CompletenessStatus.PARTIAL
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_project_without_packager_still_reports_proj_008() -> None:
    report = run_fixture("empty_project")
    assert any(finding.rule_id == "PROJ-008" for finding in report.findings)


def test_pyside6_essentials_has_no_dependency_false_positives() -> None:
    report = run_fixture("pyside6_essentials")
    assert not [finding for finding in report.findings if finding.rule_id in {"DEP-001", "DEP-002"}]
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_malformed_metadata_is_partial_not_crash() -> None:
    report = run_fixture("malformed_pyproject")
    assert report.audit.engine_status is EngineStatus.PARTIAL
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert any(finding.rule_id == "SYS-003" for finding in report.findings)
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert str(FIXTURES) not in json.dumps(report.as_dict())


def test_unknown_target_requires_review() -> None:
    report = run_fixture("healthy_pyside6", target=None)
    assert any(finding.rule_id == "PROJ-009" for finding in report.findings)
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any("target platform is unknown" in gap for gap in report.readiness.coverage_gaps)
    assert report.policy is not None
    assert report.policy.result.value == "FAIL"


def test_phase2_results_are_deterministic() -> None:
    first = run_fixture("dependency_mismatch")
    second = run_fixture("dependency_mismatch")
    projection = lambda report: (  # noqa: E731
        [(finding.rule_id, finding.finding_id, finding.file) for finding in report.findings],
        [(check.check_id, check.status.value) for check in report.checks],
        report.readiness.status.value if report.readiness else None,
    )
    assert projection(first) == projection(second)
