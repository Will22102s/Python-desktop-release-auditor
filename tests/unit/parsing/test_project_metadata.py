"""Project metadata parser tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from release_doctor.domain.enums import PackagerMode
from release_doctor.parsing.project_metadata import (
    ProjectMetadataError,
    load_project_metadata,
)

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "projects"


def test_healthy_pyside6_metadata() -> None:
    metadata = load_project_metadata(FIXTURES / "healthy_pyside6")
    assert metadata.name == "AcmeNotes"
    assert metadata.python_requires == ">=3.11"
    assert metadata.build_backend == "Hatchling"
    assert "pip" in metadata.dependency_managers
    assert "PyInstaller" in metadata.packagers
    assert metadata.packager_mode is PackagerMode.ONEDIR
    assert any(dep.normalized_name == "pyside6" for dep in metadata.production_dependencies)
    assert metadata.script_targets == ("acme_notes.main:main",)
    assert metadata.conflicts == ()


def test_dependency_groups_and_requirements() -> None:
    metadata = load_project_metadata(FIXTURES / "dependency_mismatch")
    assert any(dep.normalized_name == "pytest" for dep in metadata.dev_dependencies)
    assert any(dep.normalized_name == "requests" for dep in metadata.production_dependencies)
    assert metadata.specs[0].hiddenimports == ("pytest",)


def test_nuitka_packager_detection() -> None:
    metadata = load_project_metadata(FIXTURES / "nuitka_project")
    assert "Nuitka" in metadata.packagers


def test_setup_py_cx_freeze_packager_detection() -> None:
    metadata = load_project_metadata(FIXTURES / "packager_cxfreeze_setup")
    assert "cx_Freeze" in metadata.packagers
    assert ("cx_Freeze", "setup.py") in metadata.packager_sources


def test_setup_py_py2exe_packager_detection() -> None:
    metadata = load_project_metadata(FIXTURES / "packager_py2exe_setup")
    assert "py2exe" in metadata.packagers
    assert ("py2exe", "setup.py") in metadata.packager_sources


def test_setup_py_packager_names_in_text_are_not_detected(tmp_path: Path) -> None:
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\n"
        "# import py2exe and cx_Freeze in a comment is not packaging evidence\n"
        "setup(name='PlainApp', description='py2exe cx_Freeze mention')\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert metadata.packagers == ()


def test_setuptools_attribute_setup_call_is_detected(tmp_path: Path) -> None:
    (tmp_path / "setup.py").write_text(
        "import setuptools\n"
        "setuptools.setup(\n"
        "    name='AttributeApp',\n"
        "    version='2.0.0',\n"
        "    options={'build_exe': {'packages': ['json']}},\n"
        ")\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert "cx_Freeze" in metadata.packagers
    assert metadata.name == "AttributeApp"
    assert metadata.version == "2.0.0"


def test_malformed_pyproject_raises() -> None:
    with pytest.raises(ProjectMetadataError):
        load_project_metadata(FIXTURES / "malformed_pyproject")


def test_malformed_spec_is_recorded_not_raised(tmp_path: Path) -> None:
    (tmp_path / "app.spec").write_text("a = Analysis([\n", encoding="utf-8")
    metadata = load_project_metadata(tmp_path)
    assert metadata.specs == ()
    assert metadata.spec_errors
    assert "PyInstaller" in metadata.packagers
    assert "app.spec" in metadata.files_present


def test_setup_cfg_and_setup_py_are_parsed(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = SetupCfgApp\n\n"
        "[options]\npython_requires = >=3.11\ninstall_requires =\n    requests>=2\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.py").write_text(
        "from setuptools import setup\n"
        "setup(name='SetupCfgApp', install_requires=['flask>=3'], python_requires='>=3.11')\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert metadata.name == "SetupCfgApp"
    assert metadata.build_backend == "Setuptools (legacy)"
    names = {dep.normalized_name for dep in metadata.dependencies}
    assert {"requests", "flask"} <= names


def test_pipfile_is_parsed(tmp_path: Path) -> None:
    (tmp_path / "Pipfile").write_text(
        "[packages]\nrequests = '==2.32.3'\n\n[dev-packages]\npytest = '*'\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert "Pipenv" in metadata.dependency_managers
    assert any(dep.normalized_name == "requests" for dep in metadata.production_dependencies)
    assert any(dep.normalized_name == "pytest" for dep in metadata.dev_dependencies)


def test_metadata_conflicts_are_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'One'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = Two\n\n[options]\npython_requires = >=3.12\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert len(metadata.conflicts) == 2
