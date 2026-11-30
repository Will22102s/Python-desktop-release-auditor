"""Project metadata discovery and parsing.

All project files are treated as untrusted data. ``setup.py`` and ``*.spec``
files are parsed with ``ast`` and never executed.
"""

from __future__ import annotations

import ast
import configparser
import tomllib
from dataclasses import dataclass
from pathlib import Path

from release_doctor.domain.enums import PackagerMode
from release_doctor.io.safe_fs import iter_files, read_text_bounded
from release_doctor.parsing.pyinstaller_spec import (
    SpecInfo,
    SpecParseError,
    find_spec_files,
    parse_spec,
)
from release_doctor.parsing.requirements import (
    RequirementRecord,
    is_dev_requirements,
    normalize_name,
    parse_requirement_line,
    read_requirements_file,
)

_DEV_GROUPS = {"dev", "develop", "development", "test", "tests", "lint", "docs", "typing"}
_KNOWN_BACKENDS = {
    "setuptools.build_meta": "Setuptools",
    "setuptools.build_meta:__legacy__": "Setuptools (legacy)",
    "hatchling.build": "Hatchling",
    "flit_core.buildapi": "Flit",
    "poetry.core.masonry.api": "Poetry Core",
    "pdm.backend": "PDM",
    "uv_build": "uv",
}
_PACKAGER_PRIORITY = ("pyside6-deploy", "Flet", "PyInstaller", "Nuitka")


class ProjectMetadataError(Exception):
    """Project metadata could not be read or parsed safely."""


@dataclass(frozen=True, slots=True)
class DeclaredDependency:
    name: str
    normalized_name: str
    specifier: str
    marker: str
    group: str
    source: str
    line: int | None


@dataclass(frozen=True, slots=True)
class ProjectMetadata:
    root: Path
    name: str | None
    python_requires: str | None
    dependencies: tuple[DeclaredDependency, ...]
    dependency_managers: tuple[str, ...]
    build_backend: str | None
    build_requires: tuple[str, ...]
    packagers: tuple[str, ...]
    packager_mode: PackagerMode | None
    files_present: tuple[str, ...]
    specs: tuple[SpecInfo, ...]
    conflicts: tuple[str, ...] = ()
    script_targets: tuple[str, ...] = ()

    @property
    def has_project_metadata(self) -> bool:
        return any(
            name in self.files_present
            for name in (
                "pyproject.toml",
                "setup.py",
                "setup.cfg",
                "requirements.txt",
                "requirements-dev.txt",
                "Pipfile",
            )
        )

    @property
    def production_dependencies(self) -> tuple[DeclaredDependency, ...]:
        return tuple(dep for dep in self.dependencies if dep.group == "production")

    @property
    def dev_dependencies(self) -> tuple[DeclaredDependency, ...]:
        return tuple(dep for dep in self.dependencies if dep.group == "dev")

    @property
    def optional_dependencies(self) -> tuple[DeclaredDependency, ...]:
        return tuple(dep for dep in self.dependencies if dep.group == "optional")

    def all_normalized_names(self) -> frozenset[str]:
        return frozenset(dep.normalized_name for dep in self.dependencies)


