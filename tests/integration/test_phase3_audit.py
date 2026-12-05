"""Phase 3 end-to-end audit tests against committed fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from tests.support.context import make_context

from release_doctor.cli.app import main
from release_doctor.cli.context import create_context
from release_doctor.domain.enums import CompletenessStatus, HostOS, ReadinessStatus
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


def run_path(root: Path, target: str | None = "windows-x64"):
    context = create_context(root=root, target_raw=target)
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    return AuditEngine(registry, catalog=catalog).run(context)


def test_healthy_resources_is_ready() -> None:
    report = run_fixture_with_artifact("healthy_resources", "healthy_resources")
    assert report.project.packager == "PyInstaller"
    # Phase 5 adds signature verification, which needs a Windows verifier.
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert not [finding for finding in report.findings if finding.rule_id.startswith("RES-")]
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_missing_resource_requires_review() -> None:
    report = run_fixture("missing_literal_resource")
    findings = [finding for finding in report.findings if finding.rule_id == "RES-001"]
    assert len(findings) == 1
    assert findings[0].status.value == "FAILED"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_unlisted_data_requires_review() -> None:
    report = run_fixture("unlisted_pyinstaller_data")
    assert any(finding.rule_id == "RES-003" for finding in report.findings)
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_dynamic_resource_is_warning() -> None:
    report = run_fixture("dynamic_resource_path")
    assert any(finding.rule_id == "RES-007" for finding in report.findings)
    assert report.readiness is not None
    # Phase 4 makes an absent artifact a coverage gap.
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_onefile_write_is_warning() -> None:
    report = run_fixture("onefile_meipass_write")
    assert any(finding.rule_id == "RES-004" for finding in report.findings)
    assert report.readiness is not None
    # Phase 4 makes an absent artifact a coverage gap.
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_phase3_results_are_deterministic() -> None:
    first = run_fixture("unlisted_pyinstaller_data")
    second = run_fixture("unlisted_pyinstaller_data")
    projection = lambda report: (  # noqa: E731
        [(finding.rule_id, finding.finding_id, finding.file) for finding in report.findings],
        [(check.check_id, check.status.value) for check in report.checks],
        report.readiness.status.value if report.readiness else None,
    )
    assert projection(first) == projection(second)


def test_cli_audit_runs_five_modules(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["audit", str(FIXTURES / "missing_literal_resource")]) == 1
    captured = capsys.readouterr()
    assert "Modules executed: 7 of 7" in captured.out
    assert "RES-001" in captured.out
    assert "Release policy: FAIL" in captured.out


def test_cli_rules_show_resource_rule(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules", "show", "RES-001"]) == 0
    captured = capsys.readouterr()
    assert "RES-001" in captured.out
    assert "Referenced resource file is missing" in captured.out


def test_report_does_not_leak_absolute_fixture_paths() -> None:
    report = run_fixture("unlisted_pyinstaller_data")
    assert str(FIXTURES) not in json.dumps(report.as_dict())


def test_malformed_spec_is_partial_not_crash(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'MalformedSpec'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text("a = Analysis([\n", encoding="utf-8")
    report = run_path(tmp_path)
    assert report.completeness.status.value == "PARTIAL"
    assert any(
        skipped.check_id == "RES-003" and skipped.reason.value == "INPUT_NOT_PROVIDED"
        for skipped in report.completeness.skipped_checks
    )
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert report.project.packager == "PyInstaller"
