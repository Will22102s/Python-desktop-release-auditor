"""Extended metadata, version, and environment detection tests."""

from __future__ import annotations

from pathlib import Path

from release_doctor.parsing.project_metadata import load_project_metadata
from release_doctor.parsing.project_structure import detect_project_structure

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "projects"


def test_project_version_and_poetry_metadata() -> None:
    metadata = load_project_metadata(FIXTURES / "poetry_project")
    assert metadata.name == "PoetryApp"
    assert metadata.version == "1.2.3"
    assert metadata.version_sources == (("pyproject.toml [tool.poetry]", "1.2.3"),)
    assert metadata.dependency_managers == ("Poetry",)
    assert metadata.build_backend == "Poetry Core"
    assert metadata.build_backend_source == "pyproject.toml [build-system]"
    assert metadata.scripts[0].kind == "poetry"
    assert metadata.scripts[0].target == "poetry_app.main:main"


def test_uv_project_pins_python_and_uses_lock() -> None:
    metadata = load_project_metadata(FIXTURES / "uv_project")
    assert metadata.version == "0.2.0"
    assert metadata.python_version == "3.12"
    assert metadata.python_version_sources == (("pyproject.toml [tool.uv]", "3.12"),)
    assert metadata.dependency_managers == ("uv",)
    assert ("uv", "uv.lock") in metadata.dependency_manager_sources


def test_known_build_backends() -> None:
    expected = {
        "standard_setuptools": "Setuptools",
        "hatchling_project": "Hatchling",
        "flit_project": "Flit",
        "pdm_project": None,
    }
    for fixture, backend in expected.items():
        metadata = load_project_metadata(FIXTURES / fixture)
        assert metadata.build_backend == backend


def test_python_version_files(tmp_path: Path) -> None:
    (tmp_path / ".python-version").write_text("3.12.1\n", encoding="utf-8")
    (tmp_path / ".tool-versions").write_text("nodejs 20\npython 3.13.2\n", encoding="utf-8")
    metadata = load_project_metadata(tmp_path)
    assert metadata.python_version == "3.12.1"
    assert {source for source, _ in metadata.python_version_sources} == {
        ".python-version",
        ".tool-versions",
    }


def test_version_conflict_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'One'\nversion = '1.0.0'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = One\nversion = 2.0.0\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert any("version differs" in conflict for conflict in metadata.conflicts)


def test_setup_cfg_entry_points_and_classifiers(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = CfgApp\nversion = 1.0.0\n"
        "classifiers =\n    Operating System :: Microsoft :: Windows\n\n"
        "[options.entry_points]\nconsole_scripts =\n    cfg-app = cfg_app.main:main\n",
        encoding="utf-8",
    )
    metadata = load_project_metadata(tmp_path)
    assert metadata.classifiers == ("Operating System :: Microsoft :: Windows",)
    assert metadata.scripts[0].kind == "console"
    assert metadata.scripts[0].name == "cfg-app"


def test_project_structure_detects_nested_projects() -> None:
    structure = detect_project_structure(FIXTURES / "nested_projects")
    assert structure.is_monorepo_candidate
    assert "packages/a/pyproject.toml" in structure.nested_projects
    assert "packages/b/pyproject.toml" in structure.nested_projects


def test_project_structure_nested_projects_are_posix_and_deterministic() -> None:
    structure = detect_project_structure(FIXTURES / "nested_projects")
    assert structure.nested_projects == tuple(sorted(structure.nested_projects))
    assert all("\\" not in path for path in structure.nested_projects)


def test_nested_spec_and_requirements_paths_are_posix(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'NestedPaths'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    packaging = tmp_path / "packaging"
    packaging.mkdir()
    (packaging / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    requirements = tmp_path / "requirements"
    requirements.mkdir()
    (requirements / "base.txt").write_text("requests==2.32.3\n", encoding="utf-8")

    metadata = load_project_metadata(tmp_path)

    assert metadata.specs[0].path == "packaging/app.spec"
    assert "packaging/app.spec" in metadata.files_present
    assert "requirements/base.txt" in metadata.files_present
    assert all("\\" not in source for source in metadata.files_present)
    assert all("\\" not in dependency.source for dependency in metadata.dependencies)
    assert metadata.files_present == tuple(sorted(metadata.files_present))


def test_project_structure_detects_src_layout() -> None:
    structure = detect_project_structure(FIXTURES / "healthy_pyside6")
    assert structure.is_src_layout
    assert "src" in structure.source_dirs
