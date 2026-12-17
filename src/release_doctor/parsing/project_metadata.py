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
from release_doctor.io.paths import relative_posix_path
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
_PACKAGER_PRIORITY = (
    "pyside6-deploy",
    "Flet",
    "PyInstaller",
    "Nuitka",
    "Briefcase",
    "cx_Freeze",
    "PyOxidizer",
    "py2exe",
)
_KNOWN_PACKAGER_DEPENDENCIES = {
    "pyinstaller": "PyInstaller",
    "nuitka": "Nuitka",
    "flet": "Flet",
    "flet_desktop": "Flet",
    "briefcase": "Briefcase",
    "cx_freeze": "cx_Freeze",
    "pyoxidizer": "PyOxidizer",
    "py2exe": "py2exe",
    "pyside6_deploy": "pyside6-deploy",
}
# Canonical setup.py imports and option keys used by packagers whose build
# configuration is a setup.py script rather than a dedicated spec file.
_SETUP_PACKAGER_IMPORTS = {
    "cx_freeze": "cx_Freeze",
    "py2exe": "py2exe",
}
_SETUP_PACKAGER_OPTIONS = {
    "build_exe": "cx_Freeze",
    "py2exe": "py2exe",
}
_MANAGER_PRIORITY = ("Poetry", "uv", "PDM", "Pipenv", "pip", "Setuptools")
_OS_CLASSIFIERS = {
    "Operating System :: Microsoft :: Windows": "windows",
    "Operating System :: POSIX :: Linux": "linux",
    "Operating System :: MacOS": "macos",
    "Operating System :: MacOS :: MacOS X": "macos",
}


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
class ScriptEntry:
    """A declared console/gui script or Poetry script."""

    name: str
    target: str
    kind: str
    source: str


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
    version: str | None = None
    version_sources: tuple[tuple[str, str], ...] = ()
    classifiers: tuple[str, ...] = ()
    python_version: str | None = None
    python_version_sources: tuple[tuple[str, str], ...] = ()
    dependency_manager_sources: tuple[tuple[str, str], ...] = ()
    build_backend_source: str | None = None
    packager_sources: tuple[tuple[str, str], ...] = ()
    scripts: tuple[ScriptEntry, ...] = ()
    warnings: tuple[str, ...] = ()
    spec_errors: tuple[str, ...] = ()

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

    @property
    def target_os_candidates(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    _OS_CLASSIFIERS[classifier]
                    for classifier in self.classifiers
                    if classifier in _OS_CLASSIFIERS
                }
            )
        )