def load_project_metadata(root: Path, *, max_file_size: int = 5 * 1024 * 1024) -> ProjectMetadata:
    root = root.resolve()
    present: list[str] = []
    dependencies: list[DeclaredDependency] = []
    managers: list[str] = []
    specs: list[SpecInfo] = []
    packagers: set[str] = set()

    pyproject_path = root / "pyproject.toml"
    pyproject: dict[str, object] = {}
    name: str | None = None
    python_requires: str | None = None
    name_sources: list[tuple[str, str]] = []
    python_sources: list[tuple[str, str]] = []
    script_targets: list[str] = []
    build_backend_raw: str | None = None
    build_requires: tuple[str, ...] = ()
    tool: dict[str, object] = {}

    if pyproject_path.is_file():
        present.append("pyproject.toml")
        pyproject = _load_toml(pyproject_path, root=root, max_file_size=max_file_size)
        project = _table(pyproject.get("project"))
        name = _string(project.get("name"))
        if name is not None:
            name_sources.append(("pyproject.toml", name))
        python_requires = _string(project.get("requires-python"))
        if python_requires is not None:
            python_sources.append(("pyproject.toml", python_requires))
        script_targets.extend(_script_values(project.get("scripts")))
        script_targets.extend(_script_values(project.get("gui-scripts")))
        _extend_dependencies(
            dependencies,
            _parse_requirement_list(
                project.get("dependencies"),
                group="production",
                source="pyproject.toml",
            ),
        )
        optional = _table(project.get("optional-dependencies"))
        for group, values in optional.items():
            kind = "dev" if group in _DEV_GROUPS else "optional"
            _extend_dependencies(
                dependencies,
                _parse_requirement_list(
                    values,
                    group=kind,
                    source=f"pyproject.toml [project.optional-dependencies.{group}]",
                ),
            )
        dependency_groups = _table(pyproject.get("dependency-groups"))
        for group, values in dependency_groups.items():
            kind = "dev" if group in _DEV_GROUPS else "optional"
            _extend_dependencies(
                dependencies,
                _parse_requirement_list(
                    values,
                    group=kind,
                    source=f"pyproject.toml [dependency-groups.{group}]",
                ),
            )

        build_system = _table(pyproject.get("build-system"))
        build_backend_raw = _string(build_system.get("build-backend"))
        build_requires = _string_tuple(build_system.get("requires"))
        tool = _table(pyproject.get("tool"))
        poetry_table = _table(tool.get("poetry"))
        script_targets.extend(_script_values(poetry_table.get("scripts")))

    if (root / "poetry.lock").is_file():
        present.append("poetry.lock")
    if (root / "uv.lock").is_file():
        present.append("uv.lock")
    if (root / "pdm.lock").is_file():
        present.append("pdm.lock")
    if (root / "Pipfile.lock").is_file():
        present.append("Pipfile.lock")

    _parse_requirements_files(
        root,
        dependencies,
        present,
        max_file_size=max_file_size,
    )

    setup_cfg = root / "setup.cfg"
    if setup_cfg.is_file():
        present.append("setup.cfg")
        cfg_name, cfg_python, cfg_deps = _parse_setup_cfg(
            setup_cfg,
            root=root,
            max_file_size=max_file_size,
        )
        name = name or cfg_name
        python_requires = python_requires or cfg_python
        if cfg_name is not None:
            name_sources.append(("setup.cfg", cfg_name))
        if cfg_python is not None:
            python_sources.append(("setup.cfg", cfg_python))
        _extend_dependencies(dependencies, cfg_deps)

    setup_py = root / "setup.py"
    if setup_py.is_file():
        present.append("setup.py")
        py_name, py_python, py_deps = _parse_setup_py(
            setup_py,
            root=root,
            max_file_size=max_file_size,
        )
        name = name or py_name
        python_requires = python_requires or py_python
        if py_name is not None:
            name_sources.append(("setup.py", py_name))
        if py_python is not None:
            python_sources.append(("setup.py", py_python))
        _extend_dependencies(dependencies, py_deps)

    pipfile = root / "Pipfile"
    if pipfile.is_file():
        present.append("Pipfile")
        _extend_dependencies(
            dependencies,
            _parse_pipfile(pipfile, root=root, max_file_size=max_file_size),
        )

    for spec_path in find_spec_files(root):
        try:
            specs.append(parse_spec(spec_path, root=root))
        except SpecParseError as exc:
            raise ProjectMetadataError(str(exc)) from exc
        present.append(str(spec_path.relative_to(root)))
        packagers.add("PyInstaller")

    if (root / "pysidedeploy.spec").is_file():
        present.append("pysidedeploy.spec")
        packagers.add("pyside6-deploy")
    if "flet" in tool:
        packagers.add("Flet")
    if "nuitka" in tool:
        packagers.add("Nuitka")
    for nuitka_file in root.glob("*.nuitka-project"):
        if nuitka_file.is_file():
            present.append(nuitka_file.name)
            packagers.add("Nuitka")

    normalized_names = {dep.normalized_name for dep in dependencies}
    if "pyinstaller" in normalized_names:
        packagers.add("PyInstaller")
    if "flet" in normalized_names or "flet_desktop" in normalized_names:
        packagers.add("Flet")

    if "poetry" in tool or (root / "poetry.lock").is_file():
        managers.append("Poetry")
    if "uv" in tool or (root / "uv.lock").is_file():
        managers.append("uv")
    if "pdm" in tool or (root / "pdm.lock").is_file():
        managers.append("PDM")
    if pipfile.is_file():
        managers.append("Pipenv")
    if (root / "requirements.txt").is_file() or "dependencies" in _table(pyproject.get("project")):
        managers.append("pip")
    if setup_py.is_file() or setup_cfg.is_file():
        managers.append("Setuptools")
    managers = list(dict.fromkeys(managers))

    if build_backend_raw is None and (setup_py.is_file() or setup_cfg.is_file()):
        build_backend_raw = "setuptools.build_meta:__legacy__"
    build_backend = (
        None
        if build_backend_raw is None
        else _KNOWN_BACKENDS.get(build_backend_raw, build_backend_raw)
    )

    packager_mode: PackagerMode | None = None
    for spec in specs:
        if spec.mode is not PackagerMode.UNKNOWN:
            packager_mode = spec.mode
            break
    if packager_mode is None and specs:
        packager_mode = PackagerMode.UNKNOWN

    ordered_packagers = tuple(packager for packager in _PACKAGER_PRIORITY if packager in packagers)
    conflicts = _metadata_conflicts(name_sources, python_sources)
    return ProjectMetadata(
        root=root,
        name=name,
        python_requires=python_requires,
        dependencies=tuple(sorted(dependencies, key=_dependency_sort_key)),
        dependency_managers=tuple(managers),
        build_backend=build_backend,
        build_requires=build_requires,
        packagers=ordered_packagers,
        packager_mode=packager_mode,
        files_present=tuple(sorted(set(present))),
        specs=tuple(sorted(specs, key=lambda spec: spec.path)),
        conflicts=conflicts,
        script_targets=tuple(sorted(set(script_targets))),
    )


