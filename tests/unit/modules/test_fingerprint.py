"""Fingerprint module tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.support.context import make_context

from release_doctor.domain.enums import Confidence
from release_doctor.domain.errors import DiagnosticModuleError
from release_doctor.modules.fingerprint import FingerprintModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "projects"


def run_fingerprint(fixture: Path, target: str | None = "windows-x64"):
    catalog = build_default_catalog()
    context = make_context(fixture, target=parse_target(target))
    return FingerprintModule(catalog).run(context)


def test_healthy_pyside6_profile() -> None:
    result = run_fingerprint(FIXTURES / "healthy_pyside6")
    profile = result.project_profile
    assert profile is not None
    assert profile.name == "AcmeNotes"
    assert profile.framework == "PySide6"
    assert profile.framework_confidence is Confidence.HIGH
    assert profile.packager == "PyInstaller"
    assert profile.packager_mode is not None
    assert profile.packager_mode.value == "ONEDIR"
    assert profile.dependency_manager == "pip"
    assert profile.build_backend == "Hatchling"
    assert profile.entry_points == ("src/acme_notes/main.py",)
    assert profile.ambiguities == ()


def test_healthy_tkinter_profile() -> None:
    result = run_fingerprint(FIXTURES / "healthy_tkinter")
    profile = result.project_profile
    assert profile is not None
    assert profile.framework == "Tkinter"
    assert profile.packager == "PyInstaller"


def test_ambiguous_frameworks_are_not_guessed() -> None:
    result = run_fingerprint(FIXTURES / "ambiguous_frameworks")
    profile = result.project_profile
    assert profile is not None
    assert profile.framework is None
    assert any(ambiguity.field == "framework" for ambiguity in profile.ambiguities)
    assert any(finding.rule_id == "PROJ-006" for finding in result.findings)


def test_unknown_target_is_recorded_as_ambiguity() -> None:
    result = run_fingerprint(FIXTURES / "healthy_pyside6", target=None)
    profile = result.project_profile
    assert profile is not None
    assert any(ambiguity.field == "target" for ambiguity in profile.ambiguities)
    assert any(finding.rule_id == "PROJ-009" for finding in result.findings)


def test_missing_metadata_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    rule_ids = {finding.rule_id for finding in result.findings}
    assert "PROJ-001" in rule_ids
    assert "PROJ-008" in rule_ids


def test_custom_backend_is_informational(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[build-system]\nrequires = ['custom']\nbuild-backend = 'custom.backend'\n\n"
        "[project]\nname = 'Custom'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    assert any(finding.rule_id == "PROJ-010" for finding in result.findings)


def test_virtualenv_is_informational(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'VenvApp'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    result = run_fingerprint(tmp_path)
    assert any(finding.rule_id == "PROJ-011" for finding in result.findings)


def test_malformed_metadata_is_controlled_error() -> None:
    catalog = build_default_catalog()
    context = make_context(FIXTURES / "malformed_pyproject")
    with pytest.raises(DiagnosticModuleError) as exc:
        FingerprintModule(catalog).run(context)
    assert exc.value.code == "SYS-003"


def test_all_fingerprint_rules_have_checks() -> None:
    result = run_fingerprint(FIXTURES / "healthy_pyside6")
    check_ids = {check.check_id for check in result.checks}
    assert {f"PROJ-{index:03d}" for index in range(1, 12)} <= check_ids
    assert "SYS-005" in check_ids


def test_conflicting_metadata_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'One'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = Two\n\n[options]\npython_requires = >=3.12\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    assert any(finding.rule_id == "PROJ-002" for finding in result.findings)


def test_incompatible_python_requirement_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'FutureApp'\nrequires-python = '>=99.0'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    assert any(finding.rule_id == "PROJ-004" for finding in result.findings)


def test_missing_entry_point_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'NoEntry'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "noentry").mkdir(parents=True)
    (tmp_path / "src" / "noentry" / "__init__.py").write_text("", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    assert any(finding.rule_id == "PROJ-007" for finding in result.findings)


def test_multiple_dependency_managers_are_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'ManyManagers'\nrequires-python = '>=3.11'\ndependencies = []\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\nsetup(name='ManyManagers')\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_fingerprint(tmp_path)
    assert any(finding.rule_id == "PROJ-005" for finding in result.findings)
