"""Phase 4 end-to-end audit tests against framework and artifact fixtures."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import jsonschema
import pytest
from tests.support.context import make_context

from release_doctor.cli.app import main
from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    HostOS,
    PolicyResult,
    ReadinessStatus,
    SkipReason,
)
from release_doctor.engine.runner import AuditEngine
from release_doctor.modules import build_default_registry
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"
SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))


def run_fixture(name: str, *, target: str | None = "windows-x64"):
    context = make_context(
        FIXTURES / name,
        target=parse_target(target) if target else None,
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    return AuditEngine(registry, catalog=catalog).run(context)


def run_with_artifact(
    name: str,
    artifact: str,
    *,
    target: str = "windows-x64",
    host_os: HostOS = HostOS.WINDOWS,
):
    context = make_context(
        FIXTURES / name,
        host_os=host_os,
        target=parse_target(target),
        artifact_root=ARTIFACTS / artifact,
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    return AuditEngine(registry, catalog=catalog).run(context)


def checks_by_id(report):
    return {check.check_id: check for check in report.checks}


def findings_by_rule(report, rule_id: str):
    return [finding for finding in report.findings if finding.rule_id == rule_id]


def test_healthy_pyside6_artifact_is_ready() -> None:
    report = run_with_artifact("healthy_pyside6", "healthy_pyside6")
    assert report.project.framework == "PySide6"
    # Phase 5 adds signature verification, which needs a Windows verifier.
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert not [finding for finding in report.findings if finding.rule_id.startswith("QT-")]
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_broken_pyside6_missing_platform_plugin() -> None:
    report = run_with_artifact("broken_pyside6", "broken_pyside6")
    findings = findings_by_rule(report, "QT-001")
    assert len(findings) == 1
    assert findings[0].status.value == "FAILED"
    assert findings[0].severity.value == "HIGH"
    assert findings[0].confidence.value == "HIGH"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_healthy_pyqt6_artifact_is_ready() -> None:
    report = run_with_artifact("healthy_pyqt6", "healthy_pyqt6")
    assert report.project.framework == "PyQt6"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_broken_pyqt6_keeps_resource_findings_without_qt_findings() -> None:
    report = run_with_artifact("broken_pyqt6", "broken_pyqt6")
    rule_ids = {finding.rule_id for finding in report.findings}
    assert {"RES-001", "RES-002"} <= rule_ids
    assert not {rule_id for rule_id in rule_ids if rule_id.startswith("QT-")}


def test_healthy_tkinter_artifact_is_ready() -> None:
    report = run_with_artifact("healthy_tkinter", "healthy_tkinter")
    assert report.project.framework == "Tkinter"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert not [finding for finding in report.findings if finding.rule_id.startswith("TK-")]


def test_broken_tkinter_reports_tcl_tk_and_icon() -> None:
    report = run_with_artifact("broken_tkinter", "broken_tkinter")
    rule_ids = {finding.rule_id for finding in report.findings}
    assert {"TK-001", "TK-002"} <= rule_ids
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_healthy_flet_has_no_failed_findings() -> None:
    report = run_fixture("healthy_flet")
    assert report.project.framework == "Flet"
    assert not [finding for finding in report.findings if finding.status.value == "FAILED"]
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_broken_flet_reports_extension_and_asset() -> None:
    report = run_fixture("broken_flet")
    rule_ids = {finding.rule_id for finding in report.findings}
    assert {"FLET-002", "FLET-003"} <= rule_ids
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_artifact_wrong_arch_is_review_required() -> None:
    report = run_with_artifact("artifact_wrong_arch", "artifact_wrong_arch")
    findings = findings_by_rule(report, "ART-002")
    assert len(findings) == 1
    assert findings[0].severity.value == "HIGH"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_unsigned_windows_artifact_has_no_phase4_failures() -> None:
    report = run_with_artifact("unsigned_windows_artifact", "unsigned_windows_artifact")
    assert not [
        finding
        for finding in report.findings
        if finding.rule_id.startswith("ART-") and finding.status.value == "FAILED"
    ]
    findings = findings_by_rule(report, "SEC-006")
    assert len(findings) == 1
    assert findings[0].severity.value == "HIGH"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_qt_project_without_artifact_skips_qt_checks() -> None:
    report = run_fixture("healthy_pyside6")
    assert not [finding for finding in report.findings if finding.rule_id.startswith("QT-")]
    check = checks_by_id(report)["QT-001"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.INPUT_NOT_PROVIDED
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_linux_host_does_not_grant_ready_for_windows_only_check() -> None:
    report = run_with_artifact(
        "healthy_pyside6",
        "healthy_pyside6",
        host_os=HostOS.LINUX,
    )
    check = checks_by_id(report)["ART-007"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_phase4_results_are_deterministic() -> None:
    first = run_with_artifact("broken_pyside6", "broken_pyside6")
    second = run_with_artifact("broken_pyside6", "broken_pyside6")
    projection = lambda report: (  # noqa: E731
        [(finding.rule_id, finding.finding_id, finding.file) for finding in report.findings],
        [(check.check_id, check.status.value) for check in report.checks],
        report.readiness.status.value if report.readiness else None,
    )
    assert projection(first) == projection(second)


def test_report_does_not_leak_absolute_fixture_paths() -> None:
    report = run_with_artifact("broken_pyside6", "broken_pyside6")
    assert str(FIXTURES) not in json.dumps(report.as_dict())
    assert str(ARTIFACTS) not in json.dumps(report.as_dict())


def test_symlinked_artifact_is_partial_and_review_required(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    shutil.copytree(ARTIFACTS / "healthy_pyside6", artifact)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    os.symlink(outside, artifact / "linked.txt")

    context = make_context(
        FIXTURES / "healthy_pyside6",
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    catalog = build_default_catalog()
    report = AuditEngine(build_default_registry(catalog), catalog=catalog).run(context)

    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    # A benign skipped symlink is a coverage limitation, not an engine error.
    assert not [finding for finding in report.findings if finding.rule_id == "SYS-003"]
    assert any(
        check.status is CheckStatus.SKIPPED
        and check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
        for check in report.checks
    )
    # The default policy still fails an incomplete audit.
    assert report.policy is not None
    assert report.policy.result is PolicyResult.FAIL
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_cli_audit_with_artifact_reports_framework_findings(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert (
        main(
            [
                "audit",
                str(FIXTURES / "broken_pyside6"),
                "--artifact",
                str(ARTIFACTS / "broken_pyside6"),
                "--target",
                "windows-x64",
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert "Modules executed: 7 of 7" in captured.out
    assert "QT-001" in captured.out
    assert "Release policy: FAIL" in captured.out


def test_cli_rules_list_includes_phase4_rules(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules", "list"]) == 0
    captured = capsys.readouterr()
    for rule_id in ("QT-001", "TK-001", "FLET-001", "ART-001"):
        assert rule_id in captured.out
