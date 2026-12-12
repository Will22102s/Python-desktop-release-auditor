"""Framework deployment module tests."""

from __future__ import annotations

import os
import shutil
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
from release_doctor.modules.framework import FrameworkModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"


def run_framework(
    root: Path,
    *,
    framework: str | None = None,
    frameworks: tuple[str, ...] = (),
    artifact: Path | None = None,
    target: str = "windows-x64",
    host_os: HostOS = HostOS.LINUX,
):
    context = make_context(
        root,
        host_os=host_os,
        target=parse_target(target),
        artifact_root=artifact,
    )
    profile = ProjectProfile(
        project_root=".",
        name=root.name,
        framework=framework,
        framework_confidence=Confidence.HIGH if framework else None,
        frameworks=frameworks,
    )
    context = replace(context, profile=profile)
    return FrameworkModule(build_default_catalog()).run(context)


def checks_by_id(result):
    return {check.check_id: check for check in result.checks}


def findings_by_rule(result, rule_id: str):
    return [finding for finding in result.findings if finding.rule_id == rule_id]


def test_qt_artifact_checks_pass_for_healthy_pyside6() -> None:
    result = run_framework(
        FIXTURES / "healthy_pyside6",
        framework="PySide6",
        artifact=ARTIFACTS / "healthy_pyside6",
    )
    checks = checks_by_id(result)
    assert checks["QT-001"].status is CheckStatus.PASSED
    assert checks["QT-002"].status is CheckStatus.PASSED
    assert checks["QT-003"].status is CheckStatus.NOT_APPLICABLE
    assert not findings_by_rule(result, "QT-001")


def test_missing_platform_plugin_is_failed_high() -> None:
    result = run_framework(
        FIXTURES / "broken_pyside6",
        framework="PySide6",
        artifact=ARTIFACTS / "broken_pyside6",
    )
    findings = findings_by_rule(result, "QT-001")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.HIGH
    assert checks_by_id(result)["QT-001"].status is CheckStatus.FAILED