def load_project_metadata(root: Path, *, max_file_size: int = 5 * 1024 * 1024) -> ProjectMetadata:
    root = root.resolve()
    present: list[str] = []
    dependencies: list[DeclaredDependency] = []
    specs: list[SpecInfo] = []
    spec_errors: list[str] = []
    manager_sources: list[tuple[str, str]] = []
    packager_sources: list[tuple[str, str]] = []
    scripts: list[ScriptEntry] = []
    classifiers: list[str] = []
    warnings: list[str] = []

    pyproject_path = root / "pyproject.toml"
    pyproject: dict[str, object] = {}
    project: dict[str, object] = {}
    tool: dict[str, object] = {}
    poetry_table: dict[str, object] = {}
    name: str | None = None
    version: str | None = None
    python_requires: str | None = None
    python_version: str | None = None
    name_sources: list[tuple[str, str]] = []
    version_sources: list[tuple[str, str]] = []
    python_sources: list[tuple[str, str]] = []
    python_version_sources: list[tuple[str, str]] = []
    build_backend_raw: str | None = None
    build_backend_source: str | None = None
    build_requires: tuple[str, ...] = ()

    def add_manager(manager: str, source: str) -> None:
        manager_sources.append((manager, source))

    def add_packager(packager: str, source: str) -> None:
        packager_sources.append((packager, source))

    if pyproject_path.is_file():
        present.append("pyproject.toml")
        pyproject = _load_toml(pyproject_path, root=root, max_file_size=max_file_size)
        project = _table(pyproject.get("project"))
        name = _string(project.get("name"))
        if name is not None:
            name_sources.append(("pyproject.toml", name))
        project_version = _string(project.get("version"))
        if project_version is not None:
            version = version or project_version
            version_sources.append(("pyproject.toml", project_version))
        elif "version" in _string_tuple(project.get("dynamic")):
            warnings.append("project.version is dynamic and was not resolved statically")
        python_requires = _string(project.get("requires-python"))
        if python_requires is not None:
            python_sources.append(("pyproject.toml", python_requires))
        classifiers.extend(_string_tuple(project.get("classifiers")))
        scripts.extend(
            _script_entries(
                project.get("scripts"),
                kind="console",
                source="pyproject.toml [project.scripts]",
            )
        )
        scripts.extend(
            _script_entries(
                project.get("gui-scripts"),
                kind="gui",
                source="pyproject.toml [project.gui-scripts]",
            )
        )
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

        build_system_value = pyproject.get("build-system")
        if isinstance(build_system_value, dict):
            build_system = _table(build_system_value)
            raw_backend = build_system.get("build-backend")
            if isinstance(raw_backend, str):
                build_backend_raw = raw_backend
                build_backend_source = "pyproject.toml [build-system]"
            elif raw_backend is not None:
                warnings.append("[build-system].build-backend is not a string")
            else:
                warnings.append("[build-system] is present but declares no build-backend")
            build_requires = _string_tuple(build_system.get("requires"))
        elif build_system_value is not None:
            warnings.append("[build-system] is malformed; expected a table")

        tool = _table(pyproject.get("tool"))
        poetry_table = _table(tool.get("poetry"))
        poetry_name = _string(poetry_table.get("name"))
        if poetry_name is not None:
            name = name or poetry_name
            name_sources.append(("pyproject.toml [tool.poetry]", poetry_name))
        poetry_version = _string(poetry_table.get("version"))
        if poetry_version is not None:
            version = version or poetry_version
            version_sources.append(("pyproject.toml [tool.poetry]", poetry_version))
        poetry_dependencies = _table(poetry_table.get("dependencies"))
        poetry_python = _string(poetry_dependencies.get("python"))
        if poetry_python is not None:
            python_requires = python_requires or poetry_python
            python_sources.append(("pyproject.toml [tool.poetry.dependencies]", poetry_python))
        _extend_dependencies(
            dependencies,
            _parse_poetry_dependencies(
                poetry_dependencies,
                group="production",
                source="pyproject.toml [tool.poetry.dependencies]",
            ),
        )
        for group_name, group_table in _table(poetry_table.get("group")).items():
            group_dependencies = _table(_table(group_table).get("dependencies"))
            kind = "dev" if group_name in _DEV_GROUPS else "optional"
            _extend_dependencies(
                dependencies,
                _parse_poetry_dependencies(
                    group_dependencies,
                    group=kind,
                    source=f"pyproject.toml [tool.poetry.group.{group_name}.dependencies]",
                ),
            )
        scripts.extend(
            _script_entries(
                poetry_table.get("scripts"),
                kind="poetry",
                source="pyproject.toml [tool.poetry.scripts]",
            )
        )
        if poetry_table:
            add_manager("Poetry", "pyproject.toml [tool.poetry]")
        if "uv" in tool:
            add_manager("uv", "pyproject.toml [tool.uv]")
            uv_table = _table(tool.get("uv"))
            uv_python = _string(uv_table.get("python-version"))
            if uv_python is not None:
                python_version = python_version or uv_python
                python_version_sources.append(("pyproject.toml [tool.uv]", uv_python))
        if "pdm" in tool:
            add_manager("PDM", "pyproject.toml [tool.pdm]")

    for lock_name, manager in (
        ("poetry.lock", "Poetry"),
        ("uv.lock", "uv"),
        ("pdm.lock", "PDM"),
        ("Pipfile.lock", "Pipenv"),
    ):
        if (root / lock_name).is_file():
            present.append(lock_name)
            add_manager(manager, lock_name)

    requirement_sources = _parse_requirements_files(
        root,
        dependencies,
        present,
        max_file_size=max_file_size,
    )
    for source in requirement_sources:
        add_manager("pip", source)

    setup_cfg = root / "setup.cfg"
    if setup_cfg.is_file():
        present.append("setup.cfg")
        cfg = _parse_setup_cfg(
            setup_cfg,
            root=root,
            max_file_size=max_file_size,
        )
        name = name or cfg.name
        version = version or cfg.version
        python_requires = python_requires or cfg.python_requires
        if cfg.name is not None:
            name_sources.append(("setup.cfg", cfg.name))
        if cfg.version is not None:
            version_sources.append(("setup.cfg", cfg.version))
        if cfg.python_requires is not None:
            python_sources.append(("setup.cfg", cfg.python_requires))
        classifiers.extend(cfg.classifiers)
        scripts.extend(cfg.scripts)
        _extend_dependencies(dependencies, cfg.dependencies)
        add_manager("Setuptools", "setup.cfg")

    setup_py = root / "setup.py"
    if setup_py.is_file():
        present.append("setup.py")
        setup = _parse_setup_py(
            setup_py,
            root=root,
            max_file_size=max_file_size,
        )
        name = name or setup.name
        version = version or setup.version
        python_requires = python_requires or setup.python_requires
        if setup.name is not None:
            name_sources.append(("setup.py", setup.name))
        if setup.version is not None:
            version_sources.append(("setup.py", setup.version))
        if setup.python_requires is not None:
            python_sources.append(("setup.py", setup.python_requires))
        classifiers.extend(setup.classifiers)
        scripts.extend(setup.scripts)
        _extend_dependencies(dependencies, setup.dependencies)
        for packager in setup.packagers:
            add_packager(packager, "setup.py")
        add_manager("Setuptools", "setup.py")

    pipfile = root / "Pipfile"
    if pipfile.is_file():
        present.append("Pipfile")
        add_manager("Pipenv", "Pipfile")
        _extend_dependencies(
            dependencies,
            _parse_pipfile(pipfile, root=root, max_file_size=max_file_size),
        )
        pipfile_python = _parse_pipfile_python(
            pipfile,
            root=root,
            max_file_size=max_file_size,
        )
        if pipfile_python is not None:
            python_version = python_version or pipfile_python
            python_version_sources.append(("Pipfile [requires]", pipfile_python))

    for python_file, source in (
        (root / ".python-version", ".python-version"),
        (root / ".tool-versions", ".tool-versions"),
    ):
        if python_file.is_file():
            present.append(python_file.name)
            value = _parse_python_version_file(python_file, source=source)
            if value is not None:
                python_version = python_version or value
                python_version_sources.append((source, value))

    for spec_path in find_spec_files(root):
        relative = relative_posix_path(spec_path, root)
        try:
            specs.append(parse_spec(spec_path, root=root))
        except SpecParseError as exc:
            spec_errors.append(str(exc))
        present.append(relative)
        add_packager("PyInstaller", relative)

    if (root / "pysidedeploy.spec").is_file():
        present.append("pysidedeploy.spec")
        add_packager("pyside6-deploy", "pysidedeploy.spec")
    for tool_name, packager in (
        ("flet", "Flet"),
        ("pyinstaller", "PyInstaller"),
        ("nuitka", "Nuitka"),
        ("briefcase", "Briefcase"),
        ("cxfreeze", "cx_Freeze"),
        ("pyoxidizer", "PyOxidizer"),
        ("py2exe", "py2exe"),
    ):
        if tool_name in tool:
            add_packager(packager, f"pyproject.toml [tool.{tool_name}]")
    for nuitka_file in root.glob("*.nuitka-project"):
        if nuitka_file.is_file():
            present.append(nuitka_file.name)
            add_packager("Nuitka", nuitka_file.name)

    normalized_names = {dep.normalized_name for dep in dependencies}
    for dependency_name, packager in _KNOWN_PACKAGER_DEPENDENCIES.items():
        if dependency_name in normalized_names:
            add_packager(packager, f"dependency {dependency_name}")

    if build_backend_raw is None and poetry_table:
        build_backend_raw = "poetry.core.masonry.api"
        build_backend_source = "inferred from pyproject.toml [tool.poetry]"
    if build_backend_raw is None and (setup_py.is_file() or setup_cfg.is_file()):
        build_backend_raw = "setuptools.build_meta:__legacy__"
        build_backend_source = "inferred from setup.py/setup.cfg"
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

    manager_names = {manager for manager, _ in manager_sources}
    if "dependencies" in project and not manager_names & {"Poetry", "uv", "PDM", "Pipenv"}:
        add_manager("pip", "pyproject.toml [project]")
        manager_names.add("pip")
    managers = tuple(manager for manager in _MANAGER_PRIORITY if manager in manager_names)
    packager_names = {packager for packager, _ in packager_sources}
    ordered_packagers = tuple(
        packager for packager in _PACKAGER_PRIORITY if packager in packager_names
    )
    conflicts = _metadata_conflicts(name_sources, version_sources, python_sources)
    return ProjectMetadata(
        root=root,
        name=name,
        python_requires=python_requires,
        dependencies=tuple(sorted(dependencies, key=_dependency_sort_key)),
        dependency_managers=managers,
        build_backend=build_backend,
        build_requires=build_requires,
        packagers=ordered_packagers,
        packager_mode=packager_mode,
        files_present=tuple(sorted(set(present))),
        specs=tuple(sorted(specs, key=lambda spec: spec.path)),
        conflicts=conflicts,
        script_targets=tuple(sorted({script.target for script in scripts})),
        version=version,
        version_sources=tuple(version_sources),
        classifiers=tuple(sorted(set(classifiers))),
        python_version=python_version,
        python_version_sources=tuple(python_version_sources),
        dependency_manager_sources=tuple(manager_sources),
        build_backend_source=build_backend_source,
        packager_sources=tuple(packager_sources),
        scripts=tuple(sorted(scripts, key=lambda item: (item.kind, item.name, item.target))),
        warnings=tuple(sorted(set(warnings))),
        spec_errors=tuple(sorted(set(spec_errors))),
    )


