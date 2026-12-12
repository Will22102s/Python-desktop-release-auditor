"""Extended fingerprinting tests for evidence, ranking, and scan bounds."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from tests.support.context import make_context

from release_doctor.domain.enums import Confidence, FindingStatus, Severity, TargetSource
from release_doctor.modules.fingerprint import FingerprintModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "projects"


def run_fingerprint(fixture: Path, target: str | None = "windows-x64"):
    catalog = build_default_catalog()
    context = make_context(fixture, target=parse_target(target))
    return FingerprintModule(catalog).run(context)


def detection(profile, kind: str, value: str | None = None):
    for item in profile.detections:
        if item.kind == kind and (value is None or item.value == value):
            return item
    return None


def test_poetry_manager_has_high_confidence_and_lock_evidence() -> None:
    result = run_fingerprint(FIXTURES / "poetry_project")
    profile = result.project_profile
    assert profile is not None
    assert profile.dependency_manager == "Poetry"
    assert profile.dependency_manager_confidence is Confidence.HIGH
    manager = detection(profile, "dependency_manager", "Poetry")
    assert manager is not None
    assert {item.source for item in manager.evidence} >= {
        "poetry.lock",
        "pyproject.toml [tool.poetry]",
    }


def test_uv_manager_is_detected_from_lock_and_config() -> None:
    result = run_fingerprint(FIXTURES / "uv_project")
    profile = result.project_profile
    assert profile is not None
    assert profile.dependency_manager == "uv"
    assert profile.dependency_manager_confidence is Confidence.HIGH
    assert profile.python_version == "3.12"


def test_build_backend_confidence_is_high_for_declaration() -> None:
    result = run_fingerprint(FIXTURES / "flit_project")
    profile = result.project_profile
    assert profile is not None
    assert profile.build_backend == "Flit"
    assert profile.build_backend_confidence is Confidence.HIGH


def test_packager_dependency_alone_is_medium_confidence() -> None:
    result = run_fingerprint(FIXTURES / "pyinstaller_dependency_only")
    profile = result.project_profile
    assert profile is not None
    assert profile.packager == "PyInstaller"
    assert profile.packager_confidence is Confidence.MEDIUM
    packager = detection(profile, "packager", "PyInstaller")
    assert packager is not None
    assert "dependency pyinstaller" in {item.source for item in packager.evidence}


def test_conflicting_managers_frameworks_and_entry_points_are_not_guessed() -> None:
    result = run_fingerprint(FIXTURES / "conflicting_managers_and_frameworks")
    profile = result.project_profile
    assert profile is not None

    assert profile.dependency_manager is None
    assert profile.framework is None
    assert profile.packager is None
    assert set(profile.frameworks) == {"PyQt6", "PySide6"}
    assert set(profile.entry_points) == {"app.py", "main.py"}

    ambiguity_fields = {ambiguity.field for ambiguity in profile.ambiguities}
    assert {"dependency_manager", "framework"} <= ambiguity_fields

    manager = detection(profile, "dependency_manager", "Poetry")
    assert manager is not None
    assert set(manager.alternatives) >= {"uv", "pip"}
    assert any(item.source == "poetry.lock" for item in manager.evidence)

    framework = detection(profile, "framework", "PySide6")
    assert framework is not None
    assert "PyQt6" in framework.alternatives

    rule_ids = {finding.rule_id for finding in result.findings}
    assert {"PROJ-005", "PROJ-006"} <= rule_ids


def test_one_high_confidence_manager_can_be_primary_with_requirements_export(
    tmp_path: Path,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.poetry]\nname = 'PoetryExportApp'\nversion = '1.0.0'\n\n"
        "[tool.poetry.dependencies]\npython = '^3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "poetry.lock").write_text("", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("requests==2.32.3\n", encoding="utf-8")
    (tmp_path / "main.py").write_text("print('ok')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    profile = result.project_profile
    assert profile is not None
    assert profile.dependency_manager == "Poetry"
    assert any(ambiguity.field == "dependency_manager" for ambiguity in profile.ambiguities)


def test_poetry_declared_dependency_is_framework_evidence(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[tool.poetry]\nname = 'PoetryGui'\nversion = '1.0.0'\n\n"
        "[tool.poetry.dependencies]\npython = '^3.11'\nPySide6 = '^6.6'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('no import')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    profile = result.project_profile
    assert profile is not None
    assert profile.framework == "PySide6"
    assert profile.framework_confidence is Confidence.MEDIUM
    framework = detection(profile, "framework", "PySide6")
    assert framework is not None
    assert "pyproject.toml [tool.poetry.dependencies]" in {
        item.source for item in framework.evidence
    }


def test_false_positive_fixture_ignores_readme_tests_venv_and_vendor() -> None:
    result = run_fingerprint(FIXTURES / "false_positive")
    profile = result.project_profile
    assert profile is not None
    assert profile.frameworks == ("Tkinter",)
    assert profile.framework == "Tkinter"


def test_declared_entry_point_outranks_convention() -> None:
    result = run_fingerprint(FIXTURES / "poetry_project")
    profile = result.project_profile
    assert profile is not None
    candidate = profile.entry_point_candidates[0]
    assert candidate.path == "poetry_app/main.py"
    assert candidate.source == "declared"
    assert candidate.confidence is Confidence.HIGH


def test_main_guard_entry_point_is_medium_confidence() -> None:
    result = run_fingerprint(FIXTURES / "standard_setuptools")
    profile = result.project_profile
    assert profile is not None
    candidate = profile.entry_point_candidates[0]
    assert candidate.path == "main.py"
    assert candidate.source == "main-guard"
    assert candidate.confidence is Confidence.MEDIUM


def test_target_is_inferred_from_os_classifier() -> None:
    result = run_fingerprint(FIXTURES / "windows_classifier", target=None)
    profile = result.project_profile
    assert profile is not None
    assert profile.target is not None
    assert profile.target.id == "windows-unknown"
    assert profile.target.source is TargetSource.INFERRED
    assert any(ambiguity.field == "target" for ambiguity in profile.ambiguities) is False


def test_explicit_target_overrides_inference() -> None:
    result = run_fingerprint(FIXTURES / "windows_classifier", target="linux-x64")
    profile = result.project_profile
    assert profile is not None
    assert profile.target is None
    assert any(ambiguity.field == "target" for ambiguity in profile.ambiguities) is False


def test_linux_classifier_infers_a_target_coverage_finding() -> None:
    result = run_fingerprint(FIXTURES / "linux_classifier", target=None)
    profile = result.project_profile
    assert profile is not None
    assert profile.target is not None
    assert profile.target.id == "linux-unknown"
    assert profile.target.source is TargetSource.INFERRED
    finding = next(item for item in result.findings if item.rule_id == "PROJ-012")
    assert finding.status is FindingStatus.WARNING
    assert finding.severity is Severity.HIGH


def test_explicit_non_windows_target_reports_coverage_finding() -> None:
    result = run_fingerprint(FIXTURES / "healthy_pyside6", target="linux-x64")
    finding = next(item for item in result.findings if item.rule_id == "PROJ-012")
    assert finding.status is FindingStatus.WARNING
    assert "linux-x64" in finding.evidence[0].summary


def test_windows_target_has_no_coverage_finding() -> None:
    result = run_fingerprint(FIXTURES / "windows_classifier")
    assert not any(item.rule_id == "PROJ-012" for item in result.findings)


def test_unknown_target_reports_proj_009_without_proj_012() -> None:
    result = run_fingerprint(FIXTURES / "healthy_pyside6", target=None)
    rule_ids = {item.rule_id for item in result.findings}
    assert "PROJ-009" in rule_ids
    assert "PROJ-012" not in rule_ids


def test_nested_project_root_is_reported_as_ambiguity() -> None:
    result = run_fingerprint(FIXTURES / "nested_projects")
    profile = result.project_profile
    assert profile is not None
    assert any(ambiguity.field == "project_root" for ambiguity in profile.ambiguities)


def test_invalid_python_source_is_recorded_not_fatal(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'BrokenSource'\nversion = '1.0.0'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("def broken(:\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    profile = result.project_profile
    assert profile is not None
    assert profile.scan.complete is False
    assert profile.scan.parse_errors


def test_symlink_is_skipped_and_not_read(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("symlink creation may require elevated privileges on Windows")
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'SymlinkApp'\nversion = '1.0.0'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('ok')\n", encoding="utf-8")
    outside = tmp_path.parent / "outside_gui.py"
    outside.write_text("import PySide6\n", encoding="utf-8")
    link = tmp_path / "linked.py"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlink creation is unavailable")
    result = run_fingerprint(tmp_path)
    profile = result.project_profile
    assert profile is not None
    assert profile.scan.files_skipped >= 1
    assert profile.framework is None


def test_fingerprint_is_deterministic() -> None:
    first = run_fingerprint(FIXTURES / "poetry_project")
    second = run_fingerprint(FIXTURES / "poetry_project")
    assert first.project_profile is not None
    assert second.project_profile is not None
    assert [item.as_dict() for item in first.project_profile.detections] == [
        item.as_dict() for item in second.project_profile.detections
    ]
    assert first.project_profile.entry_points == second.project_profile.entry_points
    assert first.project_profile.scan == second.project_profile.scan


def test_dynamic_version_warning_is_surfaced(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'DynamicApp'\ndynamic = ['version']\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('ok')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    profile = result.project_profile
    assert profile is not None
    assert any("dynamic" in warning for warning in profile.scan.warnings)


def test_empty_project_is_honest(tmp_path: Path) -> None:
    result = run_fingerprint(tmp_path)
    profile = result.project_profile
    assert profile is not None
    assert profile.name == tmp_path.name
    assert profile.framework is None
    assert profile.packager is None
    assert profile.scan.complete is True
    rule_ids = {finding.rule_id for finding in result.findings}
    assert {"PROJ-001", "PROJ-008"} <= rule_ids