def test_missing_qt_core_library_is_failed_high(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    shutil.copytree(ARTIFACTS / "healthy_pyside6", artifact)
    (artifact / "PySide6" / "Qt6Core.dll").unlink()
    result = run_framework(
        FIXTURES / "healthy_pyside6",
        framework="PySide6",
        artifact=artifact,
    )
    findings = findings_by_rule(result, "QT-002")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.HIGH


def test_missing_image_plugin_is_warning() -> None:
    result = run_framework(
        FIXTURES / "broken_pyqt6",
        framework="PyQt6",
        artifact=ARTIFACTS / "healthy_pyqt6",
    )
    findings = findings_by_rule(result, "QT-003")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.MEDIUM
    assert findings[0].confidence is Confidence.MEDIUM


def test_qt_plugin_path_mismatch_is_warning(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        "from PySide6.QtCore import QCoreApplication\n"
        "QCoreApplication.addLibraryPath('missing/plugins')\n",
        encoding="utf-8",
    )
    result = run_framework(
        tmp_path,
        framework="PySide6",
        artifact=ARTIFACTS / "healthy_pyside6",
    )
    findings = findings_by_rule(result, "QT-004")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING


def test_missing_qml_file_is_warning(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        "from PySide6.QtQml import QQmlApplicationEngine\n"
        "engine = QQmlApplicationEngine()\n"
        "engine.load('ui/main.qml')\n",
        encoding="utf-8",
    )
    result = run_framework(
        tmp_path,
        framework="PySide6",
        artifact=ARTIFACTS / "healthy_pyside6",
    )
    findings = findings_by_rule(result, "QT-005")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING


def test_missing_translation_file_is_warning(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        "from PySide6.QtCore import QTranslator\n"
        "translator = QTranslator()\n"
        "translator.load('app_fr')\n",
        encoding="utf-8",
    )
    result = run_framework(
        tmp_path,
        framework="PySide6",
        artifact=ARTIFACTS / "healthy_pyside6",
    )
    findings = findings_by_rule(result, "QT-006")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.LOW


def test_missing_custom_tk_theme_is_warning(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text(
        "import tkinter as tk\n"
        "from tkinter import ttk\n"
        "root = tk.Tk()\n"
        "style = ttk.Style()\n"
        "style.theme_use('mytheme')\n",
        encoding="utf-8",
    )
    result = run_framework(
        tmp_path,
        framework="Tkinter",
        artifact=ARTIFACTS / "healthy_tkinter",
    )
    findings = findings_by_rule(result, "TK-003")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.LOW


def test_partial_artifact_does_not_claim_a_missing_qt_plugin(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    shutil.copytree(ARTIFACTS / "broken_pyside6", artifact)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    os.symlink(outside, artifact / "linked.txt")
    result = run_framework(
        FIXTURES / "broken_pyside6",
        framework="PySide6",
        artifact=artifact,
    )
    check = checks_by_id(result)["QT-001"]
    # A skipped entry could conceal the plugin, so absence is not claimed.
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    assert not findings_by_rule(result, "QT-001")


def test_no_artifact_skips_qt_checks_without_findings() -> None:
    result = run_framework(FIXTURES / "healthy_pyside6", framework="PySide6")
    checks = checks_by_id(result)
    for rule_id in ("QT-001", "QT-002", "QT-003", "QT-004", "QT-005", "QT-006"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.INPUT_NOT_PROVIDED
    assert not [finding for finding in result.findings if finding.rule_id.startswith("QT-")]
    assert result.status is CheckStatus.SKIPPED
    assert result.skip_reason is SkipReason.INPUT_NOT_PROVIDED


def test_non_qt_project_has_not_applicable_qt_checks() -> None:
    result = run_framework(FIXTURES / "healthy_resources")
    checks = checks_by_id(result)
    assert checks["QT-001"].status is CheckStatus.NOT_APPLICABLE
    assert checks["TK-001"].status is CheckStatus.NOT_APPLICABLE
    assert checks["FLET-001"].status is CheckStatus.NOT_APPLICABLE


def test_declared_qt_without_import_skips_qt_artifact_checks(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "DeclaredQt"\ndependencies = ["PySide6>=6.6"]\n',
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('no Qt import')\n", encoding="utf-8")
    result = run_framework(
        tmp_path,
        framework="PySide6",
        artifact=ARTIFACTS / "broken_pyside6",
    )
    check = checks_by_id(result)["QT-001"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.PROFILE_AMBIGUOUS
    assert not findings_by_rule(result, "QT-001")


def test_ambiguous_qt_findings_lower_confidence() -> None:
    result = run_framework(
        FIXTURES / "ambiguous_frameworks",
        frameworks=("PySide6", "PyQt6"),
        artifact=ARTIFACTS / "broken_pyside6",
    )
    findings = findings_by_rule(result, "QT-001")
    assert len(findings) == 1
    assert findings[0].confidence is Confidence.MEDIUM


def test_tkinter_artifact_checks_pass() -> None:
    result = run_framework(
        FIXTURES / "healthy_tkinter",
        framework="Tkinter",
        artifact=ARTIFACTS / "healthy_tkinter",
    )
    checks = checks_by_id(result)
    assert checks["TK-001"].status is CheckStatus.PASSED
    assert checks["TK-002"].status is CheckStatus.PASSED
    assert not findings_by_rule(result, "TK-001")


def test_missing_tcl_tk_data_and_icon_are_reported() -> None:
    result = run_framework(
        FIXTURES / "broken_tkinter",
        framework="Tkinter",
        artifact=ARTIFACTS / "broken_tkinter",
    )
    tk_001 = findings_by_rule(result, "TK-001")
    tk_002 = findings_by_rule(result, "TK-002")
    assert len(tk_001) == 1
    assert tk_001[0].severity is Severity.HIGH
    assert tk_001[0].confidence is Confidence.HIGH
    assert len(tk_002) == 1
    assert tk_002[0].severity is Severity.MEDIUM
    assert tk_002[0].confidence is Confidence.HIGH


def test_healthy_flet_has_no_flet_findings() -> None:
    result = run_framework(FIXTURES / "healthy_flet", framework="Flet")
    checks = checks_by_id(result)
    assert checks["FLET-001"].status is CheckStatus.NOT_APPLICABLE
    assert checks["FLET-002"].status is CheckStatus.PASSED
    assert checks["FLET-003"].status is CheckStatus.PASSED
    assert not findings_by_rule(result, "FLET-002")
    assert not findings_by_rule(result, "FLET-003")


def test_broken_flet_reports_extension_and_asset() -> None:
    result = run_framework(FIXTURES / "broken_flet", framework="Flet")
    flet_002 = findings_by_rule(result, "FLET-002")
    flet_003 = findings_by_rule(result, "FLET-003")
    assert len(flet_002) == 1
    assert flet_002[0].severity is Severity.MEDIUM
    assert flet_002[0].confidence is Confidence.MEDIUM
    assert len(flet_003) == 1
    assert flet_003[0].severity is Severity.MEDIUM


def test_flet_build_is_skipped_unsupported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "BuildApp"\ndependencies = ["flet>=0.24"]\n'
        '[tool.flet]\nproduct = "BuildApp"\n',
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import flet as ft\n", encoding="utf-8")
    result = run_framework(tmp_path, framework="Flet")
    check = checks_by_id(result)["FLET-001"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.UNSUPPORTED_PACKAGER
    info = findings_by_rule(result, "FLET-001")
    assert len(info) == 1
    assert info[0].status is FindingStatus.INFO


def test_framework_results_are_deterministic() -> None:
    first = run_framework(
        FIXTURES / "broken_pyside6",
        framework="PySide6",
        artifact=ARTIFACTS / "broken_pyside6",
    )
    second = run_framework(
        FIXTURES / "broken_pyside6",
        framework="PySide6",
        artifact=ARTIFACTS / "broken_pyside6",
    )
    projection = lambda result: (  # noqa: E731
        [(finding.rule_id, finding.fingerprint) for finding in result.findings],
        [(check.check_id, check.status.value) for check in result.checks],
    )
    assert projection(first) == projection(second)