def _metadata_conflicts(
    name_sources: list[tuple[str, str]],
    version_sources: list[tuple[str, str]],
    python_sources: list[tuple[str, str]],
) -> tuple[str, ...]:
    conflicts: list[str] = []
    unique_names = {value for _, value in name_sources}
    if len(unique_names) > 1:
        rendered = ", ".join(f"{source}={value!r}" for source, value in name_sources)
        conflicts.append(f"project name differs: {rendered}")
    unique_versions = {value for _, value in version_sources}
    if len(unique_versions) > 1:
        rendered = ", ".join(f"{source}={value!r}" for source, value in version_sources)
        conflicts.append(f"project version differs: {rendered}")
    unique_python = {value for _, value in python_sources}
    if len(unique_python) > 1:
        rendered = ", ".join(f"{source}={value!r}" for source, value in python_sources)
        conflicts.append(f"Python requirement differs: {rendered}")
    return tuple(conflicts)


def _script_values(value: object) -> tuple[str, ...]:
    if not isinstance(value, dict):
        return ()
    return tuple(item for item in value.values() if isinstance(item, str))


def _script_entries(value: object, *, kind: str, source: str) -> tuple[ScriptEntry, ...]:
    if not isinstance(value, dict):
        return ()
    return tuple(
        ScriptEntry(name=str(name), target=str(target), kind=kind, source=source)
        for name, target in value.items()
        if isinstance(target, str)
    )


