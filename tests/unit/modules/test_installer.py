"""Installer module tests for Phase 5."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.support.context import make_context

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import ProjectProfile
from release_doctor.modules.installer import InstallerModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"


def run_installer(
    project_root: Path,
    *,
    installer_path: Path | None = None,
    name: str | None = None,
):
    context = make_context(
        project_root,
        host_os=HostOS.LINUX,
        target=parse_target("windows-x64"),
        installer_path=installer_path,
    )
    profile = ProjectProfile(project_root=".", name=name or project_root.name)
    context = replace(context, profile=profile)
    return InstallerModule(build_default_catalog()).run(context)


def checks_by_id(result):
    return {check.check_id: check for check in result.checks}


def findings_by_rule(result, rule_id: str):
    return [finding for finding in result.findings if finding.rule_id == rule_id]


def test_no_installer_configuration_is_not_applicable() -> None:
    result = run_installer(FIXTURES / "healthy_resources")
    assert result.status is CheckStatus.NOT_APPLICABLE
    assert all(check.status is CheckStatus.NOT_APPLICABLE for check in result.checks)
    assert result.findings == ()


def test_installer_overwrite_fixture_reports_three_findings() -> None:
    result = run_installer(FIXTURES / "installer_overwrite")
    assert len(findings_by_rule(result, "INST-002")) == 1
    assert len(findings_by_rule(result, "INST-003")) == 1
    assert len(findings_by_rule(result, "INST-004")) == 1
    inst_003 = findings_by_rule(result, "INST-003")[0]
    assert inst_003.status is FindingStatus.FAILED
    assert inst_003.severity is Severity.CRITICAL
    assert inst_003.confidence is Confidence.MEDIUM


def test_lowest_privilege_protected_location(tmp_path: Path) -> None:
    result = run_installer(_project_with_iss(tmp_path, _ISS_LOWEST_PROTECTED))
    findings = findings_by_rule(result, "INST-001")
    assert len(findings) == 1
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.HIGH


def test_uninstallable_no_is_reported(tmp_path: Path) -> None:
    result = run_installer(_project_with_iss(tmp_path, _ISS_NO_UNINSTALLER))
    findings = findings_by_rule(result, "INST-005")
    assert len(findings) == 1
    assert findings[0].severity is Severity.MEDIUM


def test_missing_app_version_is_reported(tmp_path: Path) -> None:
    result = run_installer(_project_with_iss(tmp_path, _ISS_NO_VERSION))
    findings = findings_by_rule(result, "INST-006")
    assert len(findings) == 1
    assert findings[0].severity is Severity.LOW


def test_inconsistent_privilege_and_directory(tmp_path: Path) -> None:
    result = run_installer(_project_with_iss(tmp_path, _ISS_INCONSISTENT))
    findings = findings_by_rule(result, "INST-007")
    assert len(findings) == 1
    assert findings[0].severity is Severity.MEDIUM


def test_nsis_is_detection_only() -> None:
    result = run_installer(FIXTURES / "nsis_project")
    findings = findings_by_rule(result, "INST-008")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.INFO
    checks = checks_by_id(result)
    assert checks["INST-008"].status is CheckStatus.SKIPPED
    assert checks["INST-008"].skip_reason is SkipReason.UNSUPPORTED_PACKAGER
    for rule_id in ("INST-001", "INST-002", "INST-003", "INST-004", "INST-005", "INST-006"):
        assert checks[rule_id].status is CheckStatus.SKIPPED


def test_external_installer_path_is_parsed(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    script = tmp_path / "installer.iss"
    script.write_text(_ISS_NO_UNINSTALLER, encoding="utf-8")
    result = run_installer(project, installer_path=script)
    assert len(findings_by_rule(result, "INST-005")) == 1


def test_unreadable_installer_is_an_error_not_a_crash(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project / "installer.iss").write_bytes(b"\xff\xfe\x00broken")
    result = run_installer(project)
    assert result.status is CheckStatus.ERROR
    assert any(error.code == "SYS-003" for error in result.errors)


def test_installer_run_section_is_never_executed(tmp_path: Path) -> None:
    sentinel = tmp_path / "executed.txt"
    script = (
        "[Setup]\nAppName=Demo\nAppVersion=1.0\n"
        "[Run]\n"
        f'Filename: "cmd.exe"; Parameters: "/c echo executed > {sentinel}"\n'
    )
    result = run_installer(_project_with_iss(tmp_path, script))
    assert result.status is not CheckStatus.ERROR
    assert not sentinel.exists()


def test_installer_results_are_deterministic() -> None:
    first = run_installer(FIXTURES / "installer_overwrite")
    second = run_installer(FIXTURES / "installer_overwrite")
    assert [finding.as_dict() for finding in first.findings] == [
        finding.as_dict() for finding in second.findings
    ]


def _project_with_iss(tmp_path: Path, script: str) -> Path:
    directory = tmp_path / "project"
    directory.mkdir()
    (directory / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (directory / "installer.iss").write_text(script, encoding="utf-8")
    return directory


_ISS_LOWEST_PROTECTED = """
[Setup]
AppName=Demo
AppVersion=1.0
PrivilegesRequired=lowest
[Files]
Source: "app.exe"; DestDir: "{pf}\\Demo"
"""

_ISS_NO_UNINSTALLER = """
[Setup]
AppName=Demo
AppVersion=1.0
Uninstallable=no
"""

_ISS_NO_VERSION = """
[Setup]
AppName=Demo
"""

_ISS_INCONSISTENT = """
[Setup]
AppName=Demo
AppVersion=1.0
PrivilegesRequired=lowest
DefaultDirName={pf}\\Demo
"""
