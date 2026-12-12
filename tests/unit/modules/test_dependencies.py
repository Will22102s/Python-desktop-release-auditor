"""Dependency module tests."""

from __future__ import annotations

from pathlib import Path

from tests.support.context import make_context

from release_doctor.modules.dependencies import DependencyModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "projects"


def run_dependencies(fixture: Path, target: str = "windows-x64"):
    catalog = build_default_catalog()
    context = make_context(fixture, target=parse_target(target))
    return DependencyModule(catalog).run(context)


def test_healthy_pyside6_has_no_missing_or_dev_leak() -> None:
    result = run_dependencies(FIXTURES / "healthy_pyside6")
    rule_ids = {finding.rule_id for finding in result.findings}
    assert "DEP-001" not in rule_ids
    assert "DEP-006" not in rule_ids
    assert "DEP-009" in rule_ids


def test_dependency_mismatch_findings() -> None:
    result = run_dependencies(FIXTURES / "dependency_mismatch")
    rule_ids = {finding.rule_id for finding in result.findings}
    assert "DEP-001" in rule_ids
    assert "DEP-006" in rule_ids
    assert "DEP-008" in rule_ids


def test_dynamic_import_is_warning_not_missing_dependency() -> None:
    result = run_dependencies(FIXTURES / "dynamic_import")
    rule_ids = {finding.rule_id for finding in result.findings}
    assert "DEP-003" in rule_ids
    assert "DEP-004" in rule_ids
    assert "DEP-001" not in rule_ids


def test_local_and_stdlib_imports_are_ignored(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'LocalApp'\nrequires-python = '>=3.11'\ndependencies = []\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text(
        "import os\nimport local_module\n",
        encoding="utf-8",
    )
    (tmp_path / "local_module.py").write_text("VALUE = 1\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert not any(finding.rule_id == "DEP-001" for finding in result.findings)


def test_platform_import_without_marker_warns(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'PlatformApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['pywin32==306']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text(
        "import sys\nif sys.platform == 'win32':\n    import win32api\n",
        encoding="utf-8",
    )
    result = run_dependencies(tmp_path)
    assert any(finding.rule_id == "DEP-005" for finding in result.findings)


def test_platform_import_with_marker_passes(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'PlatformApp'\nrequires-python = '>=3.11'\n"
        "dependencies = [\"pywin32==306; sys_platform == 'win32'\"]\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text(
        "import sys\nif sys.platform == 'win32':\n    import win32api\n",
        encoding="utf-8",
    )
    result = run_dependencies(tmp_path)
    assert not any(finding.rule_id == "DEP-005" for finding in result.findings)


def test_unpinned_dependency_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'UnpinnedApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['requests']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import requests\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert any(finding.rule_id == "DEP-007" for finding in result.findings)


def test_dev_dependency_in_source_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'DevLeak'\nrequires-python = '>=3.11'\n"
        "dependencies = []\n\n[project.optional-dependencies]\ndev = ['pytest>=8']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import pytest\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert any(finding.rule_id == "DEP-006" for finding in result.findings)


def test_production_declared_dev_tool_import_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'ContaminatedApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['pytest==8.3.4']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import pytest\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "DEP-006"]
    assert len(findings) == 1
    assert findings[0].confidence.value == "MEDIUM"
    assert "development-only tool" in findings[0].description


def test_production_declared_dev_tool_without_import_is_not_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'CleanApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['pytest==8.3.4']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert not any(finding.rule_id == "DEP-006" for finding in result.findings)


def test_dev_tool_imported_only_from_tests_is_not_contamination(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'TestedApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['pytest==8.3.4']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_app.py").write_text("import pytest\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert not any(finding.rule_id == "DEP-006" for finding in result.findings)


def test_local_module_named_like_a_dev_tool_is_not_contamination(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'LocalMypy'\nrequires-python = '>=3.11'\n"
        "dependencies = ['mypy==1.13.0']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import mypy\n", encoding="utf-8")
    (tmp_path / "mypy.py").write_text("VALUE = 1\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert not any(finding.rule_id == "DEP-006" for finding in result.findings)


def test_production_dev_tool_hidden_import_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'HiddenPytest'\nrequires-python = '>=3.11'\n"
        "dependencies = ['pytest==8.3.4']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    (tmp_path / "app.spec").write_text(
        "a = Analysis(['main.py'], hiddenimports=['pytest'])\n", encoding="utf-8"
    )
    result = run_dependencies(tmp_path)
    findings = [finding for finding in result.findings if finding.rule_id == "DEP-006"]
    assert len(findings) == 1
    assert "hidden import" in findings[0].evidence[0].summary


def test_ordinary_production_dependency_is_not_dev_contamination(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'RequestsApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['requests==2.32.3']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import requests\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    assert not any(finding.rule_id == "DEP-006" for finding in result.findings)


def test_all_dependency_rules_have_checks() -> None:
    result = run_dependencies(FIXTURES / "healthy_pyside6")
    check_ids = {check.check_id for check in result.checks}
    assert {f"DEP-{index:03d}" for index in range(1, 10)} <= check_ids


def test_unused_dependency_is_informational(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'UnusedApp'\nrequires-python = '>=3.11'\n"
        "dependencies = ['requests==2.32.3']\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('hello')\n", encoding="utf-8")
    result = run_dependencies(tmp_path)
    finding = next(finding for finding in result.findings if finding.rule_id == "DEP-002")
    assert finding.severity.value == "INFO"


def test_pyside6_essentials_satisfies_pyside6_import() -> None:
    result = run_dependencies(FIXTURES / "pyside6_essentials")
    dependency_findings = [
        finding for finding in result.findings if finding.rule_id in {"DEP-001", "DEP-002"}
    ]
    assert dependency_findings == []


def test_pyqt6_support_distributions_are_used_when_binding_is_used() -> None:
    result = run_dependencies(FIXTURES / "pyqt6_support_full")
    unused = {finding.title for finding in result.findings if finding.rule_id == "DEP-002"}
    assert not any("PyQt6-Qt6" in title for title in unused)
    assert not any("PyQt6-sip" in title for title in unused)


def test_pyqt6_support_distributions_do_not_satisfy_missing_binding() -> None:
    result = run_dependencies(FIXTURES / "pyqt6_support_only")
    missing = [finding for finding in result.findings if finding.rule_id == "DEP-001"]
    assert len(missing) == 1
    assert "pyqt6" in missing[0].description.lower()


def test_unused_qt_support_distributions_are_reported_separately() -> None:
    result = run_dependencies(FIXTURES / "unused_qt_support")
    unused = [finding for finding in result.findings if finding.rule_id == "DEP-002"]
    assert {finding.title for finding in unused} == {
        "Declared dependency 'PyQt6-Qt6' is never imported",
        "Declared dependency 'PyQt6-sip' is never imported",
    }