def _load_toml(path: Path, *, root: Path, max_file_size: int) -> dict[str, object]:
    try:
        text = read_text_bounded(path, max_bytes=max_file_size, label="TOML file")
        data = tomllib.loads(text)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ProjectMetadataError(
            f"cannot parse {relative_posix_path(path, root)}: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise ProjectMetadataError(f"unexpected TOML root in {relative_posix_path(path, root)}")
    return data


def _parse_requirements_files(
    root: Path,
    dependencies: list[DeclaredDependency],
    present: list[str],
    *,
    max_file_size: int,
) -> tuple[str, ...]:
    candidates = [root / "requirements.txt", root / "requirements-dev.txt"]
    requirements_dir = root / "requirements"
    if requirements_dir.is_dir():
        candidates.extend(
            path for path in iter_files(requirements_dir, max_depth=1) if path.suffix == ".txt"
        )
    sources: list[str] = []
    for path in candidates:
        if not path.is_file():
            continue
        source = relative_posix_path(path, root)
        present.append(source)
        sources.append(source)
        try:
            records = read_requirements_file(path, root=root, max_bytes=max_file_size)
        except OSError as exc:
            raise ProjectMetadataError(str(exc)) from exc
        group = "dev" if is_dev_requirements(source) else "production"
        for record in records:
            dependencies.append(_from_requirement(record, group=group))
    return tuple(sources)


@dataclass(frozen=True, slots=True)
class ParsedSetup:
    name: str | None = None
    version: str | None = None
    python_requires: str | None = None
    dependencies: tuple[DeclaredDependency, ...] = ()
    classifiers: tuple[str, ...] = ()
    scripts: tuple[ScriptEntry, ...] = ()
    packagers: tuple[str, ...] = ()


def _parse_setup_cfg(
    path: Path,
    *,
    root: Path,
    max_file_size: int,
) -> ParsedSetup:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(read_text_bounded(path, max_bytes=max_file_size, label="setup.cfg"))
    except (OSError, configparser.Error) as exc:
        raise ProjectMetadataError(f"cannot parse setup.cfg: {exc}") from exc

    name = parser.get("metadata", "name", fallback=None)
    version = parser.get("metadata", "version", fallback=None)
    python_requires = parser.get("options", "python_requires", fallback=None)
    classifiers = tuple(
        line.strip()
        for line in parser.get("metadata", "classifiers", fallback="").splitlines()
        if line.strip()
    )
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

    scripts: list[ScriptEntry] = []
    if parser.has_section("options.entry_points"):
        for option, kind in (("console_scripts", "console"), ("gui_scripts", "gui")):
            if not parser.has_option("options.entry_points", option):
                continue
            for line in parser.get("options.entry_points", option).splitlines():
                entry = _parse_entry_point_line(
                    line,
                    kind=kind,
                    source=f"setup.cfg [options.entry_points.{option}]",
                )
                if entry is not None:
                    scripts.append(entry)

    return ParsedSetup(
        name=name,
        version=version,
        python_requires=python_requires,
        dependencies=tuple(dependencies),
        classifiers=classifiers,
        scripts=tuple(scripts),
    )


def _parse_setup_py(
    path: Path,
    *,
    root: Path,
    max_file_size: int,
) -> ParsedSetup:
    try:
        text = read_text_bounded(path, max_bytes=max_file_size, label="setup.py")
        tree = ast.parse(text, filename=relative_posix_path(path, root))
    except (OSError, SyntaxError) as exc:
        raise ProjectMetadataError(f"cannot parse setup.py: {exc}") from exc

    name: str | None = None
    version: str | None = None
    python_requires: str | None = None
    classifiers: tuple[str, ...] = ()
    dependencies: list[DeclaredDependency] = []
    scripts: list[ScriptEntry] = []
    packagers: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _add_setup_packager(packagers, alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            _add_setup_packager(packagers, node.module)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func_name = _setup_call_name(node.func)
        if func_name != "setup":
            continue
        for keyword in node.keywords:
            value = _literal(keyword.value)
            if keyword.arg == "name" and isinstance(value, str):
                name = value
            elif keyword.arg == "version" and isinstance(value, str):
                version = value
            elif keyword.arg == "python_requires" and isinstance(value, str):
                python_requires = value
            elif keyword.arg == "classifiers" and isinstance(value, (list, tuple)):
                classifiers = tuple(item for item in value if isinstance(item, str))
            elif keyword.arg == "options" and isinstance(value, dict):
                for option in value:
                    if isinstance(option, str):
                        packager = _SETUP_PACKAGER_OPTIONS.get(option.lower())
                        if packager is not None:
                            packagers.add(packager)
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
            elif keyword.arg == "entry_points" and isinstance(value, dict):
                for group, items in value.items():
                    if group not in {"console_scripts", "gui_scripts"}:
                        continue
                    if not isinstance(items, (list, tuple)):
                        continue
                    kind = "console" if group == "console_scripts" else "gui"
                    for item in items:
                        if not isinstance(item, str):
                            continue
                        entry = _parse_entry_point_line(
                            item,
                            kind=kind,
                            source=f"setup.py entry_points.{group}",
                        )
                        if entry is not None:
                            scripts.append(entry)
    return ParsedSetup(
        name=name,
        version=version,
        python_requires=python_requires,
        dependencies=tuple(dependencies),
        classifiers=classifiers,
        scripts=tuple(scripts),
        packagers=tuple(sorted(packagers)),
    )


def _setup_call_name(func: ast.expr) -> str | None:
    """Return the called attribute name for ``setup(...)`` or ``pkg.setup(...)``.

    Canonical ``setup.py`` files call either a bare ``setup`` after a
    ``from setuptools import setup`` import or an attribute form such as
    ``setuptools.setup(...)`` / ``distutils.core.setup(...)``. Only the literal
    call name is inspected; the script is never executed.
    """
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _add_setup_packager(packagers: set[str], module: str) -> None:
    root = module.split(".", 1)[0].lower()
    packager = _SETUP_PACKAGER_IMPORTS.get(root)
    if packager is not None:
        packagers.add(packager)


def _parse_entry_point_line(line: str, *, kind: str, source: str) -> ScriptEntry | None:
    if "=" not in line:
        return None
    name, target = (part.strip() for part in line.split("=", 1))
    if not name or not target:
        return None
    return ScriptEntry(name=name, target=target, kind=kind, source=source)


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


def _parse_poetry_dependencies(
    values: dict[str, object],
    *,
    group: str,
    source: str,
) -> tuple[DeclaredDependency, ...]:
    dependencies: list[DeclaredDependency] = []
    for name, value in values.items():
        if name == "python":
            continue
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
                source=source,
                line=None,
            )
        )
    return tuple(dependencies)


def _parse_pipfile_python(path: Path, *, root: Path, max_file_size: int) -> str | None:
    data = _load_toml(path, root=root, max_file_size=max_file_size)
    requires = _table(data.get("requires"))
    return _string(requires.get("python_full_version")) or _string(requires.get("python_version"))


def _parse_python_version_file(path: Path, *, source: str) -> str | None:
    try:
        text = read_text_bounded(path, max_bytes=64 * 1024, label=source)
    except OSError as exc:
        raise ProjectMetadataError(str(exc)) from exc
    for line in text.splitlines():
        value = line.split("#", 1)[0].strip()
        if not value:
            continue
        if source == ".tool-versions":
            parts = value.split()
            if len(parts) >= 2 and parts[0] == "python":
                return parts[1]
            continue
        return value
    return None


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