def _metadata_conflicts(
    name_sources: list[tuple[str, str]],
    python_sources: list[tuple[str, str]],
) -> tuple[str, ...]:
    conflicts: list[str] = []
    unique_names = {value for _, value in name_sources}
    if len(unique_names) > 1:
        rendered = ", ".join(f"{source}={value!r}" for source, value in name_sources)
        conflicts.append(f"project name differs: {rendered}")
    unique_python = {value for _, value in python_sources}
    if len(unique_python) > 1:
        rendered = ", ".join(f"{source}={value!r}" for source, value in python_sources)
        conflicts.append(f"Python requirement differs: {rendered}")
    return tuple(conflicts)


def _script_values(value: object) -> tuple[str, ...]:
    if not isinstance(value, dict):
        return ()
    return tuple(item for item in value.values() if isinstance(item, str))


def _load_toml(path: Path, *, root: Path, max_file_size: int) -> dict[str, object]:
    try:
        text = read_text_bounded(path, max_bytes=max_file_size, label="TOML file")
        data = tomllib.loads(text)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ProjectMetadataError(f"cannot parse {path.relative_to(root)}: {exc}") from exc
    if not isinstance(data, dict):
        raise ProjectMetadataError(f"unexpected TOML root in {path.relative_to(root)}")
    return data


def _parse_requirements_files(
    root: Path,
    dependencies: list[DeclaredDependency],
    present: list[str],
    *,
    max_file_size: int,
) -> None:
    candidates = [root / "requirements.txt", root / "requirements-dev.txt"]
    requirements_dir = root / "requirements"
    if requirements_dir.is_dir():
        candidates.extend(
            path for path in iter_files(requirements_dir, max_depth=1) if path.suffix == ".txt"
        )
    for path in candidates:
        if not path.is_file():
            continue
        source = str(path.relative_to(root))
        present.append(source)
        try:
            records = read_requirements_file(path, root=root, max_bytes=max_file_size)
        except OSError as exc:
            raise ProjectMetadataError(str(exc)) from exc
        group = "dev" if is_dev_requirements(source) else "production"
        for record in records:
            dependencies.append(_from_requirement(record, group=group))


def _parse_setup_cfg(
    path: Path,
    *,
    root: Path,
    max_file_size: int,
) -> tuple[str | None, str | None, tuple[DeclaredDependency, ...]]:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(read_text_bounded(path, max_bytes=max_file_size, label="setup.cfg"))
    except (OSError, configparser.Error) as exc:
        raise ProjectMetadataError(f"cannot parse setup.cfg: {exc}") from exc

    name = parser.get("metadata", "name", fallback=None)
    python_requires = parser.get("options", "python_requires", fallback=None)
    dependencies: list[DeclaredDependency] = []
    if parser.has_option("options", "install_requires"):
        for line in parser.get("options", "install_requires").splitlines():
            record = parse_requirement_line(line, source="setup.cfg [options]")
            if record is not None:
                dependencies.append(_from_requirement(record, group="production"))
    if parser.has_section("options.extras_require"):
        for group in parser.options("options.extras_require"):
            kind = "dev" if group in _DEV_GROUPS else "optional"
            for line in parser.get("options.extras_require", group).splitlines():
                record = parse_requirement_line(
                    line,
                    source=f"setup.cfg [options.extras_require.{group}]",
                )
                if record is not None:
                    dependencies.append(_from_requirement(record, group=kind))
    return name, python_requires, tuple(dependencies)


def _parse_setup_py(
    path: Path,
    *,
    root: Path,
    max_file_size: int,
) -> tuple[str | None, str | None, tuple[DeclaredDependency, ...]]:
    try:
        text = read_text_bounded(path, max_bytes=max_file_size, label="setup.py")
        tree = ast.parse(text, filename=str(path))
    except (OSError, SyntaxError) as exc:
        raise ProjectMetadataError(f"cannot parse setup.py: {exc}") from exc

    name: str | None = None
    python_requires: str | None = None
    dependencies: list[DeclaredDependency] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func_name = node.func.id if isinstance(node.func, ast.Name) else None
        if func_name != "setup":
            continue
        for keyword in node.keywords:
            value = _literal(keyword.value)
            if keyword.arg == "name" and isinstance(value, str):
                name = value
            elif keyword.arg == "python_requires" and isinstance(value, str):
                python_requires = value
            elif keyword.arg == "install_requires" and isinstance(value, (list, tuple)):
                for item in value:
                    if isinstance(item, str):
                        record = parse_requirement_line(item, source="setup.py install_requires")
                        if record is not None:
                            dependencies.append(_from_requirement(record, group="production"))
            elif keyword.arg == "extras_require" and isinstance(value, dict):
                for group, items in value.items():
                    if not isinstance(group, str) or not isinstance(items, (list, tuple)):
                        continue
                    kind = "dev" if group in _DEV_GROUPS else "optional"
                    for item in items:
                        if isinstance(item, str):
                            record = parse_requirement_line(
                                item,
                                source=f"setup.py extras_require.{group}",
                            )
                            if record is not None:
                                dependencies.append(_from_requirement(record, group=kind))
    return name, python_requires, tuple(dependencies)


def _parse_pipfile(
    path: Path,
    *,
    root: Path,
    max_file_size: int,
) -> tuple[DeclaredDependency, ...]:
    data = _load_toml(path, root=root, max_file_size=max_file_size)
    dependencies: list[DeclaredDependency] = []
    for group, table_name in (("production", "packages"), ("dev", "dev-packages")):
        for name, value in _table(data.get(table_name)).items():
            specifier = ""
            marker = ""
            if isinstance(value, str):
                specifier = value
            elif isinstance(value, dict):
                specifier = _string(value.get("version")) or ""
                marker = _string(value.get("markers")) or ""
            dependencies.append(
                DeclaredDependency(
                    name=name,
                    normalized_name=normalize_name(name),
                    specifier=specifier,
                    marker=marker,
                    group=group,
                    source=f"Pipfile [{table_name}]",
                    line=None,
                )
            )
    return tuple(dependencies)


def _parse_requirement_list(
    values: object,
    *,
    group: str,
    source: str,
) -> tuple[DeclaredDependency, ...]:
    if not isinstance(values, (list, tuple)):
        return ()
    dependencies: list[DeclaredDependency] = []
    for item in values:
        if not isinstance(item, str):
            continue
        record = parse_requirement_line(item, source=source)
        if record is not None:
            dependencies.append(_from_requirement(record, group=group))
    return tuple(dependencies)


def _from_requirement(record: RequirementRecord, *, group: str) -> DeclaredDependency:
    return DeclaredDependency(
        name=record.name,
        normalized_name=record.normalized_name,
        specifier=record.specifier,
        marker=record.marker,
        group=group,
        source=record.source,
        line=record.line,
    )


def _extend_dependencies(
    target: list[DeclaredDependency],
    values: tuple[DeclaredDependency, ...],
) -> None:
    target.extend(values)


def _table(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return {str(key): item for key, item in value.items()}


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def _literal(node: ast.AST) -> object:
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None


def _dependency_sort_key(dependency: DeclaredDependency) -> tuple[str, str, str, int]:
    return (
        dependency.group,
        dependency.normalized_name,
        dependency.source,
        dependency.line or 0,
    )
